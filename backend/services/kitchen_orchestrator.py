from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session

from events import DomainEvent, broker
from isolation import OwnershipInvariantViolationError
from models import KOT, Order, OrderItem
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID, get_current_context
from services.kot_generator import generate_kots_for_order


class KitchenOrchestrator:
    """
    Authoritative Kitchen Orchestrator adhering to Phase 3A.0 specification.
    Manages KOT ticket creation, station sequencing, and status transitions.
    Preserves transaction boundaries (no hidden commits).
    """

    @staticmethod
    def generate_kots(
        session: Session,
        order: Order,
        order_items: Optional[List[OrderItem]] = None,
        kot_type: str = "REGULAR",
        priority: str = "NORMAL",
        waiter_id: Optional[uuid.UUID] = None,
        waiter_name: str = "",
    ) -> List[KOT]:
        """
        Generates station-specific KOTs and attaches tenant_id and outlet_id.
        Dispatches tenant-isolated DomainEvents for real-time KDS screens.
        """
        ctx = get_current_context()
        tenant_id = order.tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
        outlet_id = order.outlet_id or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)

        # Cross-tenant check
        if ctx and not ctx.is_system and str(tenant_id) != str(ctx.tenant_id):
            raise OwnershipInvariantViolationError(
                f"Cannot generate KOT for tenant '{tenant_id}' under caller tenant '{ctx.tenant_id}'"
            )

        kots = generate_kots_for_order(
            session=session,
            order=order,
            order_items=order_items,
            kot_type=kot_type,
            priority=priority,
            waiter_id=waiter_id,
            waiter_name=waiter_name,
        )

        for kot in kots:
            kot.tenant_id = tenant_id
            kot.outlet_id = outlet_id
            for item in kot.items:
                item.tenant_id = tenant_id
                item.outlet_id = outlet_id

            session.flush()

            # Publish tenant-scoped DomainEvent
            event = DomainEvent(
                event_type="kot.created",
                aggregate_type="KOT",
                aggregate_id=str(kot.id),
                tenant_id=str(tenant_id),
                outlet_id=str(outlet_id) if outlet_id else None,
                actor_id=str(waiter_id) if waiter_id else None,
                payload={
                    "kot_number": kot.kot_number,
                    "order_id": str(order.id),
                    "order_number": order.order_number,
                    "table_id": str(order.table_id) if order.table_id else None,
                    "station_id": str(kot.station_id) if kot.station_id else None,
                    "kot_type": kot.kot_type,
                    "status": kot.status,
                    "item_count": len(kot.items),
                },
            )
            broker.publish_domain_event(event)

        return kots

    @staticmethod
    def update_kot_status(
        session: Session,
        kot: KOT,
        new_status: str,
        actor_id: Optional[uuid.UUID] = None,
    ) -> KOT:
        """
        Updates KOT status (e.g. PENDING -> PREPARING -> READY -> SERVED).
        Emits domain event and flushes without committing.
        """
        ctx = get_current_context()
        tenant_id = kot.tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)

        if ctx and not ctx.is_system and str(tenant_id) != str(ctx.tenant_id):
            raise OwnershipInvariantViolationError(
                f"Cannot update KOT belonging to tenant '{tenant_id}' from tenant '{ctx.tenant_id}'"
            )

        valid_statuses = {"PENDING", "PREPARING", "READY", "SERVED", "CANCELLED"}
        norm_status = new_status.upper().strip()
        if norm_status not in valid_statuses:
            raise ValueError(f"Invalid KOT status: {new_status}")

        kot.status = norm_status
        now = datetime.now(timezone.utc)
        if norm_status == "PREPARING" and not kot.prepared_at:
            kot.prepared_at = now
        elif norm_status == "READY" and not kot.ready_at:
            kot.ready_at = now

        session.flush()

        # Publish tenant-isolated event
        event = DomainEvent(
            event_type="kot.status_changed",
            aggregate_type="KOT",
            aggregate_id=str(kot.id),
            tenant_id=str(tenant_id),
            outlet_id=str(kot.outlet_id) if kot.outlet_id else None,
            actor_id=str(actor_id) if actor_id else None,
            payload={
                "kot_number": kot.kot_number,
                "order_id": str(kot.order_id),
                "status": kot.status,
                "updated_at": now.isoformat(),
            },
        )
        broker.publish_domain_event(event)

        return kot
