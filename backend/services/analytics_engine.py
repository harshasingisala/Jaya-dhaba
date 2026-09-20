from __future__ import annotations
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from models import Customer, LoyaltyLedger, Campaign, CouponRedemptionLog, MarketingCampaign, CampaignAudienceSnapshot


def growth_overview(session, *, tenant_id):
    total = session.execute(
        select(func.count()).select_from(Customer).where(Customer.tenant_id == tenant_id)
    ).scalar() or 0
    active = session.execute(
        select(func.count()).select_from(Customer)
        .where(Customer.tenant_id == tenant_id, Customer.status == "active")
    ).scalar() or 0
    cutoff_30 = datetime.now(timezone.utc) - timedelta(days=30)
    new_30 = session.execute(
        select(func.count()).select_from(Customer)
        .where(Customer.tenant_id == tenant_id, Customer.created_at >= cutoff_30)
    ).scalar() or 0
    returning = session.execute(
        select(func.count()).select_from(Customer)
        .where(Customer.tenant_id == tenant_id, Customer.total_orders > 1, Customer.status == "active")
    ).scalar() or 0
    return {"total_customers": int(total), "active_customers": int(active),
            "new_last_30_days": int(new_30), "returning_customers": int(returning)}


def loyalty_stats(session, *, tenant_id):
    issued = session.execute(
        select(func.coalesce(func.sum(LoyaltyLedger.delta), 0))
        .where(LoyaltyLedger.tenant_id == tenant_id, LoyaltyLedger.event_type == "EARN")
    ).scalar() or 0
    redeemed = session.execute(
        select(func.coalesce(func.sum(LoyaltyLedger.delta), 0))
        .where(LoyaltyLedger.tenant_id == tenant_id, LoyaltyLedger.event_type == "REDEEM")
    ).scalar() or 0
    outstanding = session.execute(
        select(func.coalesce(func.sum(Customer.loyalty_balance), 0))
        .where(Customer.tenant_id == tenant_id, Customer.status == "active")
    ).scalar() or 0
    tier_dist = session.execute(
        select(Customer.loyalty_tier, func.count().label("count"))
        .where(Customer.tenant_id == tenant_id, Customer.status == "active")
        .group_by(Customer.loyalty_tier)
    ).all()
    return {"points_issued": int(issued), "total_points_issued": int(issued), "points_redeemed": abs(int(redeemed)),
            "points_outstanding": int(outstanding),
            "tier_distribution": {r[0]: int(r[1]) for r in tier_dist}}


def coupon_stats(session, *, tenant_id):
    total = session.execute(
        select(func.count()).select_from(Campaign).where(Campaign.tenant_id == tenant_id)
    ).scalar() or 0
    redemptions = session.execute(
        select(func.count()).select_from(CouponRedemptionLog).where(CouponRedemptionLog.tenant_id == tenant_id)
    ).scalar() or 0
    return {"total_coupons": int(total), "total_redemptions": int(redemptions)}


def campaign_stats(session, *, tenant_id):
    total_sent = session.execute(
        select(func.count()).select_from(CampaignAudienceSnapshot)
        .join(MarketingCampaign, CampaignAudienceSnapshot.marketing_campaign_id == MarketingCampaign.id)
        .where(MarketingCampaign.tenant_id == tenant_id, CampaignAudienceSnapshot.status == "sent")
    ).scalar() or 0
    return {"messages_sent": int(total_sent)}
