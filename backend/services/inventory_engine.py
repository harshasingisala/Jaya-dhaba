from __future__ import annotations

import uuid
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from events import DomainEvent, broker
from isolation import OwnershipInvariantViolationError
from models import InventoryItem, Order, OrderItem, StockTransaction
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID, get_current_context


class InventoryEngine:
    """
    Authoritative Inventory Engine adhering to Phase 3A.0 specification.
    Preserves strict transaction boundaries — caller controls commit / rollback.
    Enforces tenant and outlet isolation on all stock movements.
    """

    @staticmethod
    def deduct_order_stock(
        session: Session,
        order: Order,
        actor_id: Optional[uuid.UUID] = None,
    ) -> bool:
        """
        Idempotent stock deduction for an order.
        Validates cross-tenant boundaries before any inventory modification.
        Flushes to session without committing.
        """
        ctx = get_current_context()
        tenant_id = order.tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
        outlet_id = order.outlet_id or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)

        # Cross-tenant integrity check
        if ctx and not ctx.is_system and str(tenant_id) != str(ctx.tenant_id):
            raise OwnershipInvariantViolationError(
                f"Cannot deduct inventory for tenant '{tenant_id}' under caller tenant '{ctx.tenant_id}'"
            )

        if getattr(order, "inventory_deducted", False):
            return False

        order_items = session.execute(
            select(OrderItem).filter_by(order_id=order.id)
        ).scalars().all()

        deducted_count = 0
        for item in order_items:
            inventory = session.execute(
                select(InventoryItem).filter_by(menu_item_id=item.menu_item_id)
            ).scalar_one_or_none()

            if not inventory:
                continue

            # Invariant: Item and inventory must share the same tenant
            if inventory.tenant_id and str(inventory.tenant_id) != str(tenant_id):
                raise OwnershipInvariantViolationError(
                    f"InventoryItem tenant_id ({inventory.tenant_id}) does not match Order tenant_id ({tenant_id})"
                )

            ref_key = f"order:{order.id}:item:{item.id}"
            existing_tx = session.execute(
                select(StockTransaction).filter_by(reference_key=ref_key)
            ).scalar_one_or_none()

            if existing_tx:
                continue

            delta = -float(item.qty)
            inventory.quantity += delta

            tx = StockTransaction(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                inventory_item_id=inventory.id,
                order_id=order.id,
                reference_key=ref_key,
                delta=delta,
                type="deduction",
                reason=f"Order #{order.order_number}",
                created_by=actor_id,
            )
            session.add(tx)
            deducted_count += 1

        order.inventory_deducted = True
        session.flush()

        if deducted_count > 0:
            event = DomainEvent(
                event_type="inventory.deducted",
                aggregate_type="Inventory",
                aggregate_id=str(order.id),
                tenant_id=str(tenant_id),
                outlet_id=str(outlet_id) if outlet_id else None,
                actor_id=str(actor_id) if actor_id else None,
                payload={
                    "order_id": str(order.id),
                    "order_number": order.order_number,
                    "items_deducted": deducted_count,
                },
            )
            broker.publish_domain_event(event)

        return deducted_count > 0

    @staticmethod
    def adjust_stock(
        session: Session,
        inventory_item: InventoryItem,
        delta: float,
        reason: str,
        reference_key: Optional[str] = None,
        actor_id: Optional[uuid.UUID] = None,
    ) -> StockTransaction:
        """
        Adjusts inventory quantity and logs an auditable stock movement.
        Flushes to session without committing.
        """
        ctx = get_current_context()
        tenant_id = inventory_item.tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
        outlet_id = inventory_item.outlet_id or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)

        if ctx and not ctx.is_system and str(tenant_id) != str(ctx.tenant_id):
            raise OwnershipInvariantViolationError(
                f"Cannot adjust inventory for tenant '{tenant_id}' under caller tenant '{ctx.tenant_id}'"
            )

        inventory_item.quantity += delta
        tx_type = "waste" if "waste" in reason.lower() else ("reconciliation" if delta != 0 else "check")

        tx = StockTransaction(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            inventory_item_id=inventory_item.id,
            reference_key=reference_key,
            delta=delta,
            type=tx_type,
            reason=reason,
            created_by=actor_id,
        )
        session.add(tx)
        session.flush()

        event = DomainEvent(
            event_type="inventory.adjusted",
            aggregate_type="Inventory",
            aggregate_id=str(inventory_item.id),
            tenant_id=str(tenant_id),
            outlet_id=str(outlet_id) if outlet_id else None,
            actor_id=str(actor_id) if actor_id else None,
            payload={
                "inventory_item_id": str(inventory_item.id),
                "delta": delta,
                "new_quantity": inventory_item.quantity,
                "reason": reason,
            },
        )
        broker.publish_domain_event(event)

        return tx
