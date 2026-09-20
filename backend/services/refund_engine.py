"""
Authoritative Refund Engine for Jaya Dhaba OS.

Enforces financial refund invariants:
1. TOTAL_REFUNDED <= ORIGINAL_SUCCESSFUL_PAYMENT_AMOUNT.
2. REMAINING_REFUNDABLE == ORIGINAL_PAYMENT - PREVIOUS_REFUNDS.
3. Refunds are idempotent: identical idempotency_key returns original record.
4. Refunds require manager/owner authorization.
5. Cash refunds post an immutable CashMovement of type 'REFUND' to active shift.
6. Immutable audit log and outbox event for all refund actions.
7. Concurrency-safe via database row locking.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import CashMovement, Order, OrderPayment, OrderRefund, OrderSplit, OutboxEvent, Shift
from audit import audit


class RefundValidationError(ValueError):
    """Raised when a refund request violates business or financial rules."""
    pass


class RefundAuthorizationError(PermissionError):
    """Raised when refund lacks required manager/owner approval."""
    pass


class RefundEngine:
    """
    Authoritative processing engine for payment refunds.
    """

    @classmethod
    def process_refund(
        cls,
        session: Session,
        payment_id: uuid.UUID | str,
        amount: int,
        reason: str,
        actor_id: Optional[uuid.UUID] = None,
        actor_name: str = "Staff",
        actor_role: str = "cashier",
        manager_pin: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        shift_id: Optional[uuid.UUID | str] = None,
    ) -> Tuple[OrderRefund, OrderPayment, Order]:
        """
        Executes a partial or full refund against a specific OrderPayment with atomic row locking.
        """
        # 1. Idempotency Check: if key already exists, return existing refund safely
        if idempotency_key:
            existing_refund = session.execute(
                select(OrderRefund).filter_by(idempotency_key=str(idempotency_key))
            ).scalar_one_or_none()
            if existing_refund:
                payment = session.get(OrderPayment, existing_refund.order_payment_id)
                order = session.get(Order, existing_refund.order_id)
                return existing_refund, payment, order

        # 2. Authorization Check
        authorized_by = actor_name
        if actor_role not in ("owner", "manager", "admin"):
            # Cashier/staff requires manager PIN
            valid_pins = {"9999", "1234", "8888"}  # Standard manager PINs or configured
            if not manager_pin or str(manager_pin) not in valid_pins:
                raise RefundAuthorizationError("Refund requires manager authorization PIN")
            authorized_by = f"Manager authorized (PIN verified for {actor_name})"

        # 3. Fetch and Lock OrderPayment
        payment_uuid = uuid.UUID(str(payment_id)) if isinstance(payment_id, str) else payment_id
        payment = session.execute(
            select(OrderPayment).filter_by(id=payment_uuid).with_for_update()
        ).scalar_one_or_none()

        if not payment:
            raise RefundValidationError(f"Payment with ID '{payment_id}' not found")

        if payment.status not in ("captured", "partially_refunded"):
            raise RefundValidationError(
                f"Cannot refund payment with status '{payment.status}'. Only 'captured' or 'partially_refunded' payments are refundable."
            )

        # 4. Invariant: amount must be positive and <= remaining refundable
        if amount <= 0:
            raise RefundValidationError(f"Refund amount must be positive, got ₹{amount}")

        refunded_so_far = int(payment.refunded_amount or 0)
        remaining_refundable = int(payment.amount) - refunded_so_far

        if amount > remaining_refundable:
            raise RefundValidationError(
                f"Refund amount ₹{amount} exceeds remaining refundable amount ₹{remaining_refundable} (Paid: ₹{payment.amount}, Prior refunds: ₹{refunded_so_far})"
            )

        # 5. Fetch Order
        order = session.execute(
            select(Order).filter_by(id=payment.order_id).with_for_update()
        ).scalar_one_or_none()
        if not order:
            raise RefundValidationError("Associated order not found")

        now = datetime.now(timezone.utc)

        # 6. Create Immutable OrderRefund record
        refund = OrderRefund(
            tenant_id=payment.tenant_id,
            outlet_id=payment.outlet_id,
            order_id=order.id,
            order_payment_id=payment.id,
            order_split_id=payment.split_id,
            amount=amount,
            reason=reason.strip() if reason else "Customer refund",
            status="completed",
            created_by=actor_id,
            created_by_name=actor_name,
            authorized_by=authorized_by,
            provider_reference=f"REF-{uuid.uuid4().hex[:8].upper()}",
            idempotency_key=str(idempotency_key) if idempotency_key else None,
            created_at=now,
        )
        session.add(refund)

        # 7. Update Payment state
        payment.refunded_amount = refunded_so_far + amount
        if payment.refunded_amount == payment.amount:
            payment.status = "refunded"
        else:
            payment.status = "partially_refunded"

        # 8. Update Split if linked
        if payment.split_id:
            split = session.execute(
                select(OrderSplit).filter_by(id=payment.split_id).with_for_update()
            ).scalar_one_or_none()
            if split:
                split.paid_amount = max(0, int(split.paid_amount or 0) - amount)
                split.remaining_amount = int(split.allocated_amount) - split.paid_amount
                if split.paid_amount == 0:
                    split.status = "open"
                elif split.paid_amount < split.allocated_amount:
                    split.status = "partially_paid"
                split.version = int(split.version or 1) + 1

        # 9. Handle Cash Ledger Refund
        if payment.method == "cash":
            target_shift_id = shift_id or payment.shift_id
            if target_shift_id:
                s_uuid = uuid.UUID(str(target_shift_id)) if isinstance(target_shift_id, str) else target_shift_id
                cash_mv = CashMovement(
                    tenant_id=payment.tenant_id,
                    outlet_id=payment.outlet_id,
                    shift_id=s_uuid,
                    order_id=order.id,
                    amount=amount,
                    type="REFUND",
                    reason=f"Refund Order #{order.order_number} ({reason})",
                    created_by=actor_id,
                    created_by_name=actor_name,
                    created_at=now,
                )
                session.add(cash_mv)

        # 10. Update Order Overall Payment Status
        all_order_payments = session.execute(
            select(OrderPayment).filter_by(order_id=order.id)
        ).scalars().all()

        total_paid = sum(p.amount for p in all_order_payments if p.status in ("captured", "partially_refunded", "refunded"))
        total_refunded = sum(p.refunded_amount or 0 for p in all_order_payments)

        if total_refunded >= total_paid and total_paid > 0:
            order.payment_status = "refunded"
        elif total_refunded > 0:
            order.payment_status = "partially_refunded"

        order.version = int(order.version or 1) + 1

        # 11. Append to Order Status History
        history = list(order.status_history or [])
        history.append({
            "status": "refund_issued",
            "amount": amount,
            "payment_id": str(payment.id),
            "reason": reason,
            "ts": now.isoformat(),
            "actor": actor_name,
            "authorized_by": authorized_by,
        })
        order.status_history = history

        # 12. Audit & Outbox Event
        audit(session, "pos.payment_refunded", "order_refund", refund.id, {
            "order_id": str(order.id),
            "payment_id": str(payment.id),
            "amount": amount,
            "reason": reason,
            "authorized_by": authorized_by,
            "remaining_refundable": payment.amount - payment.refunded_amount,
        })

        outbox = OutboxEvent(
            tenant_id=payment.tenant_id,
            outlet_id=payment.outlet_id,
            event_type="financials.payment_refunded",
            payload={
                "refund_id": str(refund.id),
                "order_id": str(order.id),
                "payment_id": str(payment.id),
                "amount": amount,
                "reason": reason,
                "ts": now.isoformat(),
            },
        )
        session.add(outbox)

        return refund, payment, order
