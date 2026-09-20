from __future__ import annotations
"""
Authoritative Procurement Routes for Phase 3B

Provides APIs for:
- Supplier Management
- Purchase Orders & State Machine
- Goods Receipt Notes (GRN) & Actual Cost Capture
- Stock Batch Generation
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
    Supplier,
    PurchaseOrder,
    PurchaseOrderItem,
    GoodsReceipt,
    GoodsReceiptItem,
    RawMaterial,
)
from request_context import get_current_context, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.procurement_engine import (
    transition_po_status,
    process_goods_receipt,
    InvalidPOStateTransitionError,
    GRNValidationError,
)

logger = logging.getLogger(__name__)

bp = Blueprint("procurement", __name__, url_prefix="/api/procurement")


def get_tenant_and_outlet() -> tuple[uuid.UUID, uuid.UUID]:
    ctx = get_current_context()
    t_id = getattr(g, "tenant_id", None) or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
    o_id = getattr(g, "outlet_id", None) or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)
    return uuid.UUID(str(t_id)), uuid.UUID(str(o_id))


# ==========================================
# 1. SUPPLIERS
# ==========================================

@bp.route("/suppliers", methods=["GET"])
@require_role("staff")
def list_suppliers():
    t_id, _ = get_tenant_and_outlet()
    session = db.db_session()
    try:
        suppliers = session.scalars(
            select(Supplier)
            .where(Supplier.tenant_id == t_id)
            .order_by(Supplier.name.asc())
        ).all()
        return jsonify({"status": "success", "data": [s.to_dict() for s in suppliers]}), 200
    finally:
        session.close()


@bp.route("/suppliers", methods=["POST"])
@require_role("manager")
def create_supplier():
    t_id, _ = get_tenant_and_outlet()
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"status": "error", "message": "Supplier name is required"}), 400

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        supplier = Supplier(
            tenant_id=t_id,
            name=name,
            contact_name=data.get("contact_name"),
            email=data.get("email"),
            phone=data.get("phone"),
            gstin=data.get("gstin"),
            payment_terms=data.get("payment_terms", "NET30"),
            address=data.get("address"),
            is_active=data.get("is_active", True),
        )
        session.add(supplier)
        session.flush()

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="supplier_created",
            entity_name="suppliers",
            entity_id=str(supplier.id),
            details={"name": supplier.name},
        )
        session.commit()
        return jsonify({"status": "success", "data": supplier.to_dict()}), 201
    except Exception as e:
        session.rollback()
        logger.exception("Failed to create supplier")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/suppliers/<supplier_id>", methods=["GET"])
@require_role("staff")
def get_supplier(supplier_id: str):
    t_id, _ = get_tenant_and_outlet()
    session = db.db_session()
    try:
        sup = session.get(Supplier, uuid.UUID(supplier_id))
        if not sup or sup.tenant_id != t_id:
            return jsonify({"status": "error", "message": "Supplier not found"}), 404
        return jsonify({"status": "success", "data": sup.to_dict()}), 200
    finally:
        session.close()


@bp.route("/suppliers/<supplier_id>", methods=["PUT"])
@require_role("manager")
def update_supplier(supplier_id: str):
    t_id, _ = get_tenant_and_outlet()
    data = request.get_json() or {}
    session = db.db_session()
    try:
        sup = session.get(Supplier, uuid.UUID(supplier_id))
        if not sup or sup.tenant_id != t_id:
            return jsonify({"status": "error", "message": "Supplier not found"}), 404

        if "name" in data:
            sup.name = data["name"].strip()
        if "contact_name" in data:
            sup.contact_name = data["contact_name"]
        if "email" in data:
            sup.email = data["email"]
        if "phone" in data:
            sup.phone = data["phone"]
        if "gstin" in data:
            sup.gstin = data["gstin"]
        if "payment_terms" in data:
            sup.payment_terms = data["payment_terms"]
        if "address" in data:
            sup.address = data["address"]
        if "is_active" in data:
            sup.is_active = bool(data["is_active"])

        session.commit()
        return jsonify({"status": "success", "data": sup.to_dict()}), 200
    except Exception as e:
        session.rollback()
        logger.exception("Failed to update supplier")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


# ==========================================
# 2. PURCHASE ORDERS
# ==========================================

@bp.route("/purchase-orders", methods=["GET"])
@require_role("staff")
def list_purchase_orders():
    t_id, o_id = get_tenant_and_outlet()
    status = request.args.get("status")
    supplier_id = request.args.get("supplier_id")

    session = db.db_session()
    try:
        stmt = select(PurchaseOrder).where(
            PurchaseOrder.tenant_id == t_id,
            PurchaseOrder.outlet_id == o_id,
        )
        if status:
            stmt = stmt.where(PurchaseOrder.status == status)
        if supplier_id:
            stmt = stmt.where(PurchaseOrder.supplier_id == uuid.UUID(supplier_id))

        stmt = stmt.order_by(desc(PurchaseOrder.created_at))
        pos = session.scalars(stmt).all()
        return jsonify({"status": "success", "data": [p.to_dict() for p in pos]}), 200
    finally:
        session.close()


@bp.route("/purchase-orders", methods=["POST"])
@require_role("manager")
def create_purchase_order():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    supplier_id = data.get("supplier_id")
    items_data = data.get("items") or []

    if not supplier_id or not items_data:
        return jsonify({"status": "error", "message": "supplier_id and items are required"}), 400

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        sup_uuid = uuid.UUID(supplier_id)
        supplier = session.get(Supplier, sup_uuid)
        if not supplier or supplier.tenant_id != t_id:
            return jsonify({"status": "error", "message": "Supplier not found or cross-tenant"}), 404

        po_no = f"PO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        exp_date_raw = data.get("expected_delivery_date")
        exp_date = datetime.fromisoformat(exp_date_raw) if exp_date_raw else None

        po = PurchaseOrder(
            tenant_id=t_id,
            outlet_id=o_id,
            po_number=po_no,
            supplier_id=sup_uuid,
            status="DRAFT",
            expected_delivery_date=exp_date,
            total_estimated_amount=Decimal("0.00"),
            notes=data.get("notes"),
            created_by_id=actor_uuid,
        )
        session.add(po)
        session.flush()

        total_est = Decimal("0.00")
        for it in items_data:
            rm_id = uuid.UUID(str(it["raw_material_id"]))
            rm = session.get(RawMaterial, rm_id)
            if not rm or rm.tenant_id != t_id or rm.outlet_id != o_id:
                raise ValueError(f"Raw material {rm_id} not found or cross-tenant/outlet")

            qty = Decimal(str(it["ordered_quantity"])).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            price = Decimal(str(it["unit_price"])).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            tax_pct = Decimal(str(it.get("tax_pct", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            subtotal = (qty * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            tax_amt = (subtotal * (tax_pct / Decimal("100.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_total = subtotal + tax_amt
            total_est += line_total

            po_item = PurchaseOrderItem(
                purchase_order_id=po.id,
                raw_material_id=rm.id,
                ordered_quantity=qty,
                received_quantity=Decimal("0.000"),
                unit=it.get("unit") or rm.purchase_unit or rm.base_unit,
                unit_price=price,
                tax_pct=tax_pct,
                total_price=line_total,
            )
            session.add(po_item)

        po.total_estimated_amount = total_est.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="purchase_order_created",
            entity_name="purchase_orders",
            entity_id=str(po.id),
            details={"po_number": po.po_number, "total_estimated_amount": str(po.total_estimated_amount)},
        )
        session.commit()
        return jsonify({"status": "success", "data": po.to_dict()}), 201
    except ValueError as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to create purchase order")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/purchase-orders/<po_id>", methods=["GET"])
@require_role("staff")
def get_purchase_order(po_id: str):
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        po = session.get(PurchaseOrder, uuid.UUID(po_id))
        if not po or po.tenant_id != t_id or po.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Purchase order not found"}), 404
        return jsonify({"status": "success", "data": po.to_dict()}), 200
    finally:
        session.close()


@bp.route("/purchase-orders/<po_id>/status", methods=["POST"])
@require_role("manager")
def update_po_status(po_id: str):
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    target_status = (data.get("status") or "").upper()

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        po = session.get(PurchaseOrder, uuid.UUID(po_id))
        if not po or po.tenant_id != t_id or po.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Purchase order not found"}), 404

        old_status = po.status
        transition_po_status(po, target_status, actor_uuid)

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="purchase_order_status_updated",
            entity_name="purchase_orders",
            entity_id=str(po.id),
            details={"old_status": old_status, "new_status": po.status},
        )
        session.commit()
        return jsonify({"status": "success", "data": po.to_dict()}), 200
    except InvalidPOStateTransitionError as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to update PO status")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


# ==========================================
# 3. GOODS RECEIPTS (GRN)
# ==========================================

@bp.route("/goods-receipts", methods=["GET"])
@require_role("staff")
def list_goods_receipts():
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        grns = session.scalars(
            select(GoodsReceipt)
            .where(
                GoodsReceipt.tenant_id == t_id,
                GoodsReceipt.outlet_id == o_id,
            )
            .order_by(desc(GoodsReceipt.received_at))
        ).all()
        return jsonify({"status": "success", "data": [g_item.to_dict() for g_item in grns]}), 200
    finally:
        session.close()


@bp.route("/goods-receipts", methods=["POST"])
@require_role("manager")
def create_goods_receipt():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}

    supplier_id = data.get("supplier_id")
    items_data = data.get("items") or []
    grn_number = data.get("grn_number") or f"GRN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

    if not supplier_id or not items_data:
        return jsonify({"status": "error", "message": "supplier_id and items are required"}), 400

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    po_id_raw = data.get("purchase_order_id")
    po_uuid = uuid.UUID(str(po_id_raw)) if po_id_raw else None

    inv_date_raw = data.get("invoice_date")
    inv_date = datetime.fromisoformat(inv_date_raw) if inv_date_raw else None

    session = db.db_session()
    try:
        grn = process_goods_receipt(
            session=session,
            tenant_id=t_id,
            outlet_id=o_id,
            grn_number=grn_number,
            supplier_id=uuid.UUID(str(supplier_id)),
            received_items_data=items_data,
            purchase_order_id=po_uuid,
            invoice_number=data.get("invoice_number"),
            invoice_date=inv_date,
            received_by_id=actor_uuid,
        )
        session.commit()
        return jsonify({"status": "success", "data": grn.to_dict()}), 201
    except (GRNValidationError, InvalidPOStateTransitionError, ValueError) as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to process goods receipt")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/goods-receipts/<grn_id>", methods=["GET"])
@require_role("staff")
def get_goods_receipt(grn_id: str):
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        grn = session.get(GoodsReceipt, uuid.UUID(grn_id))
        if not grn or grn.tenant_id != t_id or grn.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Goods receipt not found"}), 404
        return jsonify({"status": "success", "data": grn.to_dict()}), 200
    finally:
        session.close()
