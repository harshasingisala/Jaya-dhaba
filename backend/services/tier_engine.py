from __future__ import annotations
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from models import Customer, Order, LoyaltyTierConfig, LoyaltyTierHistory


def _get_tiers(session, tenant_id):
    return session.execute(
        select(LoyaltyTierConfig)
        .where(LoyaltyTierConfig.tenant_id == tenant_id, LoyaltyTierConfig.active == True)
        .order_by(LoyaltyTierConfig.rank.desc())
    ).scalars().all()


def evaluate_tier(session, *, customer, tenant_id=None, use_order_history=False):
    tid = tenant_id or customer.tenant_id
    tiers = _get_tiers(session, tid)

    if use_order_history:
        cutoff = datetime.now(timezone.utc) - timedelta(days=365)
        orders = session.execute(
            select(Order).where(
                Order.customer_id == customer.id,
                Order.tenant_id == tid,
                Order.status.in_(["settled", "completed", "served", "delivered"]),
                Order.created_at >= cutoff,
            )
        ).scalars().all()
        spend = sum(int(o.total or 0) for o in orders)
    else:
        spend = int(customer.total_spend_paise or 0)

    orders_count = int(customer.total_orders or 0)
    new_tier = "bronze"

    if tiers:
        for tier in tiers:
            if spend >= tier.spend_threshold_paise or orders_count >= tier.order_threshold:
                new_tier = tier.name
                break
    else:
        # Default approved rolling spend tiers:
        # Bronze: 0, Silver: 5,000 (500,000 paise), Gold: 15,000 (1,500,000 paise), Platinum: 50,000 (5,000,000 paise)
        if spend >= 5000000:
            new_tier = "platinum"
        elif spend >= 1500000:
            new_tier = "gold"
        elif spend >= 500000:
            new_tier = "silver"
        else:
            new_tier = "bronze"

    customer.loyalty_tier = new_tier
    return new_tier


def maybe_upgrade_tier(session, *, customer, actor_id=None):
    old_tier = customer.loyalty_tier
    new_tier = evaluate_tier(session, customer=customer)
    if new_tier == old_tier:
        return False
    history = LoyaltyTierHistory(
        customer_id=customer.id, tenant_id=customer.tenant_id,
        old_tier=old_tier, new_tier=new_tier,
        reason='spend_qualification', actor_id=actor_id,
    )
    session.add(history)
    customer.loyalty_tier = new_tier
    customer.tier_since = datetime.now(timezone.utc)
    customer.updated_at = datetime.now(timezone.utc)
    return True
