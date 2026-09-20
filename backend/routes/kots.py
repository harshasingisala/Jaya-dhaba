from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import db
from audit import audit
from auth import require_role
from events import broker, order_topic_id
from models import KitchenStation, MenuItem, Order, OrderItem, RestaurantTable, KOT, KOTItem
from realtime import broadcast
from services.kot_generator import generate_kots_for_order, resolve_station_for_item
from validators import ValidationError, body, integer, raw_text

logger = logging.getLogger(__name__)

bp = Blueprint("kots", __name__, url_prefix="/api")

VALID_KOT_STATUSES = {"PENDING", "PREPARING", "READY", "SERVED", "CANCELLED"}


@bp.get("/kots")
@require_role("staff")
def list_kots():
    station_id = request.args.get("station_id")
    status = request.args.get("status")
    order_id = request.args.get("order_id")
    table_id = request.args.get("table_id")
    limit = min(int(request.args.get("limit", 50)), 100)

    with db.get_db() as session:
        query = (
            select(KOT)
            .options(
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
                joinedload(KOT.items).joinedload(KOTItem.menu_item),
            )
            .order_by(KOT.created_at.desc())
        )

        if station_id:
            try:
                query = query.where(KOT.station_id == uuid.UUID(station_id))
            except ValueError:
                pass

        if status:
            statuses = [s.strip().upper() for s in status.split(",") if s.strip()]
            if statuses:
                query = query.where(KOT.status.in_(statuses))

        if order_id:
            try:
                query = query.where(KOT.order_id == uuid.UUID(order_id))
            except ValueError:
                pass

        if table_id:
            try:
                query = query.where(KOT.table_id == uuid.UUID(table_id))
            except ValueError:
                pass

        kots = session.execute(query.limit(limit)).unique().scalars().all()
        result = [k.to_dict() for k in kots]

    return jsonify({"success": True, "kots": result, "data": result, "count": len(result)})


@bp.get("/kots/<kot_id>")
@require_role("staff")
def get_kot(kot_id: str):
    try:
        k_uuid = uuid.UUID(str(kot_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid KOT ID"}), 400

    with db.get_db() as session:
        kot = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
                joinedload(KOT.items).joinedload(KOTItem.menu_item),
            )
            .where(KOT.id == k_uuid)
        ).unique().scalar_one_or_none()

        if not kot:
            return jsonify({"success": False, "message": "KOT not found"}), 404

        result = kot.to_dict()

    return jsonify({"success": True, "kot": result, "data": result})


@bp.post("/kots")
@require_role("staff")
def create_kots():
    data = body()
    order_id_raw = data.get("order_id")
    if not order_id_raw:
        return jsonify({"success": False, "message": "order_id is required"}), 400

    try:
        order_uuid = uuid.UUID(str(order_id_raw))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid order ID format"}), 400

    priority = str(data.get("priority", "NORMAL")).upper()
    if priority not in {"NORMAL", "HIGH", "VIP", "REFIRE"}:
        priority = "NORMAL"

    waiter_name = str(data.get("waiter_name", "")).strip()

    with db.get_db() as session:
        order = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.table))
            .where(Order.id == order_uuid)
        ).unique().scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        if waiter_name and not order.waiter_name:
            order.waiter_name = waiter_name

        # Find items that do NOT yet have an associated KOTItem
        existing_kot_item_ids = {
            row[0]
            for row in session.execute(
                select(KOTItem.order_item_id)
                .join(KOT, KOT.id == KOTItem.kot_id)
                .where(KOT.order_id == order.id, KOT.status != "CANCELLED")
            ).all()
        }

        unrouted_items = [item for item in order.items if item.id not in existing_kot_item_ids and (item.qty or 0) > 0]

        if not unrouted_items:
            # If all items already routed, check if refire requested
            if priority == "REFIRE":
                unrouted_items = order.items
            else:
                return jsonify({
                    "success": False,
                    "message": "All items for this order have already been dispatched to kitchen stations",
                }), 400

        kots = generate_kots_for_order(
            session=session,
            order=order,
            order_items=unrouted_items,
            kot_type="REGULAR",
            priority=priority,
            waiter_name=waiter_name or order.waiter_name,
        )

        if order.status == "pending":
            order.status = "confirmed"
            order.prep_stage = "prepping"

        session.commit()

        # Reload KOTs with relationships for serialization
        kot_ids = [k.id for k in kots]
        loaded_kots = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
                joinedload(KOT.items).joinedload(KOTItem.menu_item),
            )
            .where(KOT.id.in_(kot_ids))
        ).unique().scalars().all()

        serialized_kots = [k.to_dict() for k in loaded_kots]

        audit(
            session,
            "kot.created",
            "order",
            str(order.id),
            {
                "kot_count": len(serialized_kots),
                "kot_numbers": [k["kot_number"] for k in serialized_kots],
                "priority": priority,
            },
        )
        session.commit()

    # Realtime broadcasts
    broker.publish("kitchen", "kots_created", {"order_id": str(order_uuid), "kots": serialized_kots})
    broker.publish(f"order:{order_topic_id(str(order_uuid))}", "kots_created", {"kots": serialized_kots})
    broadcast("kds_update", {"action": "kots_created", "order_id": str(order_uuid), "kots": serialized_kots})
    broadcast("tables_update", {"action": "kot_dispatched", "order_id": str(order_uuid)})

    return jsonify({
        "success": True,
        "message": f"Generated {len(serialized_kots)} KOT(s) across kitchen stations",
        "kots": serialized_kots,
        "data": serialized_kots,
    }), 201


@bp.post("/kots/add-on")
@require_role("staff")
def create_addon_kot():
    data = body()
    order_id_raw = data.get("order_id")
    items_data = data.get("items") or []

    if not order_id_raw:
        return jsonify({"success": False, "message": "order_id is required"}), 400

    try:
        order_uuid = uuid.UUID(str(order_id_raw))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid order ID format"}), 400

    if not items_data or not isinstance(items_data, list):
        return jsonify({"success": False, "message": "items array is required for add-on KOT"}), 400

    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        order = session.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.menu_item), joinedload(Order.table))
            .where(Order.id == order_uuid)
        ).unique().scalar_one_or_none()

        if not order:
            return jsonify({"success": False, "message": "Order not found"}), 404

        if order.status in ("served", "cancelled") or order.is_archived:
            return jsonify({"success": False, "message": "Cannot add items to a completed or cancelled order"}), 400

        new_order_items = []
        addon_subtotal = 0

        for it in items_data:
            m_id_raw = it.get("menu_item_id")
            qty = int(it.get("quantity") or it.get("qty") or 1)
            notes = str(it.get("special_note") or it.get("notes") or "").strip()
            if not m_id_raw or qty <= 0:
                continue

            menu_item = session.get(MenuItem, uuid.UUID(str(m_id_raw)))
            if not menu_item:
                continue

            portion = str(it.get("portion") or "full").lower()
            portion_id_raw = it.get("portion_id")
            p_uuid = None
            if portion_id_raw:
                try:
                    p_uuid = uuid.UUID(str(portion_id_raw))
                except Exception:
                    pass

            from services.pricing_engine import PricingEngine
            unit_price, resolved_p_id, resolved_p_name, _ = PricingEngine.resolve_price(
                session,
                menu_item=menu_item,
                portion_name=portion,
                portion_id=p_uuid,
                channel=order.order_type or "dine_in",
                outlet_id=order.outlet_id,
                tenant_id=order.tenant_id,
            )
            addon_subtotal += unit_price * qty

            oi = OrderItem(
                order_id=order.id,
                menu_item_id=menu_item.id,
                portion_id=resolved_p_id,
                portion_name=resolved_p_name,
                base_unit_price=unit_price,
                qty=qty,
                unit_price=unit_price,
                special_note=notes,
                is_addon=True,
                addon_added_at=now,
                status="pending",
            )
            session.add(oi)
            new_order_items.append(oi)

        if not new_order_items:
            return jsonify({"success": False, "message": "No valid menu items found in request"}), 400

        # Update order financials
        order.subtotal = int(order.subtotal or 0) + addon_subtotal
        added_tax = int(round(addon_subtotal * 0.05))
        order.tax = int(order.tax or 0) + added_tax
        order.total = order.subtotal + order.tax + int(order.parcel_charge or 0) - int(order.discount_amount or 0) + int(order.round_off or 0)

        session.flush()

        # Generate KOTs exclusively for the newly added items
        kots = generate_kots_for_order(
            session=session,
            order=order,
            order_items=new_order_items,
            kot_type="ADDON",
            priority="NORMAL",
            waiter_name=order.waiter_name,
        )

        session.commit()

        kot_ids = [k.id for k in kots]
        loaded_kots = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
                joinedload(KOT.items).joinedload(KOTItem.menu_item),
            )
            .where(KOT.id.in_(kot_ids))
        ).unique().scalars().all()

        serialized_kots = [k.to_dict() for k in loaded_kots]

        order_total = int(order.total or 0)
        audit(
            session,
            "kot.addon",
            "order",
            str(order.id),
            {
                "addon_items_count": len(new_order_items),
                "kot_numbers": [k["kot_number"] for k in serialized_kots],
                "new_order_total": order_total,
            },
        )
        session.commit()

    broker.publish("kitchen", "kots_created", {"order_id": str(order_uuid), "kots": serialized_kots, "is_addon": True})
    broadcast("kds_update", {"action": "addon_kot_created", "order_id": str(order_uuid), "kots": serialized_kots})
    broadcast("order_updated", {"order_ids": [str(order_uuid)], "total": order_total})

    return jsonify({
        "success": True,
        "message": f"Added items and created {len(serialized_kots)} ADD-ON KOT(s)",
        "kots": serialized_kots,
        "data": serialized_kots,
        "new_order_total": order_total,
    }), 201


@bp.patch("/kots/<kot_id>/status")
@require_role("staff")
def update_kot_status(kot_id: str):
    data = body()
    new_status = str(data.get("status") or "").strip().upper()
    if new_status not in VALID_KOT_STATUSES:
        return jsonify({"success": False, "message": f"Invalid KOT status '{new_status}'"}), 400

    try:
        k_uuid = uuid.UUID(str(kot_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid KOT ID"}), 400

    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        kot = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.items),
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
            )
            .where(KOT.id == k_uuid)
        ).unique().scalar_one_or_none()

        if not kot:
            return jsonify({"success": False, "message": "KOT not found"}), 404

        old_status = kot.status
        kot.status = new_status

        if new_status == "PREPARING":
            if not kot.started_at:
                kot.started_at = now
            for item in kot.items:
                item.status = "PREPARING"
                if item.order_item:
                    item.order_item.status = "preparing"
                    item.order_item.started_at = now

        elif new_status == "READY":
            kot.ready_at = now
            for item in kot.items:
                item.status = "READY"
                item.ready_at = now
                if item.order_item:
                    item.order_item.status = "ready"
                    item.order_item.ready_at = now

        elif new_status == "SERVED":
            kot.served_at = now
            for item in kot.items:
                item.status = "SERVED"
                if item.order_item:
                    item.order_item.status = "served"

        elif new_status == "CANCELLED":
            kot.cancelled_at = now
            kot.cancel_reason = str(data.get("reason", "Cancelled by staff")).strip()
            for item in kot.items:
                item.status = "CANCELLED"
                if item.order_item:
                    item.order_item.status = "cancelled"

        session.commit()
        session.refresh(kot)
        kot_dict = kot.to_dict()

        audit(
            session,
            "kot.status_change",
            "kot",
            str(kot.id),
            {"old_status": old_status, "new_status": new_status, "kot_number": kot.kot_number},
        )
        session.commit()

    broadcast("kds_update", {"action": "kot_status_changed", "kot": kot_dict})
    broadcast("tables_update", {"action": "kot_status_changed", "kot_id": str(k_uuid), "status": new_status})

    return jsonify({"success": True, "kot": kot_dict, "data": kot_dict})


@bp.post("/kots/<kot_id>/reprint")
@require_role("staff")
def reprint_kot(kot_id: str):
    data = body()
    reason = str(data.get("reason", "Printer ticket reprint")).strip()

    try:
        k_uuid = uuid.UUID(str(kot_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid KOT ID"}), 400

    with db.get_db() as session:
        kot = session.execute(
            select(KOT)
            .options(
                joinedload(KOT.station),
                joinedload(KOT.table),
                joinedload(KOT.order),
                joinedload(KOT.items).joinedload(KOTItem.menu_item),
            )
            .where(KOT.id == k_uuid)
        ).unique().scalar_one_or_none()

        if not kot:
            return jsonify({"success": False, "message": "KOT not found"}), 404

        kot_dict = kot.to_dict()

        audit(
            session,
            "kot.reprint",
            "kot",
            str(kot.id),
            {"kot_number": kot.kot_number, "reason": reason},
        )
        session.commit()

    return jsonify({
        "success": True,
        "message": f"KOT #{kot_dict['kot_number']} reprint logged",
        "kot": kot_dict,
        "data": kot_dict,
    })


@bp.post("/kds/items/<item_id>/toggle-86")
@require_role("staff")
def toggle_item_availability(item_id: str):
    """
    Toggles the 86 (unavailable) flag for a menu item directly from KDS.
    """
    try:
        m_uuid = uuid.UUID(str(item_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid item ID"}), 400

    data = body()
    explicit_available = data.get("available")

    with db.get_db() as session:
        menu_item = session.get(MenuItem, m_uuid)
        if not menu_item:
            return jsonify({"success": False, "message": "Menu item not found"}), 404

        if explicit_available is not None:
            menu_item.available = bool(explicit_available)
        else:
            menu_item.available = not bool(menu_item.available)

        new_status = menu_item.available
        item_name = menu_item.name
        audit(
            session,
            "menu.availability_toggle",
            "menu_item",
            str(menu_item.id),
            {"item_name": item_name, "available": new_status},
        )
        session.commit()

    broadcast("menu_update", {"action": "item_availability_changed", "item_id": str(m_uuid), "available": new_status})
    broadcast("kds_update", {"action": "item_availability_changed", "item_id": str(m_uuid), "available": new_status})

    return jsonify({
        "success": True,
        "item_id": str(m_uuid),
        "item_name": item_name,
        "available": new_status,
        "message": f"{item_name} is now {'Available' if new_status else '86 (Unavailable)'}",
    })
