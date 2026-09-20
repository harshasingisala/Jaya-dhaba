from __future__ import annotations
from request_context import get_current_context
import uuid
from flask import Blueprint, g, jsonify, request
from sqlalchemy import select
from auth import require_role
import db
from models import Campaign, CouponRedemptionLog, Order, Customer
from services.coupon_engine import validate_coupon, redeem_coupon, CouponError

bp = Blueprint("coupons", __name__, url_prefix="/api/coupons")


@bp.post("/validate")
def validate():
    """
    Validate coupon without committing a redemption.
    Zero-trust: tenant_id, discount amounts, and pricing from client are strictly ignored.
    """
    data = request.get_json(force=True) or {}
    code = (data.get("code") or "").strip()
    order_id = data.get("order_id")
    customer_id = data.get("customer_id")
    subtotal = int(data.get("subtotal_paise", 0))

    if not code:
        return jsonify({"success": False, "message": "code required"}), 400

    with db.get_db() as session:
        # Zero-trust: derive subtotal from authoritative Order record if order_id provided
        if order_id:
            try:
                ord = session.execute(
                    select(Order).where(Order.id == uuid.UUID(order_id), Order.tenant_id == get_current_context().tenant_id)
                ).scalar_one_or_none()
                if ord:
                    subtotal = ord.subtotal
            except Exception:
                pass

        try:
            coupon, discount = validate_coupon(
                session, tenant_id=get_current_context().tenant_id, code=code,
                subtotal_paise=subtotal,
                customer_id=uuid.UUID(customer_id) if customer_id else None,
            )
            return jsonify({
                "success": True,
                "valid": True,
                "coupon_id": str(coupon.id),
                "discount_paise": discount,
                "type": coupon.type,
                "value": coupon.value,
            }), 200
        except CouponError as e:
            return jsonify({"success": True, "valid": False, "message": str(e)}), 200


@bp.post("/apply")
@require_role("staff")
def apply():
    """
    Redeem a coupon atomically. Idempotent via idempotency_key.
    Zero-trust: tenant_id, outlet_id, and discounts supplied by client are strictly ignored.
    """
    data = request.get_json(force=True) or {}
    code = (data.get("code") or "").strip()
    order_id = data.get("order_id")
    customer_id = data.get("customer_id")
    subtotal = int(data.get("subtotal_paise", 0))
    ikey = data.get("idempotency_key") or str(uuid.uuid4())

    if not code:
        return jsonify({"success": False, "message": "code required"}), 400

    with db.get_db() as session:
        # Zero-trust: server-derives subtotal from authoritative Order record
        if order_id:
            try:
                ord = session.execute(
                    select(Order).where(Order.id == uuid.UUID(order_id), Order.tenant_id == get_current_context().tenant_id)
                ).scalar_one_or_none()
                if ord:
                    subtotal = ord.subtotal
                    if not customer_id and ord.user_id:
                        cust = session.execute(
                            select(Customer).where(Customer.user_id == ord.user_id, Customer.tenant_id == get_current_context().tenant_id)
                        ).scalar_one_or_none()
                        if cust:
                            customer_id = str(cust.id)
            except Exception:
                pass

        try:
            log, discount = redeem_coupon(
                session, tenant_id=get_current_context().tenant_id, code=code,
                subtotal_paise=subtotal,
                idempotency_key=ikey,
                order_id=uuid.UUID(order_id) if order_id else None,
                customer_id=uuid.UUID(customer_id) if customer_id else None,
            )
            session.commit()
            return jsonify({
                "success": True,
                "discount_paise": discount,
                "redemption_id": str(log.id),
                "idempotency_key": ikey,
            }), 200
        except CouponError as e:
            return jsonify({"success": False, "message": str(e)}), 409


@bp.get("")
@require_role("manager")
def list_coupons():
    with db.get_db() as session:
        coupons = session.execute(
            select(Campaign)
            .where(Campaign.tenant_id == get_current_context().tenant_id)
            .order_by(Campaign.created_at.desc())
            .limit(200)
        ).scalars().all()
        return jsonify({
            "success": True,
            "coupons": [
                {
                    "id": str(c.id), "code": c.code, "title": c.title,
                    "type": c.type, "value": c.value, "active": c.active,
                    "usage_count": c.usage_count, "usage_limit": c.usage_limit,
                    "start_date": c.start_date.isoformat() if c.start_date else None,
                    "end_date": c.end_date.isoformat() if c.end_date else None,
                    "per_customer_usage_limit": c.per_customer_usage_limit,
                }
                for c in coupons
            ],
        }), 200
