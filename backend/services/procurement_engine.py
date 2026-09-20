"""
Authoritative Procurement Engine for Phase 3B

Handles:
- Supplier management
- Purchase Order state machine (DRAFT -> SUBMITTED -> APPROVED -> PARTIALLY_RECEIVED -> RECEIVED / CANCELLED)
- Goods Receipt Note (GRN) creation with actual quantities, actual costs, and batch generation
- Append-only stock ledger recording upon receipt (never on PO creation)
- Discrepancy tracking between PO and GRN
- Pure Decimal arithmetic for all quantities and costs
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional, List, Dict, Any
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    Supplier,
    RawMaterial,
    PurchaseOrder,
    PurchaseOrderItem,
    GoodsReceipt,
    GoodsReceiptItem,
    StockBatch,
    StockLedgerEntry,
    OutboxEvent,
    AuditLog,
)
from services.unit_converter import convert_quantity

logger = logging.getLogger(__name__)


class InvalidPOStateTransitionError(ValueError):
    """Raised when an illegal transition on a Purchase Order is requested."""
    pass


class GRNValidationError(ValueError):
    """Raised when Goods Receipt parameters violate business validation."""
    pass


VALID_PO_TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"SUBMITTED", "CANCELLED"},
    "SUBMITTED": {"APPROVED", "DRAFT", "CANCELLED"},
    "APPROVED": {"PARTIALLY_RECEIVED", "RECEIVED", "CANCELLED"},
    "PARTIALLY_RECEIVED": {"RECEIVED", "CANCELLED"},
    "RECEIVED": set(),
    "CANCELLED": set(),
}


def transition_po_status(po: PurchaseOrder, target_status: str, actor_id: Optional[uuid.UUID] = None) -> None:
    current = po.status
    if target_status not in VALID_PO_TRANSITIONS.get(current, set()):
        raise InvalidPOStateTransitionError(
            f"Cannot transition Purchase Order {po.po_number} from '{current}' to '{target_status}'"
        )
    po.status = target_status
    if target_status == "APPROVED":
        po.approved_by_id = actor_id


def process_goods_receipt(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    grn_number: str,
    supplier_id: uuid.UUID,
    received_items_data: List[Dict[str, Any]],
    purchase_order_id: Optional[uuid.UUID] = None,
    invoice_number: Optional[str] = None,
    invoice_date: Optional[datetime] = None,
    received_by_id: Optional[uuid.UUID] = None,
) -> GoodsReceipt:
    """
    Authoritatively posts a Goods Receipt:
    1. Validates uniqueness of grn_number (Idempotency)
    2. Records GoodsReceipt & GoodsReceiptItem with actual receipt quantities and costs
    3. Creates new StockBatch layers with explicit unit costs and expiry dates
    4. Records append-only StockLedgerEntry for every received item
    5. Updates RawMaterial.current_stock in its base_unit
    6. Updates linked PurchaseOrder received quantities and state machine if applicable
    7. Emits OutboxEvent and AuditLog
    """
    # 1. Uniqueness / Idempotency Check
    existing_grn = session.scalars(
        select(GoodsReceipt).where(GoodsReceipt.grn_number == grn_number)
    ).first()
    if existing_grn:
        raise GRNValidationError(f"Goods Receipt '{grn_number}' already exists")

    supplier = session.get(Supplier, supplier_id)
    if not supplier or supplier.tenant_id != tenant_id:
        raise GRNValidationError(f"Supplier {supplier_id} not found or cross-tenant")

    po = None
    if purchase_order_id:
        po = session.get(PurchaseOrder, purchase_order_id)
        if not po or po.tenant_id != tenant_id or po.outlet_id != outlet_id:
            raise GRNValidationError("Purchase Order not found or cross-tenant/outlet")
        if po.status not in ("APPROVED", "PARTIALLY_RECEIVED"):
            raise InvalidPOStateTransitionError(
                f"Cannot receive goods against PO in '{po.status}' state; must be APPROVED or PARTIALLY_RECEIVED"
            )

    now = datetime.now(timezone.utc)
    total_received_amount = Decimal("0.00")

    grn = GoodsReceipt(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        grn_number=grn_number,
        purchase_order_id=purchase_order_id,
        supplier_id=supplier_id,
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        total_received_amount=Decimal("0.00"),
        received_by_id=received_by_id,
        received_at=now,
        created_at=now,
    )
    session.add(grn)
    session.flush()

    for it_data in received_items_data:
        rm_id = uuid.UUID(str(it_data["raw_material_id"]))
        rm = session.get(RawMaterial, rm_id)
        if not rm or rm.tenant_id != tenant_id or rm.outlet_id != outlet_id:
            raise GRNValidationError(f"Raw material {rm_id} not found or cross-tenant/outlet")

        received_qty = Decimal(str(it_data["received_quantity"])).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if received_qty <= Decimal("0.000"):
            raise GRNValidationError("Received quantity must be strictly positive")

        actual_cost = Decimal(str(it_data["actual_unit_cost"])).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        if actual_cost < Decimal("0.0000"):
            raise GRNValidationError("Actual unit cost cannot be negative")

        unit = it_data.get("unit") or rm.purchase_unit or rm.base_unit
        line_total = (received_qty * actual_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_received_amount += line_total

        batch_no = it_data.get("batch_number") or f"BATCH-{grn_number}-{uuid.uuid4().hex[:6].upper()}"
        exp_date = it_data.get("expiry_date")
        if isinstance(exp_date, str) and exp_date:
            exp_date = datetime.fromisoformat(exp_date)

        # Convert received quantity to material base_unit for the stock batch and current_stock
        base_qty = convert_quantity(
            session=session,
            tenant_id=tenant_id,
            quantity=received_qty,
            from_unit=unit,
            to_unit=rm.base_unit,
        )

        # Base unit cost = total_cost / base_qty
        base_unit_cost = (line_total / base_qty).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

        # Create new StockBatch layer
        new_batch = StockBatch(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            raw_material_id=rm.id,
            batch_number=batch_no,
            received_quantity=base_qty,
            remaining_quantity=base_qty,
            unit=rm.base_unit,
            unit_cost=base_unit_cost,
            supplier_id=supplier_id,
            purchase_date=now.date() if hasattr(now, "date") else now,
            received_at=now,
            expiry_date=exp_date,
            status="ACTIVE",
        )
        session.add(new_batch)
        session.flush()

        # Create GoodsReceiptItem
        grn_item = GoodsReceiptItem(
            goods_receipt_id=grn.id,
            raw_material_id=rm.id,
            received_quantity=received_qty,
            unit=unit,
            actual_unit_cost=actual_cost,
            total_cost=line_total,
            batch_number=batch_no,
            expiry_date=exp_date,
            batch_id=new_batch.id,
            notes=it_data.get("notes"),
        )
        session.add(grn_item)

        # Append-only StockLedgerEntry
        ledger_entry = StockLedgerEntry(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            raw_material_id=rm.id,
            batch_id=new_batch.id,
            transaction_type="RECEIPT",
            quantity=base_qty,
            unit=rm.base_unit,
            unit_cost=base_unit_cost,
            total_cost=line_total,
            reference_type="grn",
            reference_id=str(grn.id),
            actor_id=received_by_id,
            reason=f"GRN receipt {grn.grn_number}",
        )
        session.add(ledger_entry)

        # Update RawMaterial current_stock and preferred supplier/cost
        rm.current_stock = (rm.current_stock + base_qty).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        rm.cost_per_unit = base_unit_cost
        rm.preferred_supplier_id = supplier_id

        # Update PO item if linked
        if po:
            po_item = session.scalars(
                select(PurchaseOrderItem).where(
                    PurchaseOrderItem.purchase_order_id == po.id,
                    PurchaseOrderItem.raw_material_id == rm.id,
                )
            ).first()
            if po_item:
                new_received_qty = (po_item.received_quantity + received_qty).quantize(
                    Decimal("0.001"), rounding=ROUND_HALF_UP
                )
                if new_received_qty > po_item.ordered_quantity:
                    raise GRNValidationError(
                        f"Cannot receive {new_received_qty} units; exceeds ordered quantity {po_item.ordered_quantity} for material {rm.id}"
                    )
                po_item.received_quantity = new_received_qty

    grn.total_received_amount = total_received_amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # If linked to PO, determine whether PO is fully or partially received
    if po:
        all_fully_received = True
        for p_item in po.items:
            if p_item.received_quantity < p_item.ordered_quantity:
                all_fully_received = False
                break
        target_state = "RECEIVED" if all_fully_received else "PARTIALLY_RECEIVED"
        transition_po_status(po, target_state, received_by_id)

    # Durable Outbox Event
    session.add(OutboxEvent(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        event_type="inventory.grn_posted",
        payload={
            "aggregate_type": "goods_receipt",
            "aggregate_id": str(grn.id),
            "grn_id": str(grn.id),
            "grn_number": grn.grn_number,
            "total_amount": float(grn.total_received_amount),
            "supplier_id": str(supplier_id),
            "received_at": now.isoformat(),
        },
    ))

    # Audit Log
    session.add(AuditLog(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        user_id=received_by_id,
        action="grn_posted",
        entity_type="goods_receipts",
        entity_id=str(grn.id),
        payload={
            "grn_number": grn.grn_number,
            "total_amount": str(grn.total_received_amount),
            "purchase_order_id": str(purchase_order_id) if purchase_order_id else None,
        },
    ))

    session.flush()
    return grn
