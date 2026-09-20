from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from events import DomainEvent, broker
from isolation import OwnershipInvariantViolationError
from models import Order, OrderItem, OrderPayment, MenuCategory, MenuItem
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID, get_current_context
from services.billing import calculate_order_totals


class BillingService:
    """
    Authoritative Billing Service adhering to Phase 3A.0 specification.
    Preserves strict transaction boundaries — caller controls commit / rollback.
    """

    @staticmethod
    def calculate_bill(session: Session, order: Order) -> dict[str, Any]:
        """
        Calculates subtotal, taxes, discount ceilings, and net total for an order.
        Never modifies financial history of closed orders.
        """
        if not order.items:
            return {"subtotal": 0, "tax": 0, "discount": 0, "total": 0}

        order_items_data = [
            {
                "menu_item_id": item.menu_item_id,
                "qty": item.qty,
                "special_note": item.special_note or "",
            }
            for item in order.items
        ]

        totals = calculate_order_totals(session, order_items_data)
        subtotal = totals["subtotal"]
        tax = totals["tax"]

        # Validate discount ceiling
        discount = int(getattr(order, "discount_amount", 0) or 0)
        if discount > subtotal:
            discount = subtotal  # Discount cannot exceed subtotal

        net_total = max(0, subtotal + tax - discount)

        return {
            "subtotal": subtotal,
            "tax": tax,
            "discount": discount,
            "total": net_total,
        }

    @staticmethod
    def record_payment(
        session: Session,
        order: Order,
        amount: int,
        payment_method: str = "cash",
        reference_id: Optional[str] = None,
        actor_id: Optional[uuid.UUID] = None,
    ) -> OrderPayment:
        """
        Records an atomic payment against an order.
        Validates tenant and outlet ownership invariants.
        Flushes to session without committing.
        """
        ctx = get_current_context()
        tenant_id = order.tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
        outlet_id = order.outlet_id or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)

        # Cross-tenant integrity check
        if ctx and not ctx.is_system and str(tenant_id) != str(ctx.tenant_id):
            raise OwnershipInvariantViolationError(
                f"Cannot record payment for tenant '{tenant_id}' under caller tenant '{ctx.tenant_id}'"
            )

        now = datetime.now(timezone.utc)
        payment = OrderPayment(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            order_id=order.id,
            amount=amount,
            method=payment_method,
            status="completed",
            transaction_ref=reference_id or f"PAY-{uuid.uuid4().hex[:10].upper()}",
            created_at=now,
        )
        session.add(payment)
        session.flush()

        # Update order payment state if cumulative payments satisfy total
        payments = session.execute(
            select(OrderPayment).filter_by(order_id=order.id, status="completed")
        ).scalars().all()
        total_paid = sum(p.amount for p in payments)

        if total_paid >= (order.total_price or 0):
            order.payment_status = "paid"
            order.paid_at = now
            if order.status in ("pending", "confirmed", "preparing", "ready"):
                order.status = "completed"

        # Publish tenant-scoped DomainEvent
        event = DomainEvent(
            event_type="payment.completed",
            aggregate_type="Payment",
            aggregate_id=str(payment.id),
            tenant_id=str(tenant_id),
            outlet_id=str(outlet_id) if outlet_id else None,
            actor_id=str(actor_id) if actor_id else None,
            payload={
                "order_id": str(order.id),
                "order_number": order.order_number,
                "amount": amount,
                "method": payment_method,
                "status": "completed",
            },
        )
        broker.publish_domain_event(event)

        return payment

    @staticmethod
    def validate_split_payment(order: Order, split_charges: List[dict[str, Any]]) -> bool:
        """
        Validates that split charges accurately sum up to order total.
        """
        if not split_charges:
            return False
        total_split = sum(int(sc.get("amount", 0)) for sc in split_charges)
        return total_split == (order.total_price or 0)
