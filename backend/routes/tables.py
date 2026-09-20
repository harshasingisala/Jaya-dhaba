from __future__ import annotations

import io
import re
import secrets
import uuid
import zipfile
from datetime import datetime, time, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request, send_file
from sqlalchemy import select

import db
from audit import audit
from auth import require_role
from models import Floor, Section, KitchenStation, RestaurantTable, Order, KOT
from qr_sessions import create_table_session, generate_qr_token, verify_qr_token
from rate_limits import enforce_limit
from realtime import broadcast
from validators import ValidationError, body, boolean, integer, raw_text, reject_unknown


bp = Blueprint("tables", __name__, url_prefix="/api")
IST = timezone(timedelta(hours=5, minutes=30))


def _table_number_from_label(label: str) -> int | None:
    match = re.search(r"(\d+)", str(label or ""))
    return int(match.group(1)) if match else None


def _table_url(table) -> str:
    base_url = current_app.config.get("QR_BASE_URL") or "https://jayadhaba.online"
    base_url = str(base_url).rstrip("/")
    token = generate_qr_token(str(table["id"]), table_version=str(table["qr_token"]))
    return f"{base_url}/menu?t={token}"


def _table_id_variants(table_id: str) -> tuple[str, str]:
    try:
        parsed = uuid.UUID(str(table_id))
    except ValueError:
        raise ValidationError("Invalid table ID") from None
    return str(parsed), parsed.hex


def _new_db_uuid() -> str:
    value = uuid.uuid4()
    return str(value) if db.engine.dialect.name == "postgresql" else value.hex


def _table_dict(row) -> dict:
    payload = dict(row)
    payload["id"] = str(payload["id"])
    payload["active"] = bool(payload.get("active"))
    payload["table_number"] = _table_number_from_label(payload.get("label")) or payload.get("label")
    payload["display_name"] = payload.get("label") or f"Table {payload['table_number']}"
    payload["status"] = payload.get("status") or ("OCCUPIED" if payload.get("active_order_id") else "AVAILABLE")
    payload["shape"] = payload.get("shape") or "square"
    payload["x"] = payload.get("x") or 0
    payload["y"] = payload.get("y") or 0
    payload["width"] = payload.get("width") or 100
    payload["height"] = payload.get("height") or 100
    payload["rotation"] = payload.get("rotation") or 0
    payload["floor_id"] = str(payload["floor_id"]) if payload.get("floor_id") else None
    payload["section_id"] = str(payload["section_id"]) if payload.get("section_id") else None
    payload["merged_into_table_id"] = str(payload["merged_into_table_id"]) if payload.get("merged_into_table_id") else None
    payload["occupied_at"] = str(payload["occupied_at"]) if payload.get("occupied_at") else None
    payload["reserved_at"] = str(payload["reserved_at"]) if payload.get("reserved_at") else None
    payload["qr_url"] = _table_url(payload)
    payload["active_order"] = None
    if payload.get("active_order_id"):
        created_at_val = payload.get("active_order_created_at")
        elapsed_min = 0
        if created_at_val:
            try:
                if isinstance(created_at_val, str):
                    c_time = datetime.fromisoformat(created_at_val.replace("Z", "+00:00"))
                else:
                    c_time = created_at_val
                if c_time.tzinfo is None:
                    c_time = c_time.replace(tzinfo=timezone.utc)
                elapsed_min = max(0, int((datetime.now(timezone.utc) - c_time).total_seconds() / 60))
            except Exception:
                elapsed_min = 0

        payload["active_order"] = {
            "id": str(payload["active_order_id"]),
            "order_number": payload.get("active_order_number"),
            "status": payload.get("active_order_status"),
            "total": int(payload.get("active_order_total") or 0),
            "guest_name": payload.get("active_order_guest_name") or "Guest",
            "waiter_name": payload.get("active_order_waiter_name") or "",
            "item_count": int(payload.get("active_order_item_count") or 0),
            "created_at": str(created_at_val) if created_at_val else None,
            "elapsed_minutes": elapsed_min,
        }
        if payload["status"] == "AVAILABLE":
            payload["status"] = "OCCUPIED"

    payload["is_free"] = payload["active_order"] is None and payload["status"] == "AVAILABLE"
    for key in (
        "active_order_id",
        "active_order_number",
        "active_order_status",
        "active_order_total",
        "active_order_guest_name",
        "active_order_waiter_name",
        "active_order_item_count",
        "active_order_created_at",
    ):
        payload.pop(key, None)
    return payload


def _table_select_sql(where_clause: str = "") -> str:
    return f"""
        SELECT
            t.*,
            (
                SELECT o.id
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_id,
            (
                SELECT o.status
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_status,
            (
                SELECT o.order_number
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_number,
            (
                SELECT o.total
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_total,
            (
                SELECT o.guest_name
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_guest_name,
            (
                SELECT o.waiter_name
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_waiter_name,
            (
                SELECT COALESCE(SUM(oi.qty), 0)
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.id
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                  AND o.id = (
                    SELECT latest.id
                    FROM orders latest
                    WHERE latest.table_id = t.id
                      AND COALESCE(latest.is_archived, false) = false
                      AND latest.status NOT IN ('served', 'cancelled')
                    ORDER BY latest.created_at DESC
                    LIMIT 1
                  )
            ) AS active_order_item_count,
            (
                SELECT o.created_at
                FROM orders o
                WHERE o.table_id = t.id
                  AND COALESCE(o.is_archived, false) = false
                  AND o.status NOT IN ('served', 'cancelled')
                ORDER BY o.created_at DESC
                LIMIT 1
            ) AS active_order_created_at
        FROM tables t
        {where_clause}
    """


def _sort_tables(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda row: (_table_number_from_label(row.get("label")) or 9999, str(row.get("label") or "")))


def _resolve_table(conn, table_number: str):
    number = integer(table_number, "table", 1, 500)
    row = conn.execute(
        _table_select_sql("WHERE t.active = true AND (t.label = ? OR t.label = ?)"),
        (f"Table {number}", str(number)),
    ).fetchone()
    return row


def _make_qr_png(url: str) -> bytes:
    import qrcode

    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=3)
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@bp.get("/tables/resolve")
def resolve_table():
    table_number = request.args.get("table", "").strip()
    if not table_number:
        return jsonify({"success": False, "message": "table is required"}), 400
    with db.connect(current_app.config["DATABASE_URL"]) as conn:
        row = _resolve_table(conn, table_number)
    if not row:
        return jsonify({"success": False, "message": "Table not found"}), 404
    table = _table_dict(row)
    return jsonify({"success": True, "table": table, "data": table})


@bp.post("/qr/verify")
def verify_qr():
    data = request.get_json(silent=True) or {}
    token = raw_text(data.get("token") or data.get("t"), "token", 2048)
    payload = verify_qr_token(token)
    if not payload:
        return jsonify({"success": False, "message": "Invalid or expired QR code"}), 403

    table_id = str(payload["table"])
    rate_limited = enforce_limit(f"qr_scan:{table_id}", 20, 60)
    if rate_limited is not None:
        return rate_limited

    id_variants = _table_id_variants(table_id)
    with db.transaction(current_app.config["DATABASE_URL"]) as conn:
        row = conn.execute(
            _table_select_sql("WHERE t.id IN (?, ?) AND t.active = true"),
            id_variants,
        ).fetchone()
        if not row:
            return jsonify({"success": False, "message": "Table not found"}), 404
        table = _table_dict(row)
        if not secrets.compare_digest(str(table.get("qr_token") or ""), str(payload.get("v") or "")):
            audit(conn, "qr.scan_rejected", "table", table["id"], {"reason": "version_mismatch"})
            return jsonify({"success": False, "message": "This QR code has been replaced. Please ask staff for a fresh QR."}), 403
        session_id = create_table_session(table["id"], restaurant_id=str(payload["restaurant"]))
        audit(conn, "qr.scan", "table", table["id"], {"restaurant_id": payload["restaurant"]})

    return jsonify({
        "success": True,
        "session_id": session_id,
        "table_session": session_id,
        "table": table,
        "data": {"session_id": session_id, "table_session": session_id, "table": table},
    })


@bp.get("/admin/tables")
@require_role("staff")
def list_tables():
    with db.connect(current_app.config["DATABASE_URL"]) as conn:
        rows = conn.execute(_table_select_sql()).fetchall()
    tables = _sort_tables([_table_dict(row) for row in rows])
    return jsonify({"success": True, "tables": tables, "data": tables})


@bp.post("/admin/tables/bulk")
@require_role("admin")
def bulk_create_tables():
    data = body()
    reject_unknown(data, {"count", "capacity"})
    count = integer(data.get("count"), "count", 1, 50)
    capacity = integer(data.get("capacity", 4), "capacity", 1, 50)
    created = []

    with db.transaction(current_app.config["DATABASE_URL"]) as conn:
        for number in range(1, count + 1):
            label = f"Table {number}"
            existing = conn.execute("SELECT * FROM tables WHERE label = ?", (label,)).fetchone()
            if not existing:
                table_id = _new_db_uuid()
                conn.execute(
                    "INSERT INTO tables (id, qr_token, label, capacity, active) VALUES (?, ?, ?, ?, true)",
                    (table_id, str(uuid.uuid4()), label, capacity),
                )
                created.append(table_id)
                audit(conn, "table.bulk_create", "table", table_id, {"label": label})

        rows = conn.execute(_table_select_sql()).fetchall()

    tables = [
        table for table in _sort_tables([_table_dict(row) for row in rows])
        if isinstance(table.get("table_number"), int) and table["table_number"] <= count
    ]
    return jsonify({"success": True, "created": len(created), "tables": tables, "data": tables}), 201


@bp.route("/admin/tables/<table_id>/qr-code", methods=["GET", "POST"])
@require_role("admin")
def table_qr_code(table_id: str):
    id_variants = _table_id_variants(table_id)
    with db.connect(current_app.config["DATABASE_URL"]) as conn:
        table = conn.execute("SELECT * FROM tables WHERE id IN (?, ?)", id_variants).fetchone()
    if not table:
        return jsonify({"success": False, "message": "Table not found"}), 404
    png = _make_qr_png(_table_url(table))
    return send_file(
        io.BytesIO(png),
        mimetype="image/png",
        as_attachment=False,
        download_name=f"jaya-dhaba-{str(table['label']).lower().replace(' ', '-')}-qr.png",
    )


@bp.post("/admin/tables/<table_id>/rotate-qr")
@require_role("admin")
def rotate_table_qr(table_id: str):
    id_variants = _table_id_variants(table_id)
    now = datetime.now(timezone.utc)
    new_token = str(uuid.uuid4())
    with db.transaction(current_app.config["DATABASE_URL"]) as conn:
        table = conn.execute("SELECT * FROM tables WHERE id IN (?, ?)", id_variants).fetchone()
        if not table:
            return jsonify({"success": False, "message": "Table not found"}), 404
        conn.execute(
            "UPDATE tables SET qr_token = ?, qr_rotated_at = ? WHERE id = ?",
            (new_token, now, table["id"]),
        )
        audit(conn, "table.qr_rotate", "table", table["id"])
        row = conn.execute(_table_select_sql("WHERE t.id = ?"), (table["id"],)).fetchone()
    table_payload = _table_dict(row)
    broadcast("tables_update", {"action": "qr_rotated", "table": table_payload})
    return jsonify({"success": True, "table": table_payload, "data": table_payload})


@bp.post("/admin/tables/qr-codes")
@require_role("admin")
def bulk_qr_codes():
    memory = io.BytesIO()
    with db.connect(current_app.config["DATABASE_URL"]) as conn:
        rows = conn.execute("SELECT * FROM tables ORDER BY label").fetchall()
    tables = _sort_tables([dict(row) for row in rows])
    with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for table in tables:
            filename = f"jaya-dhaba-{str(table['label']).lower().replace(' ', '-')}-qr.png"
            archive.writestr(filename, _make_qr_png(_table_url(table)))
    memory.seek(0)
    return send_file(memory, mimetype="application/zip", as_attachment=True, download_name="jaya-dhaba-table-qrs.zip")


@bp.patch("/admin/tables/<table_id>/clear")
@require_role("admin")
def clear_table(table_id: str):
    id_variants = _table_id_variants(table_id)
    now = datetime.now(timezone.utc)
    with db.transaction(current_app.config["DATABASE_URL"]) as conn:
        table = conn.execute("SELECT * FROM tables WHERE id IN (?, ?)", id_variants).fetchone()
        if not table:
            return jsonify({"success": False, "message": "Table not found"}), 404
        rows = conn.execute(
            """
            SELECT id FROM orders
            WHERE table_id = ?
              AND COALESCE(is_archived, false) = false
              AND status NOT IN ('cancelled')
            ORDER BY created_at DESC
            """,
            (table["id"],),
        ).fetchall()
        for row in rows:
            conn.execute(
                """
                UPDATE orders
                SET status = 'served', served_at = COALESCE(served_at, ?), is_archived = true, archived_at = ?
                WHERE id = ?
                """,
                (now, now, row["id"]),
            )
            audit(conn, "table.clear", "order", row["id"], {"table_id": str(table["id"])})

    order_ids = [str(row["id"]) for row in rows]
    if order_ids:
        broadcast("orders_update", {"action": "cleared", "order_ids": order_ids, "count": len(order_ids)})
        broadcast("order_updated", {"order_ids": order_ids, "status": "served", "archived": True})
        broadcast("analytics_update", {"action": "orders_changed"})
    broadcast("tables_update", {"action": "table_cleared", "table_id": str(table["id"])})
    return jsonify({"success": True, "cleared": len(order_ids), "order_ids": order_ids})


@bp.patch("/admin/tables/<table_id>")
@require_role("admin")
def update_table(table_id: str):
    id_variants = _table_id_variants(table_id)
    data = body()
    reject_unknown(data, {"label", "capacity", "active"})
    if not data:
        raise ValidationError("At least one field is required")
    with db.transaction(current_app.config["DATABASE_URL"]) as conn:
        existing = conn.execute("SELECT * FROM tables WHERE id IN (?, ?)", id_variants).fetchone()
        if not existing:
            return jsonify({"success": False, "message": "Table not found"}), 404
        label = raw_text(data.get("label"), "label", 80) if "label" in data else existing["label"]
        capacity = integer(data.get("capacity"), "capacity", 1, 50) if "capacity" in data else existing["capacity"]
        active = boolean(data.get("active"), "active") if "active" in data else bool(existing["active"])
        conn.execute(
            "UPDATE tables SET label = ?, capacity = ?, active = ? WHERE id = ?",
            (label, capacity, active, existing["id"]),
        )
        audit(conn, "table.update", "table", existing["id"], {"fields": sorted(data.keys())})
        row = conn.execute(_table_select_sql("WHERE t.id = ?"), (existing["id"],)).fetchone()
    table = _table_dict(row)
    broadcast("tables_update", {"action": "table_updated", "table": table})
    return jsonify({"success": True, "table": table, "data": table})


@bp.get("/tables/layout")
@require_role("staff")
def get_tables_layout():
    with db.get_db() as session:
        floors = session.execute(select(Floor).where(Floor.active == True).order_by(Floor.display_order)).scalars().all()
        sections = session.execute(select(Section).where(Section.active == True).order_by(Section.display_order)).scalars().all()
        floors_dict = [f.to_dict() for f in floors]
        sections_dict = [s.to_dict() for s in sections]

    with db.connect(current_app.config["DATABASE_URL"]) as conn:
        rows = conn.execute(_table_select_sql("WHERE t.active = true")).fetchall()
    
    tables_list = _sort_tables([_table_dict(row) for row in rows])

    metrics = {
        "total": len(tables_list),
        "occupied": 0,
        "available": 0,
        "reserved": 0,
        "billed": 0,
        "cleaning": 0,
        "blocked": 0,
        "active_revenue": 0,
    }
    for tbl in tables_list:
        st = (tbl.get("status") or "AVAILABLE").upper()
        key = st.lower()
        if key in metrics:
            metrics[key] += 1
        else:
            metrics["available"] += 1
        if tbl.get("active_order"):
            metrics["active_revenue"] += int(tbl["active_order"].get("total") or 0)

    return jsonify({
        "success": True,
        "floors": floors_dict,
        "sections": sections_dict,
        "tables": tables_list,
        "metrics": metrics,
    })


@bp.post("/tables/<table_id>/transfer")
@require_role("staff")
def transfer_table(table_id: str):
    data = body()
    target_table_id = data.get("target_table_id")
    if not target_table_id:
        return jsonify({"success": False, "message": "target_table_id is required"}), 400
    
    reason = data.get("reason", "Customer requested table transfer")

    try:
        source_uuid = uuid.UUID(str(table_id))
        target_uuid = uuid.UUID(str(target_table_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid table ID format"}), 400

    if source_uuid == target_uuid:
        return jsonify({"success": False, "message": "Source and target table cannot be the same"}), 400

    # Deterministic lock ordering
    ordered_ids = sorted([source_uuid, target_uuid], key=lambda u: str(u))
    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        query = select(RestaurantTable).where(RestaurantTable.id.in_(ordered_ids))
        if session.bind.dialect.name == "postgresql":
            query = query.with_for_update()
        locked_tables = {tbl.id: tbl for tbl in session.execute(query).scalars()}

        source_tbl = locked_tables.get(source_uuid)
        target_tbl = locked_tables.get(target_uuid)

        if not source_tbl:
            return jsonify({"success": False, "message": "Source table not found"}), 404
        if not target_tbl:
            return jsonify({"success": False, "message": "Target table not found"}), 404

        if not target_tbl.active:
            return jsonify({"success": False, "message": "Target table is inactive"}), 400

        # Concurrency safety: check if target is occupied or has active order
        if target_tbl.status in ("OCCUPIED", "BLOCKED") or target_tbl.active_order_id is not None:
            return jsonify({
                "success": False,
                "message": f"Target table '{target_tbl.label}' is currently occupied or unavailable",
            }), 409

        # Active order on source table
        active_order = session.execute(
            select(Order)
            .where(
                Order.table_id == source_tbl.id,
                Order.is_archived == False,
                Order.status.not_in(["served", "cancelled"]),
            )
            .order_by(Order.created_at.desc())
        ).scalars().first()

        if not active_order and source_tbl.active_order_id:
            active_order = session.execute(
                select(Order).where(Order.id == source_tbl.active_order_id)
            ).scalars().first()

        if not active_order:
            return jsonify({"success": False, "message": f"Table '{source_tbl.label}' has no active order to transfer"}), 400

        order_id_str = str(active_order.id)
        order_num = active_order.order_number

        # Update order table reference
        active_order.table_id = target_tbl.id

        # Update active KOTs
        active_kots = session.execute(
            select(KOT).where(KOT.order_id == active_order.id, KOT.status.not_in(["SERVED", "CANCELLED"]))
        ).scalars().all()
        for k in active_kots:
            k.table_id = target_tbl.id

        # Update table states
        target_tbl.active_order_id = active_order.id
        target_tbl.status = "OCCUPIED"
        target_tbl.occupied_at = source_tbl.occupied_at or now

        source_tbl.active_order_id = None
        source_tbl.status = "CLEANING"
        source_tbl.occupied_at = None

        source_label = source_tbl.label
        target_label = target_tbl.label

        audit(
            session,
            "table.transfer",
            "order",
            order_id_str,
            {
                "from_table_id": str(source_tbl.id),
                "from_table_label": source_label,
                "to_table_id": str(target_tbl.id),
                "to_table_label": target_label,
                "order_number": order_num,
                "reason": reason,
            },
        )
        session.commit()

    broadcast("tables_update", {
        "action": "table_transferred",
        "from_table_id": str(source_uuid),
        "to_table_id": str(target_uuid),
        "order_id": order_id_str,
        "order_number": order_num,
    })
    broadcast("order_updated", {
        "order_ids": [order_id_str],
        "table_id": str(target_uuid),
        "table_label": target_label,
    })

    return jsonify({
        "success": True,
        "message": f"Order #{order_num} transferred from {source_label} to {target_label}",
        "order_id": order_id_str,
        "source_table_id": str(source_uuid),
        "target_table_id": str(target_uuid),
    })


@bp.post("/tables/merge")
@require_role("staff")
def merge_tables():
    data = body()
    primary_table_id = data.get("primary_table_id")
    secondary_table_ids = data.get("secondary_table_ids") or []
    reason = data.get("reason", "Combined dining party")

    if not primary_table_id:
        return jsonify({"success": False, "message": "primary_table_id is required"}), 400
    if not secondary_table_ids or not isinstance(secondary_table_ids, list):
        return jsonify({"success": False, "message": "secondary_table_ids list is required"}), 400

    try:
        primary_uuid = uuid.UUID(str(primary_table_id))
        secondary_uuids = [uuid.UUID(str(s_id)) for s_id in secondary_table_ids]
    except ValueError:
        return jsonify({"success": False, "message": "Invalid table ID format"}), 400

    if primary_uuid in secondary_uuids:
        return jsonify({"success": False, "message": "Primary table cannot be in secondary tables list"}), 400

    all_uuids = sorted(list(set([primary_uuid] + secondary_uuids)), key=lambda u: str(u))

    with db.get_db() as session:
        query = select(RestaurantTable).where(RestaurantTable.id.in_(all_uuids))
        if session.bind.dialect.name == "postgresql":
            query = query.with_for_update()
        locked_tables = {tbl.id: tbl for tbl in session.execute(query).scalars()}

        primary_tbl = locked_tables.get(primary_uuid)
        if not primary_tbl:
            return jsonify({"success": False, "message": "Primary table not found"}), 404

        primary_order = session.execute(
            select(Order).where(
                Order.table_id == primary_tbl.id,
                Order.is_archived == False,
                Order.status.not_in(["served", "cancelled"]),
            ).order_by(Order.created_at.desc())
        ).scalars().first()

        for s_uuid in secondary_uuids:
            sec_tbl = locked_tables.get(s_uuid)
            if not sec_tbl:
                return jsonify({"success": False, "message": f"Secondary table {s_uuid} not found"}), 404
            if not sec_tbl.active:
                return jsonify({"success": False, "message": f"Secondary table '{sec_tbl.label}' is inactive"}), 400

            sec_order = session.execute(
                select(Order).where(
                    Order.table_id == sec_tbl.id,
                    Order.is_archived == False,
                    Order.status.not_in(["served", "cancelled"]),
                ).order_by(Order.created_at.desc())
            ).scalars().first()

            if sec_order and primary_order:
                for item in sec_order.items:
                    item.order_id = primary_order.id
                primary_order.subtotal += sec_order.subtotal
                primary_order.tax += sec_order.tax
                primary_order.total += sec_order.total
                sec_order.status = "cancelled"
                sec_order.is_archived = True
                sec_order.archived_at = datetime.now(timezone.utc)
            elif sec_order and not primary_order:
                sec_order.table_id = primary_tbl.id
                primary_tbl.active_order_id = sec_order.id
                primary_order = sec_order

            sec_tbl.merged_into_table_id = primary_tbl.id
            sec_tbl.status = "OCCUPIED"
            sec_tbl.active_order_id = None

        if primary_tbl.status == "AVAILABLE":
            primary_tbl.status = "OCCUPIED"
            primary_tbl.occupied_at = datetime.now(timezone.utc)

        primary_label = primary_tbl.label

        audit(
            session,
            "table.merge",
            "table",
            str(primary_tbl.id),
            {
                "primary_table": primary_label,
                "merged_tables": [locked_tables[u].label for u in secondary_uuids if u in locked_tables],
                "reason": reason,
            },
        )
        session.commit()

    broadcast("tables_update", {
        "action": "tables_merged",
        "primary_table_id": str(primary_uuid),
        "secondary_table_ids": [str(u) for u in secondary_uuids],
    })

    return jsonify({
        "success": True,
        "message": f"Merged {len(secondary_uuids)} table(s) into {primary_label}",
        "primary_table_id": str(primary_uuid),
    })


@bp.post("/tables/<table_id>/unmerge")
@require_role("staff")
def unmerge_table(table_id: str):
    try:
        t_uuid = uuid.UUID(str(table_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid table ID format"}), 400

    with db.get_db() as session:
        tbl = session.execute(select(RestaurantTable).where(RestaurantTable.id == t_uuid)).scalars().first()
        if not tbl:
            return jsonify({"success": False, "message": "Table not found"}), 404

        tbl_label = tbl.label
        prev_merged_id = str(tbl.merged_into_table_id) if tbl.merged_into_table_id else None
        tbl.merged_into_table_id = None
        tbl.status = "AVAILABLE"
        tbl.active_order_id = None
        tbl.occupied_at = None

        audit(session, "table.unmerge", "table", str(tbl.id), {"unmerged_from": prev_merged_id})
        session.commit()

    broadcast("tables_update", {"action": "table_unmerged", "table_id": str(t_uuid)})
    return jsonify({"success": True, "message": f"Table {tbl_label} unmerged successfully"})


@bp.patch("/tables/<table_id>/status")
@require_role("staff")
def update_table_status(table_id: str):
    data = body()
    new_status = data.get("status")
    if not new_status:
        return jsonify({"success": False, "message": "status is required"}), 400

    new_status = str(new_status).strip().upper()
    valid_statuses = {"AVAILABLE", "OCCUPIED", "RESERVED", "BILLED", "CLEANING", "BLOCKED"}
    if new_status not in valid_statuses:
        return jsonify({"success": False, "message": f"Invalid status '{new_status}'. Must be one of: {sorted(list(valid_statuses))}"}), 400

    try:
        t_uuid = uuid.UUID(str(table_id))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid table ID format"}), 400

    now = datetime.now(timezone.utc)

    with db.get_db() as session:
        tbl = session.execute(select(RestaurantTable).where(RestaurantTable.id == t_uuid)).scalars().first()
        if not tbl:
            return jsonify({"success": False, "message": "Table not found"}), 404

        old_status = tbl.status
        tbl.status = new_status
        if new_status == "AVAILABLE":
            tbl.occupied_at = None
            tbl.reserved_at = None
            tbl.active_order_id = None
            tbl.merged_into_table_id = None
        elif new_status == "OCCUPIED" and not tbl.occupied_at:
            tbl.occupied_at = now
        elif new_status == "RESERVED":
            tbl.reserved_at = now

        audit(
            session,
            "table.status_change",
            "table",
            str(tbl.id),
            {"old_status": old_status, "new_status": new_status},
        )
        session.commit()
        tbl_dict = tbl.to_dict()

    broadcast("tables_update", {"action": "table_status_updated", "table": tbl_dict})
    return jsonify({"success": True, "table": tbl_dict, "data": tbl_dict})
