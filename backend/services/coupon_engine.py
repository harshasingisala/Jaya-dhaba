from __future__ import annotations
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from sqlalchemy import select, func
from models import Campaign, CouponRedemptionLog


class CouponError(Exception):
    pass


def validate_coupon(session, *, tenant_id, code, subtotal_paise, customer_id=None, now=None):
    if now is None:
        now = datetime.now(timezone.utc)
    code = code.strip().upper()
    coupon = session.execute(
        select(Campaign).where(Campaign.tenant_id == tenant_id, Campaign.code == code, Campaign.active == True)
    ).scalar_one_or_none()
    if not coupon:
        raise CouponError("This code is not recognized.")
    start = coupon.start_date if coupon.start_date.tzinfo else coupon.start_date.replace(tzinfo=timezone.utc)
    end = coupon.end_date if coupon.end_date.tzinfo else coupon.end_date.replace(tzinfo=timezone.utc)
    if now < start:
        raise CouponError("This campaign has not yet commenced.")
    if now > end:
        raise CouponError("This campaign has concluded.")
    if coupon.usage_limit and coupon.usage_count >= coupon.usage_limit:
        raise CouponError("This code has reached its maximum usage.")
    if subtotal_paise < coupon.min_order_value:
        min_rs = Decimal(str(coupon.min_order_value)) / Decimal("100")
        raise CouponError(f"Minimum order of Rs.{min_rs:.2f} required.")
    if customer_id and (coupon.per_customer_usage_limit or 0) > 0:
        used = session.execute(
            select(func.count()).select_from(CouponRedemptionLog).where(
                CouponRedemptionLog.campaign_id == coupon.id,
                CouponRedemptionLog.customer_id == customer_id,
            )
        ).scalar()
        if (used or 0) >= coupon.per_customer_usage_limit:
            raise CouponError("You have already used this code the maximum number of times.")
    if coupon.type == "percentage":
        raw = Decimal(str(subtotal_paise)) * Decimal(str(coupon.value)) / Decimal("100")
        discount = int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    else:
        discount = coupon.value
    discount = min(discount, subtotal_paise)
    return coupon, discount


def redeem_coupon(session, *, tenant_id, code, subtotal_paise, idempotency_key,
                  order_id=None, customer_id=None):
    existing = session.execute(
        select(CouponRedemptionLog).where(CouponRedemptionLog.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing:
        return existing, existing.discount_paise
    coupon, discount = validate_coupon(session, tenant_id=tenant_id, code=code,
                                       subtotal_paise=subtotal_paise, customer_id=customer_id)
    if coupon.stacking_group and order_id:
        conflict = session.execute(
            select(CouponRedemptionLog)
            .join(Campaign, CouponRedemptionLog.campaign_id == Campaign.id)
            .where(CouponRedemptionLog.order_id == order_id,
                   Campaign.stacking_group == coupon.stacking_group)
        ).scalar_one_or_none()
        if conflict:
            raise CouponError("Another coupon from the same promotion group is already applied.")
    coupon.usage_count = (coupon.usage_count or 0) + 1
    log = CouponRedemptionLog(
        tenant_id=tenant_id, campaign_id=coupon.id, customer_id=customer_id,
        order_id=order_id, discount_paise=discount, idempotency_key=idempotency_key,
    )
    session.add(log)
    session.flush()
    return log, discount
