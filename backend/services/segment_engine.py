from __future__ import annotations
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from models import Customer


def evaluate_segment(session, *, tenant_id, filter_rules, page=1, per_page=100):
    q = select(Customer).where(Customer.tenant_id == tenant_id, Customer.status == "active")
    now = datetime.now(timezone.utc)
    if "recency_days" in filter_rules:
        cutoff = now - timedelta(days=int(filter_rules["recency_days"]))
        q = q.where(Customer.last_visit_at >= cutoff)
    if "no_order_in_days" in filter_rules:
        cutoff = now - timedelta(days=int(filter_rules["no_order_in_days"]))
        q = q.where((Customer.last_visit_at < cutoff) | Customer.last_visit_at.is_(None))
    if "first_order_in_days" in filter_rules:
        cutoff = now - timedelta(days=int(filter_rules["first_order_in_days"]))
        q = q.where(Customer.first_visit_at >= cutoff)
    if "min_spend_paise" in filter_rules:
        q = q.where(Customer.total_spend_paise >= int(filter_rules["min_spend_paise"]))
    if "max_spend_paise" in filter_rules:
        q = q.where(Customer.total_spend_paise <= int(filter_rules["max_spend_paise"]))
    if "min_orders" in filter_rules:
        q = q.where(Customer.total_orders >= int(filter_rules["min_orders"]))
    if "max_orders" in filter_rules:
        q = q.where(Customer.total_orders <= int(filter_rules["max_orders"]))
    if "tier" in filter_rules:
        tiers = filter_rules["tier"] if isinstance(filter_rules["tier"], list) else [filter_rules["tier"]]
        q = q.where(Customer.loyalty_tier.in_(tiers))
    offset = (page - 1) * per_page
    q = q.order_by(Customer.last_visit_at.desc().nullslast()).limit(per_page).offset(offset)
    return list(session.execute(q).scalars().all())


def count_segment(session, *, tenant_id, filter_rules):
    q = select(func.count()).select_from(Customer).where(
        Customer.tenant_id == tenant_id, Customer.status == "active")
    now = datetime.now(timezone.utc)
    if "recency_days" in filter_rules:
        cutoff = now - timedelta(days=int(filter_rules["recency_days"]))
        q = q.where(Customer.last_visit_at >= cutoff)
    if "no_order_in_days" in filter_rules:
        cutoff = now - timedelta(days=int(filter_rules["no_order_in_days"]))
        q = q.where((Customer.last_visit_at < cutoff) | Customer.last_visit_at.is_(None))
    if "min_spend_paise" in filter_rules:
        q = q.where(Customer.total_spend_paise >= int(filter_rules["min_spend_paise"]))
    if "max_spend_paise" in filter_rules:
        q = q.where(Customer.total_spend_paise <= int(filter_rules["max_spend_paise"]))
    if "min_orders" in filter_rules:
        q = q.where(Customer.total_orders >= int(filter_rules["min_orders"]))
    if "tier" in filter_rules:
        tiers = filter_rules["tier"] if isinstance(filter_rules["tier"], list) else [filter_rules["tier"]]
        q = q.where(Customer.loyalty_tier.in_(tiers))
    return session.execute(q).scalar() or 0
