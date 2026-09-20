from __future__ import annotations
import uuid
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
from sqlalchemy import select, func, and_, or_
from models import Customer, Order, OrderRefund

IST = ZoneInfo("Asia/Kolkata")


def compute_rfm(session, *, tenant_id, customer_id, window_days=365, as_of=None, use_orders=False):
    """
    Computes deterministic Recency, Frequency, and Monetary (RFM) metrics for a customer.
    
    Rules:
    - Settled Orders: Only orders with status in ('served', 'completed', 'delivered', 'settled')
    - Cancelled Orders: status == 'cancelled' strictly excluded
    - Fully Refunded Orders: orders where refunded_amount >= total are excluded from Frequency and Recency
    - Partial Refunds: net monetary = sum(Order.total - Order.refunded_amount). Order counts once in Frequency.
    - Zero-Value Orders: count in Frequency; add 0 to Monetary.
    - Guest Orders: excluded unless linked to customer.
    - Timezone: Asia/Kolkata (IST). Date boundaries 00:00:00 to 23:59:59 IST.
    """
    cust = session.execute(
        select(Customer).where(Customer.id == customer_id, Customer.tenant_id == tenant_id)
    ).scalar_one_or_none()
    if not cust:
        return {"r_days": None, "f_count": 0, "m_paise": 0, "window_days": window_days}

    # Reference timestamp in IST
    now_utc = as_of or datetime.now(timezone.utc)
    now_ist = now_utc.astimezone(IST)
    cutoff_ist = (now_ist - timedelta(days=window_days)).replace(hour=0, minute=0, second=0, microsecond=0)
    cutoff_utc = cutoff_ist.astimezone(timezone.utc)

    # Query settled orders belonging to this customer
    cust_match = [Order.customer_id == customer_id]
    if cust.user_id:
        cust_match.append(Order.user_id == cust.user_id)
    if cust.phone:
        cust_match.append(Order.guest_phone == cust.phone)

    order_filter = and_(
        Order.tenant_id == tenant_id,
        or_(*cust_match),
        Order.status.in_(["served", "completed", "delivered", "settled"]),
        Order.status != "cancelled",
    )
    if not use_orders:
        order_filter = and_(order_filter, Order.created_at >= cutoff_utc)

    orders = session.execute(select(Order).where(order_filter).order_by(Order.created_at.desc())).scalars().all()

    valid_orders = []
    total_monetary_paise = 0
    most_recent_ist = None

    for ord in orders:
        total_order_paise = int(ord.total or 0)
        # Sum refunds for this order
        refunds_sum = session.execute(
            select(func.coalesce(func.sum(OrderRefund.amount), 0))
            .where(OrderRefund.order_id == ord.id, OrderRefund.status == "completed")
        ).scalar() or 0
        refunded_paise = int(getattr(ord, "refunded_amount", 0) or 0) or int(refunds_sum)

        # Full refund: exclude from frequency and recency
        if refunded_paise >= total_order_paise and total_order_paise > 0:
            continue

        net_monetary = max(0, total_order_paise - refunded_paise)
        total_monetary_paise += net_monetary
        valid_orders.append(ord)

        if ord.created_at:
            ord_created_ist = ord.created_at.astimezone(IST) if ord.created_at.tzinfo else ord.created_at.replace(tzinfo=timezone.utc).astimezone(IST)
            if most_recent_ist is None or ord_created_ist > most_recent_ist:
                most_recent_ist = ord_created_ist

    f_count = len(valid_orders)
    if most_recent_ist is not None:
        r_days = max(0, (now_ist.date() - most_recent_ist.date()).days)
    else:
        # Fallback to cached first/last visit if no orders found in window
        if cust.last_visit_at:
            last_ist = cust.last_visit_at.astimezone(IST) if cust.last_visit_at.tzinfo else cust.last_visit_at.replace(tzinfo=timezone.utc).astimezone(IST)
            r_days = max(0, (now_ist.date() - last_ist.date()).days)
        else:
            r_days = None

    if use_orders:
        final_f = f_count
        final_m = total_monetary_paise
    else:
        final_f = f_count if f_count > 0 else (cust.total_orders or 0)
        final_m = total_monetary_paise if f_count > 0 else (cust.total_spend_paise or 0)

    return {
        "customer_id": str(customer_id),
        "r_days": r_days,
        "f_count": final_f,
        "m_paise": final_m,
        "loyalty_balance": cust.loyalty_balance or 0,
        "loyalty_tier": cust.loyalty_tier or "bronze",
        "window_days": window_days,
        "timezone": "Asia/Kolkata",
    }


def rfm_distribution(session, *, tenant_id):
    rows = session.execute(
        select(Customer.loyalty_tier, func.count().label("count"))
        .where(Customer.tenant_id == tenant_id, Customer.status == "active")
        .group_by(Customer.loyalty_tier)
    ).all()
    dist = {"bronze": 0, "silver": 0, "gold": 0, "platinum": 0}
    for row in rows:
        tier = row[0] or "bronze"
        if tier in dist:
            dist[tier] = int(row[1])
    return dist
