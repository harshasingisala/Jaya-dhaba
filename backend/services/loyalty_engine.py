from __future__ import annotations
import uuid
from decimal import Decimal, ROUND_HALF_UP, ROUND_FLOOR
from datetime import datetime, timezone
from sqlalchemy import select
from models import Customer, LoyaltyLedger, LoyaltyPolicy


class LoyaltyError(Exception):
    pass

class InsufficientBalanceError(LoyaltyError):
    pass


def _get_policy(session, tenant_id):
    return session.execute(
        select(LoyaltyPolicy).where(LoyaltyPolicy.tenant_id == tenant_id, LoyaltyPolicy.active == True)
    ).scalar_one_or_none()


def _multiplier_for_tier(policy, tier):
    return {
        'bronze':   Decimal(str(policy.multiplier_bronze)),
        'silver':   Decimal(str(policy.multiplier_silver)),
        'gold':     Decimal(str(policy.multiplier_gold)),
        'platinum': Decimal(str(policy.multiplier_platinum)),
    }.get(tier, Decimal('1.0000'))


def _existing_ledger(session, idempotency_key):
    return session.execute(
        select(LoyaltyLedger).where(LoyaltyLedger.idempotency_key == idempotency_key)
    ).scalar_one_or_none()


def _lock_customer(session, customer_id, tenant_id=None):
    stmt = select(Customer).where(Customer.id == customer_id)
    if tenant_id:
        stmt = stmt.where(Customer.tenant_id == tenant_id)
    return session.execute(stmt.with_for_update()).scalar_one_or_none()


def _record(session, *, tenant_id, customer_id, user_id, order_id, delta, reason,
            event_type, idempotency_key, actor_id=None, metadata=None):
    cust = _lock_customer(session, customer_id, tenant_id)
    if not cust:
        raise LoyaltyError(f'Customer {customer_id} not found')
    
    current_balance = cust.loyalty_balance or 0
    if event_type == 'REFUND_REVERSAL':
        new_balance = max(0, current_balance + delta)
    else:
        new_balance = current_balance + delta

    entry = LoyaltyLedger(
        tenant_id=tenant_id, user_id=user_id, order_id=order_id,
        delta=delta, balance_after=new_balance, reason=reason,
        event_type=event_type, idempotency_key=idempotency_key,
        actor_id=actor_id, customer_id=customer_id, metadata_=metadata or {},
    )
    session.add(entry)
    cust.loyalty_balance = new_balance
    cust.updated_at = datetime.now(timezone.utc)
    session.flush()
    return entry


def earn_points(session, *, tenant_id, customer_id, order_id, net_paid_paise=None,
                order=None, idempotency_key, user_id=None):
    """
    Awards loyalty points on authoritative earning base:
    earning_base = max(0, subtotal - discount_amount - loyalty_discount).
    Excludes taxes (GST) and parcel charges.
    """
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing

    if order is not None:
        subtotal = int(getattr(order, 'subtotal', 0) or 0)
        discount = int(getattr(order, 'discount_amount', 0) or 0)
        loyalty_disc = int(getattr(order, 'loyalty_discount', 0) or 0)
        earning_base_paise = max(0, subtotal - discount - loyalty_disc)
    elif net_paid_paise is not None:
        earning_base_paise = int(net_paid_paise)
    else:
        earning_base_paise = 0

    policy = _get_policy(session, tenant_id)
    if not policy:
        return None
    if earning_base_paise < policy.min_order_paise:
        return None

    cust = _lock_customer(session, customer_id, tenant_id)
    if not cust:
        return None

    base = Decimal(str(earning_base_paise))
    rate = Decimal(str(policy.earn_per_100_paise))
    multiplier = _multiplier_for_tier(policy, cust.loyalty_tier or 'bronze')
    raw = (base * rate * multiplier) / Decimal('100')
    points = int(raw.quantize(Decimal('1'), rounding=ROUND_FLOOR))
    if points < 0:
        return None

    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=user_id,
        order_id=order_id, delta=points, reason='order_earn', event_type='EARN',
        idempotency_key=idempotency_key,
        metadata={'earning_base_paise': earning_base_paise, 'policy_id': str(policy.id)},
    )


def redeem_points(session, *, tenant_id, customer_id, order_id, points_to_redeem,
                  order_total_paise, idempotency_key, user_id=None):
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing

    policy = _get_policy(session, tenant_id)
    min_pts = policy.min_redeem_points if policy else 10
    max_pct = Decimal(str(policy.max_redeem_pct)) if policy else Decimal('50.00')
    if points_to_redeem < min_pts:
        raise LoyaltyError(f'Minimum {min_pts} points required')

    # Max allowable discount in paise = order_total_paise * max_pct / 100
    # 1 point = 25 paise (₹0.25)
    max_discount_paise = (Decimal(str(order_total_paise)) * max_pct / Decimal('100'))
    max_points_allowed = int(max_discount_paise / Decimal('25'))
    if points_to_redeem > max_points_allowed:
        raise LoyaltyError("Points redemption exceeds maximum allowed percentage")

    cust = _lock_customer(session, customer_id, tenant_id)
    if not cust:
        raise LoyaltyError(f'Customer {customer_id} not found')
    if (cust.loyalty_balance or 0) < points_to_redeem:
        raise InsufficientBalanceError(f'Insufficient: have {cust.loyalty_balance}, need {points_to_redeem}')

    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=user_id,
        order_id=order_id, delta=-points_to_redeem, reason='order_redeem', event_type='REDEEM',
        idempotency_key=idempotency_key,
        metadata={'requested': points_to_redeem, 'capped': points_to_redeem},
    )


def adjust_points(session, *, tenant_id, customer_id, delta, reason,
                  idempotency_key, actor_id=None, actor=None):
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing

    if not (reason or "").strip():
        raise LoyaltyError("reason required")
    actor_str = str(actor or actor_id or "").strip()
    if not actor_str:
        raise LoyaltyError("actor required")

    cust = _lock_customer(session, customer_id, tenant_id)
    if not cust:
        raise LoyaltyError(f'Customer {customer_id} not found')
    if delta < 0 and (cust.loyalty_balance or 0) + delta < 0:
        raise LoyaltyError('Adjustment would result in negative balance')

    aid = None
    if actor_id:
        if isinstance(actor_id, uuid.UUID):
            aid = actor_id
        else:
            try:
                aid = uuid.UUID(str(actor_id))
            except (ValueError, AttributeError):
                aid = None
    elif actor:
        try:
            aid = uuid.UUID(str(actor))
        except (ValueError, AttributeError):
            aid = None

    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=None,
        order_id=None, delta=delta, reason=reason, event_type='ADJUSTMENT',
        idempotency_key=idempotency_key, actor_id=aid,
        metadata={'actor': actor_str},
    )


def reverse_earn(session, *, tenant_id, customer_id, original_earn_idempotency_key,
                 idempotency_key, order_id=None, actor_id=None):
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing

    original = session.execute(
        select(LoyaltyLedger).where(LoyaltyLedger.idempotency_key == original_earn_idempotency_key)
    ).scalar_one_or_none()
    if not original or original.delta <= 0:
        return None

    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=None,
        order_id=order_id, delta=-original.delta, reason='refund_reversal',
        event_type='REFUND_REVERSAL', idempotency_key=idempotency_key,
        actor_id=actor_id, metadata={'original_key': original_earn_idempotency_key},
    )


def bonus_points(session, *, tenant_id, customer_id, points, reason,
                 idempotency_key, actor_id=None, metadata=None):
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing
    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=None,
        order_id=None, delta=points, reason=reason, event_type='BONUS',
        idempotency_key=idempotency_key, actor_id=actor_id, metadata=metadata,
    )


def expire_points(session, *, tenant_id, customer_id, points, reason,
                  idempotency_key, actor_id=None):
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing
    cust = _lock_customer(session, customer_id, tenant_id)
    if not cust:
        raise LoyaltyError(f'Customer {customer_id} not found')
    to_expire = min(points, cust.loyalty_balance or 0)
    if to_expire <= 0:
        return None
    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=None,
        order_id=None, delta=-to_expire, reason=reason, event_type='EXPIRY',
        idempotency_key=idempotency_key, actor_id=actor_id,
    )


def correction_points(session, *, tenant_id, customer_id, delta, reason,
                      idempotency_key, actor_id=None):
    existing = _existing_ledger(session, idempotency_key)
    if existing:
        return existing
    return _record(
        session, tenant_id=tenant_id, customer_id=customer_id, user_id=None,
        order_id=None, delta=delta, reason=reason, event_type='CORRECTION',
        idempotency_key=idempotency_key, actor_id=actor_id,
    )
