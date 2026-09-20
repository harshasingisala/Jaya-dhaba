"""
Inter-Outlet Transfer (IOT) Engine.
Manages stock transfers between Central Kitchen and satellite outlets with FEFO dispatch,
in-transit stock tracking, transit discrepancy reconciliation, and destination stock induction.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from isolation import OwnershipInvariantViolationError
from models import (
    InterOutletTransfer,
    InterOutletTransferItem,
    Outlet,
    RawMaterial,
    StockBatch,
    StockLedgerEntry,
)
from services.fifo_fefo_engine import deplete_raw_material_stock

logger = logging.getLogger(__name__)


class InterOutletTransferService:
    """Production service for multi-outlet inventory logistics and transfer orders."""

    @staticmethod
    def create_transfer_request(
        session: Session,
        tenant_id: uuid.UUID,
        source_outlet_id: uuid.UUID,
        destination_outlet_id: uuid.UUID,
        items_data: List[Dict[str, Any]],
        notes: str = "",
    ) -> InterOutletTransfer:
        """
        Creates a new stock transfer indent.
        Validates that both source and destination outlets belong to the same tenant.
        """
        if source_outlet_id == destination_outlet_id:
            raise ValueError("Source and destination outlet cannot be identical.")

        # Invariant: Both outlets must belong to the tenant
        source_outlet = session.execute(
            select(Outlet).where(and_(Outlet.id == source_outlet_id, Outlet.tenant_id == tenant_id))
        ).scalars().first()
        dest_outlet = session.execute(
            select(Outlet).where(and_(Outlet.id == destination_outlet_id, Outlet.tenant_id == tenant_id))
        ).scalars().first()

        if not source_outlet or not dest_outlet:
            raise OwnershipInvariantViolationError(
                "Cross-tenant transfer blocked: source or destination does not belong to tenant."
            )

        now = datetime.now(timezone.utc)
        transfer_number = f"IOT-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        transfer = InterOutletTransfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            transfer_number=transfer_number,
            source_outlet_id=source_outlet_id,
            destination_outlet_id=destination_outlet_id,
            status="requested",
            total_cost=Decimal("0.00"),
            notes=notes,
            requested_at=now,
        )
        session.add(transfer)

        total_cost = Decimal("0.00")
        for item in items_data:
            material_id = uuid.UUID(str(item["raw_material_id"]))
            req_qty = Decimal(str(item["requested_qty"]))
            unit = item.get("unit", "kg")
            unit_cost = Decimal(str(item.get("unit_cost", "0.00")))

            transfer_item = InterOutletTransferItem(
                id=uuid.uuid4(),
                transfer_id=transfer.id,
                raw_material_id=material_id,
                requested_qty=req_qty,
                dispatched_qty=Decimal("0.000"),
                received_qty=Decimal("0.000"),
                discrepancy_qty=Decimal("0.000"),
                unit=unit,
                unit_cost=unit_cost,
            )
            session.add(transfer_item)
            total_cost += (req_qty * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        transfer.total_cost = total_cost
        session.flush()
        return transfer

    @staticmethod
    def approve_transfer(session: Session, transfer_id: uuid.UUID) -> InterOutletTransfer:
        """Approves a transfer order for picking and dispatch."""
        transfer = session.execute(
            select(InterOutletTransfer).where(InterOutletTransfer.id == transfer_id)
        ).scalars().first()
        if not transfer:
            raise ValueError(f"Transfer {transfer_id} not found.")

        if transfer.status != "requested":
            raise ValueError(f"Cannot approve transfer with status '{transfer.status}'.")

        transfer.status = "approved"
        session.flush()
        return transfer

    @staticmethod
    def dispatch_transfer(
        session: Session,
        transfer_id: uuid.UUID,
        dispatched_items: List[Dict[str, Any]],
        dispatched_by_id: Optional[uuid.UUID] = None,
    ) -> InterOutletTransfer:
        """
        Dispatches transfer items, deducting physical stock batches from the source outlet.
        """
        transfer = session.execute(
            select(InterOutletTransfer).where(InterOutletTransfer.id == transfer_id)
        ).scalars().first()
        if not transfer:
            raise ValueError(f"Transfer {transfer_id} not found.")

        if transfer.status not in ["requested", "approved"]:
            raise ValueError(f"Cannot dispatch transfer with status '{transfer.status}'.")

        dispatch_map = {str(item["raw_material_id"]): Decimal(str(item["dispatched_qty"])) for item in dispatched_items}

        for item in transfer.items:
            mat_id_str = str(item.raw_material_id)
            if mat_id_str in dispatch_map:
                qty_to_dispatch = dispatch_map[mat_id_str]
                item.dispatched_qty = qty_to_dispatch

                # Deduct stock at source outlet via deplete_raw_material_stock
                deplete_raw_material_stock(
                    session=session,
                    tenant_id=transfer.tenant_id,
                    outlet_id=transfer.source_outlet_id,
                    raw_material_id=item.raw_material_id,
                    quantity_to_deplete=qty_to_dispatch,
                    unit=item.unit,
                    transaction_type="TRANSFER_OUT",
                    reference_type="INTER_OUTLET_TRANSFER",
                    reference_id=f"{transfer.transfer_number}:{item.id}",
                    actor_id=dispatched_by_id,
                    reason=f"INTER_OUTLET_DISPATCH: {transfer.transfer_number}",
                )

        transfer.status = "dispatched"
        transfer.dispatched_at = datetime.now(timezone.utc)
        transfer.dispatched_by_id = dispatched_by_id
        session.flush()
        return transfer

    @staticmethod
    def receive_transfer(
        session: Session,
        transfer_id: uuid.UUID,
        received_items: List[Dict[str, Any]],
        received_by_id: Optional[uuid.UUID] = None,
    ) -> InterOutletTransfer:
        """
        Receives goods at the destination outlet.
        Calculates transit variance/wastage and induces new StockBatches at destination.
        """
        transfer = session.execute(
            select(InterOutletTransfer).where(InterOutletTransfer.id == transfer_id)
        ).scalars().first()
        if not transfer:
            raise ValueError(f"Transfer {transfer_id} not found.")

        if transfer.status != "dispatched":
            raise ValueError(f"Cannot receive transfer with status '{transfer.status}'. Must be 'dispatched'.")

        receive_map = {str(item["raw_material_id"]): Decimal(str(item["received_qty"])) for item in received_items}
        now = datetime.now(timezone.utc)

        for item in transfer.items:
            mat_id_str = str(item.raw_material_id)
            rec_qty = receive_map.get(mat_id_str, item.dispatched_qty)
            item.received_qty = rec_qty
            item.discrepancy_qty = max(Decimal("0.000"), item.dispatched_qty - rec_qty)

            # Induce new StockBatch at destination outlet
            if rec_qty > Decimal("0.000"):
                source_mat = session.get(RawMaterial, item.raw_material_id)
                dest_mat = None
                if source_mat:
                    dest_mat = session.execute(
                        select(RawMaterial).where(
                            and_(
                                RawMaterial.tenant_id == transfer.tenant_id,
                                RawMaterial.outlet_id == transfer.destination_outlet_id,
                                RawMaterial.sku == source_mat.sku,
                            )
                        )
                    ).scalars().first()
                    if not dest_mat:
                        dest_mat = RawMaterial(
                            id=uuid.uuid4(),
                            tenant_id=transfer.tenant_id,
                            outlet_id=transfer.destination_outlet_id,
                            sku=source_mat.sku,
                            name=source_mat.name,
                            category=source_mat.category,
                            base_unit=source_mat.base_unit,
                            purchase_unit=source_mat.purchase_unit,
                            storage_unit=source_mat.storage_unit,
                            cost_per_unit=source_mat.cost_per_unit,
                            reorder_level=source_mat.reorder_level,
                            active=True,
                        )
                        session.add(dest_mat)
                        session.flush()

                dest_mat_id = dest_mat.id if dest_mat else item.raw_material_id

                new_batch = StockBatch(
                    id=uuid.uuid4(),
                    tenant_id=transfer.tenant_id,
                    outlet_id=transfer.destination_outlet_id,
                    raw_material_id=dest_mat_id,
                    batch_number=f"IOT-IN-{transfer.transfer_number[:12]}",
                    received_quantity=rec_qty,
                    remaining_quantity=rec_qty,
                    unit=item.unit or "kg",
                    unit_cost=item.unit_cost,
                    received_at=now,
                )
                session.add(new_batch)

                # Record stock ledger entry
                ledger = StockLedgerEntry(
                    id=uuid.uuid4(),
                    tenant_id=transfer.tenant_id,
                    outlet_id=transfer.destination_outlet_id,
                    raw_material_id=dest_mat_id,
                    batch_id=new_batch.id,
                    movement_type="TRANSFER_IN",
                    quantity=rec_qty,
                    unit=item.unit or "kg",
                    unit_cost=item.unit_cost,
                    total_cost=rec_qty * item.unit_cost,
                    reference_type="inter_outlet_transfer",
                    reference_id=str(transfer.id),
                    reason=f"INTER_OUTLET_RECEIPT: {transfer.transfer_number}",
                    created_at=now,
                )
                session.add(ledger)

        transfer.status = "received"
        transfer.received_at = now
        transfer.received_by_id = received_by_id
        session.flush()
        return transfer
