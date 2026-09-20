from __future__ import annotations

import uuid
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from events import DomainEvent, broker
from isolation import OwnershipInvariantViolationError
from models import LoyaltyLedger, User
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID, get_current_context


class CRMService:
    """
    Authoritative CRM and Loyalty Service adhering to Phase 3A.0 specification.
    Scoped strictly by Tenant and Outlet.
    Preserves transaction boundaries (no hidden commits).
    """

    @staticmethod
    def resolve_customer(
        session: Session,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        tenant_id: Optional[uuid.UUID] = None,
    ) -> Optional[User]:
        """
        Resolves customer within the tenant boundary.
        """
        ctx = get_current_context()
        t_id = tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)

        query = select(User).filter(User.role == "customer", User.tenant_id == t_id)
        if phone:
            query = query.filter(User.phone == phone.strip())
        elif email:
            query = query.filter(User.email == email.strip().lower())
        else:
            return None

        return session.execute(query).scalar_one_or_none()

    @staticmethod
    def record_loyalty(
        session: Session,
        user: User,
        delta: int,
        reason: str,
        order_id: uuid.UUID,
        outlet_id: Optional[uuid.UUID] = None,
    ) -> LoyaltyLedger:
        """
        Records a loyalty point delta against the user.
        Preserves transaction boundaries — flushes without committing.
        """
        ctx = get_current_context()
        t_id = user.tenant_id or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
        o_id = outlet_id or user.outlet_id or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)

        if ctx and not ctx.is_system and str(t_id) != str(ctx.tenant_id):
            raise OwnershipInvariantViolationError(
                f"Cannot update loyalty for user of tenant '{t_id}' under caller tenant '{ctx.tenant_id}'"
            )

        user.loyalty_points = max(0, (user.loyalty_points or 0) + delta)

        entry = LoyaltyLedger(
            tenant_id=t_id,
            outlet_id=o_id,
            user_id=user.id,
            order_id=order_id,
            delta=delta,
            balance_after=user.loyalty_points,
            reason=reason,
        )
        session.add(entry)
        session.flush()

        event = DomainEvent(
            event_type="loyalty.updated",
            aggregate_type="User",
            aggregate_id=str(user.id),
            tenant_id=str(t_id),
            outlet_id=str(o_id) if o_id else None,
            payload={
                "user_id": str(user.id),
                "delta": delta,
                "balance_after": user.loyalty_points,
                "reason": reason,
                "order_id": str(order_id),
            },
        )
        broker.publish_domain_event(event)

        return entry
