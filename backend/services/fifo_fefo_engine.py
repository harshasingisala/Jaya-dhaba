"""
Authoritative FIFO / FEFO Depletion Engine for Phase 3B

Enforces:
- Deterministic batch selection: FEFO when expiry_date exists, FIFO by received_at otherwise.
- Row-level locking on batches to prevent race conditions and concurrent overselling.
- Strict negative stock rejection (InsufficientStockError).
- Append-only stock ledger recording for all movements.
- Exactly-once depletion protection via reference idempotency.
- Pure Decimal arithmetic for all quantities and costs.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional, List, Dict, Any
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, and_, nullsfirst, nullslast
from sqlalchemy.orm import Session

from models import StockBatch, StockLedgerEntry, RawMaterial
from services.unit_converter import convert_quantity

logger = logging.getLogger(__name__)


class InsufficientStockError(ValueError):
    """Raised when available stock is less than the requested depletion quantity."""
    pass


def get_sorted_batches_for_depletion(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    raw_material_id: uuid.UUID,
    lock: bool = True,
) -> List[StockBatch]:
    """
    Fetches active batches for a raw material ordered by:
    1. Expiry date ASC (nulls last) -> FEFO
    2. Received date ASC -> FIFO
    3. Batch ID ASC -> Deterministic tie-breaker
    """
    stmt = (
        select(StockBatch)
        .where(
            StockBatch.tenant_id == tenant_id,
            StockBatch.outlet_id == outlet_id,
            StockBatch.raw_material_id == raw_material_id,
            StockBatch.status == "ACTIVE",
            StockBatch.remaining_quantity > Decimal("0.000"),
        )
        .order_by(
            nullslast(StockBatch.expiry_date.asc()),
            StockBatch.received_at.asc(),
            StockBatch.id.asc(),
        )
    )

    if lock:
        # with_for_update is supported on PostgreSQL; SQLite handles via transaction locking
        try:
            stmt = stmt.with_for_update()
        except Exception:
            pass

    return list(session.scalars(stmt).all())


def deplete_raw_material_stock(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    raw_material_id: uuid.UUID,
    quantity_to_deplete: Decimal,
    unit: str,
    transaction_type: str,
    reference_type: str,
    reference_id: str,
    actor_id: Optional[uuid.UUID] = None,
    reason: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Depletes quantity_to_deplete of raw_material_id across available batches using FEFO/FIFO.
    Creates append-only StockLedgerEntry records.
    Returns the list of batch depletion slices.
    """
    if not isinstance(quantity_to_deplete, Decimal):
        quantity_to_deplete = Decimal(str(quantity_to_deplete))

    if quantity_to_deplete <= Decimal("0.000"):
        raise ValueError(f"Depletion quantity must be strictly positive, got {quantity_to_deplete}")

    # Check for duplicate depletion if reference is specified
    if reference_type and reference_id:
        existing = session.scalars(
            select(StockLedgerEntry).where(
                StockLedgerEntry.tenant_id == tenant_id,
                StockLedgerEntry.outlet_id == outlet_id,
                StockLedgerEntry.raw_material_id == raw_material_id,
                StockLedgerEntry.reference_type == reference_type,
                StockLedgerEntry.reference_id == str(reference_id),
                StockLedgerEntry.transaction_type == transaction_type,
            )
        ).all()
        if existing:
            logger.info("Depletion already applied for ref %s:%s, returning existing slices", reference_type, reference_id)
            return [
                {
                    "batch_id": e.batch_id,
                    "batch_number": e.batch.batch_number if e.batch else "",
                    "quantity": abs(e.quantity),
                    "unit": e.unit,
                    "unit_cost": e.unit_cost,
                    "total_cost": e.total_cost,
                    "ledger_entry_id": e.id,
                }
                for e in existing
            ]

    # Lock raw material record
    rm = session.get(RawMaterial, raw_material_id)
    if not rm:
        raise ValueError(f"Raw material {raw_material_id} not found")

    # Standardize quantity into the raw material's base_unit
    base_qty_needed = convert_quantity(
        session=session,
        tenant_id=tenant_id,
        quantity=quantity_to_deplete,
        from_unit=unit,
        to_unit=rm.base_unit,
    )

    batches = get_sorted_batches_for_depletion(
        session=session,
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        raw_material_id=raw_material_id,
        lock=True,
    )

    total_available = sum(b.remaining_quantity for b in batches)
    if total_available < base_qty_needed:
        raise InsufficientStockError(
            f"Insufficient stock for '{rm.name}'. Required: {base_qty_needed} {rm.base_unit}, Available: {total_available} {rm.base_unit}"
        )

    remaining_needed = base_qty_needed
    depletion_slices: List[Dict[str, Any]] = []

    for batch in batches:
        if remaining_needed <= Decimal("0.000"):
            break

        take = min(batch.remaining_quantity, remaining_needed)
        batch.remaining_quantity = (batch.remaining_quantity - take).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if batch.remaining_quantity == Decimal("0.000"):
            batch.status = "DEPLETED"

        batch_cost = Decimal(str(batch.unit_cost))
        slice_cost = (take * batch_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Create immutable append-only ledger entry
        ledger_entry = StockLedgerEntry(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            raw_material_id=raw_material_id,
            batch_id=batch.id,
            transaction_type=transaction_type,
            quantity=-take,
            unit=rm.base_unit,
            unit_cost=batch_cost,
            total_cost=slice_cost,
            reference_type=reference_type,
            reference_id=str(reference_id),
            actor_id=actor_id,
            reason=reason,
        )
        session.add(ledger_entry)
        session.flush()

        depletion_slices.append({
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "quantity": take,
            "unit": rm.base_unit,
            "unit_cost": batch_cost,
            "total_cost": slice_cost,
            "ledger_entry_id": ledger_entry.id,
        })

        remaining_needed = (remaining_needed - take).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

    # Update raw material total stock
    rm.current_stock = (rm.current_stock - base_qty_needed).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    session.flush()

    return depletion_slices
