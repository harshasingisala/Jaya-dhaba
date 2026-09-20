from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import db
from auth import require_role
from events import broker, order_topic_id
from models import Order, OrderItem, KitchenStation, KOT, KOTItem
from realtime import broadcast
from routes.orders import serialize_order


bp = Blueprint("kitchen", __name__, url_prefix="/api")
VALID_ITEM_STATUSES = {"pending", "preparing", "ready"}


def _uuid_variants(value: str) -> tuple[str, str]:
    parsed = uuid.UUID(str(value))
    return str(parsed), parsed.hex


@bp.patch("/kitchen/orders/<uuid:order_id>/items/<item_id>/status")
@require_role("staff")
def update_order_item_status(order_id: uuid.UUID, item_id: str):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status") or "").strip().lower()
    if new_status not in VALID_ITEM_STATUSES:
        return jsonify({"success": False, "message": "Invalid item status"}), 400

    try:
        item_variants = _uuid_variants(item_id)
    except ValueError:
        return jsonify({"success": False, "message": "Invalid item ID"}), 400

    now = datetime.now(timezone.utc)
    with db.get_db() as session:
        order = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item))
            .where(Order.id == order_id)
        ).unique().scalar_one_or_none()
        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        order_item = next((line for line in order.items if str(line.id) in item_variants or line.id.hex in item_variants), None)
        if not order_item:
            return jsonify({"success": False, "message": "Order item not found"}), 404

        order_item.status = new_status
        if new_status == "preparing":
            order_item.started_at = now
        if new_status == "ready":
            order_item.ready_at = now

        all_ready = bool(order.items) and all((line.status or "pending") == "ready" for line in order.items)
        if all_ready and order.status != "ready":
            order.status = "ready"

        session.commit()
        session.refresh(order)
        session.refresh(order_item)
        serialized = serialize_order(order)
        payload = {
            "type": "item_status_update",
            "order_id": str(order.id),
            "item_id": str(order_item.id),
            "menu_item_id": str(order_item.menu_item_id),
            "item_name": order_item.menu_item.name if order_item.menu_item else "",
            "status": new_status,
            "table_id": str(order.table_id) if order.table_id else None,
            "all_ready": all_ready,
        }

    broker.publish("kitchen", "item_status_update", payload)
    broker.publish(f"order:{order_topic_id(payload['order_id'])}", "item_status_update", payload)
    if all_ready:
        broker.publish("kitchen", "order.updated", serialized)
        broker.publish(f"order:{order_topic_id(payload['order_id'])}", "order.updated", serialized)
        broadcast("order_updated", {"order": serialized})
        broadcast("orders_update", {"action": "status_changed", "order_ids": [payload["order_id"]], "status": "ready", "orders": [serialized]})

    return jsonify({"success": True, "item_id": payload["item_id"], "status": new_status, "all_ready": all_ready})


@bp.post("/kitchen/orders/<uuid:order_id>/items/bulk-status")
@require_role("staff")
def bulk_update_order_item_status(order_id: uuid.UUID):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status") or "").strip().lower()
    if new_status not in {"preparing", "ready"}:
        return jsonify({"success": False, "message": "Invalid item status"}), 400
    raw_item_ids = data.get("item_ids") or []
    if not isinstance(raw_item_ids, list) or not raw_item_ids:
        return jsonify({"success": False, "message": "item_ids are required"}), 400
    try:
        requested = {variant for item_id in raw_item_ids for variant in _uuid_variants(str(item_id))}
    except ValueError:
        return jsonify({"success": False, "message": "Invalid item ID"}), 400

    now = datetime.now(timezone.utc)
    with db.get_db() as session:
        order = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item))
            .where(Order.id == order_id)
        ).unique().scalar_one_or_none()
        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        updated_items = []
        for line in order.items:
            if str(line.id) in requested or line.id.hex in requested:
                line.status = new_status
                if new_status == "preparing":
                    line.started_at = now
                if new_status == "ready":
                    line.ready_at = now
                updated_items.append(line)
        if len(updated_items) != len(raw_item_ids):
            return jsonify({"success": False, "message": "One or more order items were not found"}), 404

        all_ready = bool(order.items) and all((line.status or "pending") == "ready" for line in order.items)
        if all_ready and order.status != "ready":
            order.status = "ready"
        session.commit()
        session.refresh(order)
        serialized = serialize_order(order)
        updated_payload = [
            {
                "item_id": str(line.id),
                "menu_item_id": str(line.menu_item_id),
                "item_name": line.menu_item.name if line.menu_item else "",
                "status": line.status,
            }
            for line in updated_items
        ]
        payload = {
            "type": "bulk_item_status_update",
            "order_id": str(order.id),
            "updated_item_ids": [item["item_id"] for item in updated_payload],
            "items": updated_payload,
            "status": new_status,
            "all_ready": all_ready,
        }

    broker.publish("kitchen", "bulk_item_status_update", payload)
    broker.publish(f"order:{order_topic_id(payload['order_id'])}", "bulk_item_status_update", payload)
    if all_ready:
        broker.publish("kitchen", "order.updated", serialized)
        broker.publish(f"order:{order_topic_id(payload['order_id'])}", "order.updated", serialized)
        broadcast("order_updated", {"order": serialized})
        broadcast("orders_update", {"action": "status_changed", "order_ids": [payload["order_id"]], "status": "ready", "orders": [serialized]})

    return jsonify({"success": True, "updated": len(updated_payload), "items": updated_payload, "all_ready": all_ready})


@bp.get("/kds/stations")
@require_role("staff")
def get_kds_stations():
    with db.get_db() as session:
        stations = session.execute(
            select(KitchenStation).where(KitchenStation.active == True).order_by(KitchenStation.display_order)
        ).scalars().all()
        result = []
        now = datetime.now(timezone.utc)
        for st in stations:
            st_dict = st.to_dict()
            counts = {
                "pending": 0,
                "preparing": 0,
                "ready": 0,
                "delayed": 0,
            }
            tickets = session.execute(
                select(KOT).where(KOT.station_id == st.id, KOT.status.in_(["PENDING", "PREPARING", "READY"]))
            ).scalars().all()
            for t in tickets:
                if t.status == "PENDING":
                    counts["pending"] += 1
                elif t.status == "PREPARING":
                    counts["preparing"] += 1
                elif t.status == "READY":
                    counts["ready"] += 1
                if t.created_at:
                    c_time = t.created_at if t.created_at.tzinfo else t.created_at.replace(tzinfo=timezone.utc)
                    if (now - c_time).total_seconds() > 1200:
                        counts["delayed"] += 1

            st_dict["ticket_counts"] = counts
            result.append(st_dict)

    return jsonify({"success": True, "stations": result, "data": result})


@bp.get("/kds/tickets")
@require_role("staff")
def get_kds_tickets():
    station_id = request.args.get("station_id")
    status = request.args.get("status", "PENDING,PREPARING,READY")

    with db.get_db() as session:
        query = (
            select(KOT)
            .options(
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
                joinedload(KOT.items).joinedload(KOTItem.menu_item),
            )
            .order_by(
                KOT.priority.desc(),
                KOT.created_at.asc(),
            )
        )

        if station_id and station_id != "all":
            try:
                query = query.where(KOT.station_id == uuid.UUID(station_id))
            except ValueError:
                pass

        statuses = [s.strip().upper() for s in status.split(",") if s.strip()]
        if statuses:
            query = query.where(KOT.status.in_(statuses))

        tickets = session.execute(query).unique().scalars().all()
        now = datetime.now(timezone.utc)
        result = []
        for t in tickets:
            t_dict = t.to_dict()
            elapsed_sec = 0
            if t.created_at:
                c_time = t.created_at if t.created_at.tzinfo else t.created_at.replace(tzinfo=timezone.utc)
                elapsed_sec = max(0, int((now - c_time).total_seconds()))

            t_dict["elapsed_seconds"] = elapsed_sec
            t_dict["elapsed_minutes"] = elapsed_sec // 60
            if elapsed_sec <= 600:
                t_dict["urgency"] = "NORMAL"
            elif elapsed_sec <= 1200:
                t_dict["urgency"] = "ATTENTION"
            else:
                t_dict["urgency"] = "DELAYED"
            result.append(t_dict)

    return jsonify({"success": True, "tickets": result, "data": result, "count": len(result)})


@bp.post("/kds/tickets/<kot_id>/bump")
@require_role("staff")
def bump_kot_ticket(kot_id: str):
    try:
        k_uuid = uuid.UUID(str(kot_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid KOT ID"}), 400

    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        kot = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.items).joinedload(KOTItem.order_item),
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
            )
            .where(KOT.id == k_uuid)
        ).unique().scalar_one_or_none()

        if not kot:
            return jsonify({"success": False, "message": "KOT not found"}), 404

        old_status = kot.status
        if old_status == "PENDING":
            new_status = "PREPARING"
            kot.started_at = now
            for item in kot.items:
                item.status = "PREPARING"
                if item.order_item:
                    item.order_item.status = "preparing"
                    item.order_item.started_at = now
            if kot.order and kot.order.status == "pending":
                kot.order.status = "preparing"
                kot.order.preparing_at = now

        elif old_status == "PREPARING":
            new_status = "READY"
            kot.ready_at = now
            for item in kot.items:
                item.status = "READY"
                item.ready_at = now
                if item.order_item:
                    item.order_item.status = "ready"
                    item.order_item.ready_at = now

            sibling_kots = session.execute(
                select(KOT).where(KOT.order_id == kot.order_id, KOT.id != kot.id, KOT.status != "CANCELLED")
            ).scalars().all()
            all_kots_ready = all(k.status in ("READY", "SERVED") for k in sibling_kots)
            if all_kots_ready and kot.order and kot.order.status != "ready":
                kot.order.status = "ready"

        elif old_status == "READY":
            new_status = "SERVED"
            kot.served_at = now
            for item in kot.items:
                item.status = "SERVED"
                if item.order_item:
                    item.order_item.status = "served"

            sibling_kots = session.execute(
                select(KOT).where(KOT.order_id == kot.order_id, KOT.id != kot.id, KOT.status != "CANCELLED")
            ).scalars().all()
            all_kots_served = all(k.status == "SERVED" for k in sibling_kots)
            if all_kots_served and kot.order and kot.order.status != "served":
                kot.order.status = "served"
                kot.order.served_at = now
        else:
            return jsonify({"success": False, "message": f"Cannot bump ticket from status '{old_status}'"}), 400

        kot.status = new_status
        kot_dict = kot.to_dict()
        session.commit()

    broker.publish("kitchen", "kot_bumped", {"kot_id": str(k_uuid), "old_status": old_status, "new_status": new_status, "kot": kot_dict})
    broadcast("kds_update", {"action": "ticket_bumped", "kot": kot_dict})
    broadcast("tables_update", {"action": "kot_status_changed", "kot_id": str(k_uuid), "status": new_status, "table_id": kot_dict.get("table_id")})

    return jsonify({
        "success": True,
        "message": f"KOT #{kot_dict['kot_number']} bumped from {old_status} to {new_status}",
        "kot": kot_dict,
        "old_status": old_status,
        "new_status": new_status,
    })


@bp.post("/kds/tickets/<kot_id>/recall")
@require_role("staff")
def recall_kot_ticket(kot_id: str):
    try:
        k_uuid = uuid.UUID(str(kot_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid KOT ID"}), 400

    with db.get_db() as session:
        kot = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.items).joinedload(KOTItem.order_item),
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
            )
            .where(KOT.id == k_uuid)
        ).unique().scalar_one_or_none()

        if not kot:
            return jsonify({"success": False, "message": "KOT not found"}), 404

        old_status = kot.status
        if old_status == "SERVED":
            new_status = "READY"
        elif old_status == "READY":
            new_status = "PREPARING"
        elif old_status == "PREPARING":
            new_status = "PENDING"
        else:
            return jsonify({"success": False, "message": f"Cannot recall ticket from status '{old_status}'"}), 400

        kot.status = new_status
        for item in kot.items:
            item.status = new_status
            if item.order_item:
                item.order_item.status = new_status.lower()

        kot_dict = kot.to_dict()
        session.commit()

    broadcast("kds_update", {"action": "ticket_recalled", "kot": kot_dict})
    broadcast("tables_update", {"action": "kot_status_changed", "kot_id": str(k_uuid), "status": new_status, "table_id": kot_dict.get("table_id")})

    return jsonify({
        "success": True,
        "message": f"KOT #{kot_dict['kot_number']} recalled from {old_status} to {new_status}",
        "kot": kot_dict,
    })

