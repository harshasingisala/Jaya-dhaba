from __future__ import annotations
"""
Authoritative Inventory Routes for Phase 3B

Provides APIs for:
- Raw Materials management
- Unit Conversions
- Stock Batches & Append-Only Ledger
- Stock Valuation & Low Stock alerts
- Stock Count Sessions & Variance Adjustments
- Wastage Recording
"""


from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional
import uuid
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request, g
from sqlalchemy import select, desc
import db
from auth import require_role
from audit import audit
from models import (
    RawMaterial,
    UnitConversion,
    StockBatch,
    StockLedgerEntry,
    StockCountSession,
    StockCountItem,
    WastageRecord,
    AuditLog,
    OutboxEvent,
)
from request_context import get_current_context, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.unit_converter import convert_quantity, InvalidUnitConversionError
from services.fifo_fefo_engine import deplete_raw_material_stock, InsufficientStockError

logger = logging.getLogger(__name__)

bp = Blueprint("inventory", __name__, url_prefix="/api/inventory")


def get_tenant_and_outlet() -> tuple[uuid.UUID, uuid.UUID]:
    ctx = get_current_context()
    t_id = getattr(g, "tenant_id", None) or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
    o_id = getattr(g, "outlet_id", None) or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)
    return uuid.UUID(str(t_id)), uuid.UUID(str(o_id))


# ==========================================
# 1. RAW MATERIALS
# ==========================================

@bp.route("/materials", methods=["GET"])
@require_role("staff")
def list_raw_materials():
    t_id, o_id = get_tenant_and_outlet()
    category = request.args.get("category")
    session = db.db_session()
    try:
        stmt = select(RawMaterial).where(
            RawMaterial.tenant_id == t_id,
            RawMaterial.outlet_id == o_id,
        )
        if category:
            stmt = stmt.where(RawMaterial.category == category)
        stmt = stmt.order_by(RawMaterial.name.asc())
        materials = session.scalars(stmt).all()
        return jsonify({
            "status": "success",
            "data": [m.to_dict() for m in materials],
        }), 200
    finally:
        session.close()


@bp.route("/materials", methods=["POST"])
@require_role("manager")
def create_raw_material():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    sku = (data.get("sku") or "").strip()
    base_unit = (data.get("base_unit") or "").strip().lower()

    if not name or not base_unit:
        return jsonify({"status": "error", "message": "name and base_unit are required"}), 400

    if not sku:
        sku = f"RM-{uuid.uuid4().hex[:6].upper()}"

    session = db.db_session()
    try:
        # Check SKU uniqueness within tenant/outlet
        existing = session.scalars(
            select(RawMaterial).where(
                RawMaterial.tenant_id == t_id,
                RawMaterial.outlet_id == o_id,
                RawMaterial.sku == sku,
            )
        ).first()
        if existing:
            return jsonify({"status": "error", "message": f"SKU '{sku}' already exists"}), 400

        actor_id = getattr(g, "user_id", None)
        actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

        rm = RawMaterial(
            tenant_id=t_id,
            outlet_id=o_id,
            sku=sku,
            name=name,
            category=data.get("category", "general"),
            base_unit=base_unit,
            purchase_unit=data.get("purchase_unit", base_unit).lower(),
            storage_unit=data.get("storage_unit", base_unit).lower(),
            current_stock=Decimal(str(data.get("current_stock", "0.000"))),
            reorder_level=Decimal(str(data.get("reorder_level", "0.000"))),
            par_level=Decimal(str(data.get("par_level", "0.000"))),
            cost_per_unit=Decimal(str(data.get("cost_per_unit", "0.0000"))),
            is_active=data.get("is_active", True),
        )
        session.add(rm)
        session.flush()

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="raw_material_created",
            entity_name="raw_materials",
            entity_id=str(rm.id),
            details={"sku": rm.sku, "name": rm.name, "base_unit": rm.base_unit},
        )
        session.commit()
        return jsonify({"status": "success", "data": rm.to_dict()}), 201
    except Exception as e:
        session.rollback()
        logger.exception("Failed to create raw material")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/materials/<material_id>", methods=["GET"])
@require_role("staff")
def get_raw_material(material_id: str):
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        m_uuid = uuid.UUID(material_id)
        rm = session.get(RawMaterial, m_uuid)
        if not rm or rm.tenant_id != t_id or rm.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Raw material not found"}), 404
        return jsonify({"status": "success", "data": rm.to_dict()}), 200
    finally:
        session.close()


@bp.route("/materials/<material_id>", methods=["PUT"])
@require_role("manager")
def update_raw_material(material_id: str):
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    session = db.db_session()
    try:
        m_uuid = uuid.UUID(material_id)
        rm = session.get(RawMaterial, m_uuid)
        if not rm or rm.tenant_id != t_id or rm.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Raw material not found"}), 404

        actor_id = getattr(g, "user_id", None)
        actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

        if "name" in data:
            rm.name = data["name"].strip()
        if "category" in data:
            rm.category = data["category"]
        if "reorder_level" in data:
            rm.reorder_level = Decimal(str(data["reorder_level"]))
        if "par_level" in data:
            rm.par_level = Decimal(str(data["par_level"]))
        if "cost_per_unit" in data:
            rm.cost_per_unit = Decimal(str(data["cost_per_unit"]))
        if "is_active" in data:
            rm.is_active = bool(data["is_active"])

        rm.version += 1
        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="raw_material_updated",
            entity_name="raw_materials",
            entity_id=str(rm.id),
            details={"version": rm.version, "name": rm.name},
        )
        session.commit()
        return jsonify({"status": "success", "data": rm.to_dict()}), 200
    except Exception as e:
        session.rollback()
        logger.exception("Failed to update raw material")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


# ==========================================
# 2. UNIT CONVERSIONS
# ==========================================

@bp.route("/conversions", methods=["GET"])
@require_role("staff")
def list_conversions():
    t_id, _ = get_tenant_and_outlet()
    session = db.db_session()
    try:
        convs = session.scalars(
            select(UnitConversion).where(UnitConversion.tenant_id == t_id)
        ).all()
        return jsonify({"status": "success", "data": [c.to_dict() for c in convs]}), 200
    finally:
        session.close()


@bp.route("/conversions", methods=["POST"])
@require_role("manager")
def create_or_update_conversion():
    t_id, _ = get_tenant_and_outlet()
    data = request.get_json() or {}
    from_unit = (data.get("from_unit") or "").strip().lower()
    to_unit = (data.get("to_unit") or "").strip().lower()
    factor_str = str(data.get("conversion_factor") or "0")

    try:
        factor = Decimal(factor_str)
        if factor <= Decimal("0"):
            return jsonify({"status": "error", "message": "conversion_factor must be positive"}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Invalid conversion_factor Decimal"}), 400

    if not from_unit or not to_unit:
        return jsonify({"status": "error", "message": "from_unit and to_unit are required"}), 400

    session = db.db_session()
    try:
        conv = session.scalars(
            select(UnitConversion).where(
                UnitConversion.tenant_id == t_id,
                UnitConversion.from_unit == from_unit,
                UnitConversion.to_unit == to_unit,
            )
        ).first()

        if conv:
            conv.conversion_factor = factor
        else:
            conv = UnitConversion(
                tenant_id=t_id,
                from_unit=from_unit,
                to_unit=to_unit,
                conversion_factor=factor,
            )
            session.add(conv)

        session.commit()
        return jsonify({"status": "success", "data": conv.to_dict()}), 201
    except Exception as e:
        session.rollback()
        logger.exception("Failed to save unit conversion")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


# ==========================================
# 3. STOCK BATCHES & LEDGER
# ==========================================

@bp.route("/batches", methods=["GET"])
@require_role("staff")
def list_batches():
    t_id, o_id = get_tenant_and_outlet()
    rm_id = request.args.get("raw_material_id")
    status = request.args.get("status")

    session = db.db_session()
    try:
        stmt = select(StockBatch).where(
            StockBatch.tenant_id == t_id,
            StockBatch.outlet_id == o_id,
        )
        if rm_id:
            stmt = stmt.where(StockBatch.raw_material_id == uuid.UUID(rm_id))
        if status:
            stmt = stmt.where(StockBatch.status == status)
        stmt = stmt.order_by(desc(StockBatch.received_at))
        batches = session.scalars(stmt).all()
        return jsonify({"status": "success", "data": [b.to_dict() for b in batches]}), 200
    finally:
        session.close()


@bp.route("/ledger", methods=["GET"])
@bp.route("/transactions", methods=["GET"])
@require_role("staff")
def list_ledger():
    t_id, o_id = get_tenant_and_outlet()
    rm_id = request.args.get("raw_material_id")
    tx_type = request.args.get("transaction_type")

    session = db.db_session()
    try:
        stmt = select(StockLedgerEntry).where(
            StockLedgerEntry.tenant_id == t_id,
            StockLedgerEntry.outlet_id == o_id,
        )
        if rm_id:
            stmt = stmt.where(StockLedgerEntry.raw_material_id == uuid.UUID(rm_id))
        if tx_type:
            stmt = stmt.where(StockLedgerEntry.transaction_type == tx_type)
        stmt = stmt.order_by(desc(StockLedgerEntry.created_at)).limit(100)
        entries = session.scalars(stmt).all()
        return jsonify({"status": "success", "data": [e.to_dict() for e in entries]}), 200
    finally:
        session.close()


@bp.route("/valuation", methods=["GET"])
@require_role("staff")
def get_inventory_valuation():
    """
    Computes inventory valuation by evaluating all active batches.
    Total value = sum(remaining_quantity * unit_cost)
    """
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        batches = session.scalars(
            select(StockBatch).where(
                StockBatch.tenant_id == t_id,
                StockBatch.outlet_id == o_id,
                StockBatch.status == "ACTIVE",
                StockBatch.remaining_quantity > Decimal("0.000"),
            )
        ).all()

        total_value = Decimal("0.00")
        material_breakdown: dict[str, dict[str, Any]] = {}

        for b in batches:
            val = (Decimal(str(b.remaining_quantity)) * Decimal(str(b.unit_cost))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            total_value += val

            rm_str = str(b.raw_material_id)
            if rm_str not in material_breakdown:
                material_breakdown[rm_str] = {
                    "raw_material_id": rm_str,
                    "name": b.raw_material.name if b.raw_material else "Unknown",
                    "total_quantity": Decimal("0.000"),
                    "unit": b.unit,
                    "total_value": Decimal("0.00"),
                }
            material_breakdown[rm_str]["total_quantity"] += Decimal(str(b.remaining_quantity))
            material_breakdown[rm_str]["total_value"] += val

        return jsonify({
            "status": "success",
            "data": {
                "total_valuation": float(total_value),
                "active_batches_count": len(batches),
                "materials": [
                    {
                        "raw_material_id": v["raw_material_id"],
                        "name": v["name"],
                        "total_quantity": float(v["total_quantity"]),
                        "unit": v["unit"],
                        "total_value": float(v["total_value"]),
                    }
                    for v in material_breakdown.values()
                ],
            }
        }), 200
    finally:
        session.close()


@bp.route("/low-stock", methods=["GET"])
@require_role("staff")
def get_low_stock():
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        materials = session.scalars(
            select(RawMaterial).where(
                RawMaterial.tenant_id == t_id,
                RawMaterial.outlet_id == o_id,
                RawMaterial.active.is_(True),
                RawMaterial.current_stock <= RawMaterial.reorder_level,
            )
        ).all()
        return jsonify({
            "status": "success",
            "data": [m.to_dict() for m in materials],
        }), 200
    finally:
        session.close()


# ==========================================
# 4. STOCK COUNT SESSIONS
# ==========================================

@bp.route("/stock-counts/start", methods=["POST"])
@bp.route("/stock-counts", methods=["POST"])
@require_role("manager")
def start_stock_count():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        session_no = data.get("session_number") or f"SC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        scs = StockCountSession(
            tenant_id=t_id,
            outlet_id=o_id,
            session_number=session_no,
            status="IN_PROGRESS",
            actor_id=actor_uuid,
        )
        session.add(scs)
        session.flush()

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="stock_count_started",
            entity_name="stock_count_sessions",
            entity_id=str(scs.id),
            details={"session_number": scs.session_number},
        )
        session.commit()
        return jsonify({"status": "success", "data": scs.to_dict()}), 201
    except Exception as e:
        session.rollback()
        logger.exception("Failed to start stock count")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/stock-counts/<session_id>/record", methods=["POST"])
@bp.route("/stock-counts/<session_id>/items", methods=["POST"])
@require_role("manager")
def record_stock_count_item(session_id: str):
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    raw_material_id = data.get("raw_material_id")
    counted_qty_str = str(data.get("counted_quantity", "0.000"))

    if not raw_material_id:
        return jsonify({"status": "error", "message": "raw_material_id is required"}), 400

    session = db.db_session()
    try:
        scs = session.get(StockCountSession, uuid.UUID(session_id))
        if not scs or scs.tenant_id != t_id or scs.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Stock count session not found"}), 404
        if scs.status != "IN_PROGRESS":
            return jsonify({"status": "error", "message": f"Session is {scs.status}, cannot record items"}), 400

        rm = session.get(RawMaterial, uuid.UUID(raw_material_id))
        if not rm or rm.tenant_id != t_id or rm.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Raw material not found"}), 404

        counted_qty = Decimal(counted_qty_str).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        expected_qty = Decimal(str(rm.current_stock)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        variance_qty = (counted_qty - expected_qty).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

        # Check existing item in session
        sc_item = session.scalars(
            select(StockCountItem).where(
                StockCountItem.session_id == scs.id,
                StockCountItem.raw_material_id == rm.id,
            )
        ).first()

        if sc_item:
            sc_item.expected_quantity = expected_qty
            sc_item.counted_quantity = counted_qty
            sc_item.variance_quantity = variance_qty
            sc_item.notes = data.get("notes", sc_item.notes)
        else:
            sc_item = StockCountItem(
                session_id=scs.id,
                raw_material_id=rm.id,
                expected_quantity=expected_qty,
                counted_quantity=counted_qty,
                variance_quantity=variance_qty,
                unit=rm.base_unit,
                notes=data.get("notes"),
            )
            session.add(sc_item)

        session.commit()
        return jsonify({"status": "success", "data": sc_item.to_dict()}), 200
    except Exception as e:
        session.rollback()
        logger.exception("Failed to record stock count item")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/stock-counts/<session_id>/finalize", methods=["POST"])
@require_role("manager")
def finalize_stock_count(session_id: str):
    """
    Finalizes stock count session:
    1. Reconciles variance by creating append-only StockLedgerEntry
    2. Updates RawMaterial.current_stock to counted_quantity
    3. Changes status to FINALIZED
    """
    t_id, o_id = get_tenant_and_outlet()
    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        scs = session.get(StockCountSession, uuid.UUID(session_id))
        if not scs or scs.tenant_id != t_id or scs.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Stock count session not found"}), 404
        if scs.status != "IN_PROGRESS":
            return jsonify({"status": "error", "message": f"Session already {scs.status}"}), 400

        now = datetime.now(timezone.utc)
        for item in scs.items:
            variance = item.variance_quantity
            if variance != Decimal("0.000"):
                rm = item.raw_material or session.get(RawMaterial, item.raw_material_id)
                unit_cost = Decimal(str(rm.cost_per_unit or 0))
                total_variance_cost = (abs(variance) * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                # Record adjustment ledger entry
                ledger = StockLedgerEntry(
                    tenant_id=t_id,
                    outlet_id=o_id,
                    raw_material_id=rm.id,
                    transaction_type="STOCK_COUNT",
                    quantity=variance,
                    unit=rm.base_unit,
                    unit_cost=unit_cost,
                    total_cost=total_variance_cost,
                    reference_type="stock_count",
                    reference_id=str(scs.id),
                    actor_id=actor_uuid,
                    reason=f"Stock count variance for session {scs.session_number}: {variance} {rm.base_unit}",
                )
                session.add(ledger)
                # Overwrite current_stock with physical counted quantity
                rm.current_stock = item.counted_quantity

        scs.status = "FINALIZED"
        scs.finalized_at = now

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="stock_count_finalized",
            entity_name="stock_count_sessions",
            entity_id=str(scs.id),
            details={"session_number": scs.session_number, "items_count": len(scs.items)},
        )
        session.commit()
        return jsonify({"status": "success", "data": scs.to_dict()}), 200
    except Exception as e:
        session.rollback()
        logger.exception("Failed to finalize stock count")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/stock-counts", methods=["GET"])
@require_role("staff")
def list_stock_counts():
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        sessions = session.scalars(
            select(StockCountSession)
            .where(
                StockCountSession.tenant_id == t_id,
                StockCountSession.outlet_id == o_id,
            )
            .order_by(desc(StockCountSession.created_at))
        ).all()
        return jsonify({"status": "success", "data": [s.to_dict() for s in sessions]}), 200
    finally:
        session.close()


# ==========================================
# 5. WASTAGE
# ==========================================

@bp.route("/wastage", methods=["POST"])
@require_role("manager")
def record_wastage():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    raw_material_id = data.get("raw_material_id")
    quantity_str = str(data.get("quantity", "0.000"))
    unit = (data.get("unit") or "").strip()
    reason = (data.get("reason") or "SPOILAGE").strip()

    if not raw_material_id:
        return jsonify({"status": "error", "message": "raw_material_id is required"}), 400

    try:
        qty = Decimal(quantity_str).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if qty <= Decimal("0.000"):
            return jsonify({"status": "error", "message": "quantity must be positive"}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Invalid quantity"}), 400

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        rm_uuid = uuid.UUID(raw_material_id)
        rm = session.get(RawMaterial, rm_uuid)
        if not rm or rm.tenant_id != t_id or rm.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Raw material not found"}), 404

        wastage_id = uuid.uuid4()
        # Deplete batches via FEFO/FIFO
        slices = deplete_raw_material_stock(
            session=session,
            tenant_id=t_id,
            outlet_id=o_id,
            raw_material_id=rm.id,
            quantity_to_deplete=qty,
            unit=unit or rm.base_unit,
            transaction_type="WASTAGE",
            reference_type="wastage",
            reference_id=str(wastage_id),
            actor_id=actor_uuid,
            reason=f"Wastage: {reason} - {data.get('notes', '')}",
        )

        total_cost = sum(Decimal(str(s["total_cost"])) for s in slices).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        first_batch_id = slices[0]["batch_id"] if slices else None

        w_record = WastageRecord(
            id=wastage_id,
            tenant_id=t_id,
            outlet_id=o_id,
            raw_material_id=rm.id,
            batch_id=first_batch_id,
            quantity=qty,
            unit=unit or rm.base_unit,
            cost_impact=total_cost,
            reason=reason,
            actor_id=actor_uuid,
            notes=data.get("notes"),
        )
        session.add(w_record)

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="wastage_recorded",
            entity_name="wastage_records",
            entity_id=str(w_record.id),
            details={"raw_material": rm.name, "quantity": str(qty), "cost": str(total_cost)},
        )
        session.commit()
        return jsonify({"status": "success", "data": w_record.to_dict()}), 201
    except InsufficientStockError as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to record wastage")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/wastage", methods=["GET"])
@require_role("staff")
def list_wastage():
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        records = session.scalars(
            select(WastageRecord)
            .where(
                WastageRecord.tenant_id == t_id,
                WastageRecord.outlet_id == o_id,
            )
            .order_by(desc(WastageRecord.created_at))
            .limit(100)
        ).all()
        return jsonify({"status": "success", "data": [r.to_dict() for r in records]}), 200
    finally:
        session.close()


# ==========================================
# 6. MANUAL STOCK ADJUSTMENT
# ==========================================

@bp.route("/adjust", methods=["POST"])
@bp.route("/adjustments", methods=["POST"])
@require_role("manager")
def adjust_stock():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    raw_material_id = data.get("raw_material_id")
    delta_str = str(data.get("delta") if "delta" in data else data.get("quantity", "0.000"))
    reason = (data.get("reason") or "Manual adjustment").strip()

    if not raw_material_id:
        return jsonify({"status": "error", "message": "raw_material_id is required"}), 400

    try:
        delta = Decimal(delta_str).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if delta == Decimal("0.000"):
            return jsonify({"status": "error", "message": "delta must be non-zero"}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Invalid delta"}), 400

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        rm_uuid = uuid.UUID(raw_material_id)
        rm = session.get(RawMaterial, rm_uuid)
        if not rm or rm.tenant_id != t_id or rm.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Raw material not found"}), 404

        if delta < Decimal("0.000"):
            # Deplete via FIFO/FEFO
            deplete_qty = abs(delta)
            slices = deplete_raw_material_stock(
                session=session,
                tenant_id=t_id,
                outlet_id=o_id,
                raw_material_id=rm.id,
                quantity_to_deplete=deplete_qty,
                unit=rm.base_unit,
                transaction_type="ADJUSTMENT",
                reference_type="manual_adjustment",
                reference_id=str(uuid.uuid4()),
                actor_id=actor_uuid,
                reason=reason,
            )
        else:
            # Increase stock by adding a new adjustment batch
            now = datetime.now(timezone.utc)
            unit_cost = Decimal(str(rm.cost_per_unit or 0))
            adj_batch = StockBatch(
                tenant_id=t_id,
                outlet_id=o_id,
                raw_material_id=rm.id,
                batch_number=f"ADJ-{uuid.uuid4().hex[:6].upper()}",
                received_quantity=delta,
                remaining_quantity=delta,
                unit=rm.base_unit,
                unit_cost=unit_cost,
                purchase_date=now.date() if hasattr(now, "date") else now,
                received_at=now,
                status="ACTIVE",
            )
            session.add(adj_batch)
            session.flush()

            ledger = StockLedgerEntry(
                tenant_id=t_id,
                outlet_id=o_id,
                raw_material_id=rm.id,
                batch_id=adj_batch.id,
                transaction_type="ADJUSTMENT",
                quantity=delta,
                unit=rm.base_unit,
                unit_cost=unit_cost,
                total_cost=(delta * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                reference_type="manual_adjustment",
                reference_id=str(adj_batch.id),
                actor_id=actor_uuid,
                reason=reason,
            )
            session.add(ledger)
            rm.current_stock = (rm.current_stock + delta).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="stock_adjusted",
            entity_name="raw_materials",
            entity_id=str(rm.id),
            details={"delta": str(delta), "new_stock": str(rm.current_stock), "reason": reason},
        )
        session.commit()
        return jsonify({"status": "success", "data": rm.to_dict()}), 200
    except InsufficientStockError as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to adjust stock")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()
