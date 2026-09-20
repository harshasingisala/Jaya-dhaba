"""
Central Kitchen (CK) Production Hub Service.
Manages bulk production batches, yield, shelf-life expiry, and quality control.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    CentralKitchenFacility,
    CentralKitchenBatch,
    Outlet,
)
from request_context import get_current_context

logger = logging.getLogger(__name__)


class CentralKitchenService:
    """Production service for Central Kitchen batching and facility management."""

    @staticmethod
    def register_facility(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        facility_name: str,
        capacity_kg_per_day: Decimal = Decimal("1000.00"),
    ) -> CentralKitchenFacility:
        """Designates an outlet as a Central Kitchen hub."""
        facility = session.execute(
            select(CentralKitchenFacility).where(
                and_(
                    CentralKitchenFacility.tenant_id == tenant_id,
                    CentralKitchenFacility.outlet_id == outlet_id,
                )
            )
        ).scalars().first()

        if not facility:
            facility = CentralKitchenFacility(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                facility_name=facility_name,
                capacity_kg_per_day=capacity_kg_per_day,
                is_active=True,
            )
            session.add(facility)
        else:
            facility.facility_name = facility_name
            facility.capacity_kg_per_day = capacity_kg_per_day
            facility.is_active = True

        session.flush()
        return facility

    @staticmethod
    def create_batch(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        product_name: str,
        produced_quantity: Decimal,
        unit: str = "kg",
        unit_cost: Decimal = Decimal("0.00"),
        shelf_life_days: int = 3,
        recipe_id: Optional[uuid.UUID] = None,
    ) -> CentralKitchenBatch:
        """Records a new prepared production batch (gravy base, marinade, etc.)."""
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=shelf_life_days)
        batch_code = f"CK-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        batch = CentralKitchenBatch(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            batch_code=batch_code,
            product_name=product_name,
            recipe_id=recipe_id,
            produced_quantity=produced_quantity,
            remaining_quantity=produced_quantity,
            unit=unit,
            unit_cost=unit_cost,
            prepared_at=now,
            expires_at=expires_at,
            status="quality_passed",
        )
        session.add(batch)
        session.flush()
        return batch

    @staticmethod
    def deplete_batch_stock(
        session: Session,
        batch_id: uuid.UUID,
        quantity: Decimal,
    ) -> CentralKitchenBatch:
        """Deducts stock from a Central Kitchen batch, marking depleted if 0."""
        batch = session.execute(
            select(CentralKitchenBatch).where(CentralKitchenBatch.id == batch_id)
        ).scalars().first()
        if not batch:
            raise ValueError(f"Batch {batch_id} not found.")

        if batch.remaining_quantity < quantity:
            raise ValueError(
                f"Insufficient batch stock: available {batch.remaining_quantity} {batch.unit}, requested {quantity}"
            )

        batch.remaining_quantity -= quantity
        if batch.remaining_quantity <= Decimal("0.000"):
            batch.status = "depleted"

        session.flush()
        return batch

    @staticmethod
    def get_active_batches(session: Session, outlet_id: uuid.UUID) -> List[CentralKitchenBatch]:
        """Returns non-expired, available batches for an outlet."""
        now = datetime.now(timezone.utc)
        return list(
            session.execute(
                select(CentralKitchenBatch)
                .where(
                    and_(
                        CentralKitchenBatch.outlet_id == outlet_id,
                        CentralKitchenBatch.status == "quality_passed",
                        CentralKitchenBatch.remaining_quantity > 0,
                        CentralKitchenBatch.expires_at > now,
                    )
                )
                .order_by(CentralKitchenBatch.expires_at.asc())  # FEFO
            ).scalars().all()
        )
