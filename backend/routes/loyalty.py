from __future__ import annotations
from request_context import get_current_context
import uuid
from flask import Blueprint, g, jsonify, request
from sqlalchemy import select
from auth import require_role
import db
from models import Customer, LoyaltyPolicy, LoyaltyTierConfig
from services import loyalty_engine
from services.tier_engine import maybe_upgrade_tier

bp = Blueprint("loyalty", __name__, url_prefix="/api/loyalty")


@bp.get("/policy")
@require_role("manager")
def get_policy():
    with db.get_db() as session:
        policy = session.execute(
            select(LoyaltyPolicy).where(LoyaltyPolicy.tenant_id == get_current_context().tenant_id)
        ).scalar_one_or_none()
        if not policy:
            return jsonify({"success": True, "policy": None}), 200
        return jsonify({"success": True, "policy": policy.to_dict()}), 200


@bp.put("/policy")
@require_role("owner")
def upsert_policy():
    data = request.get_json(force=True) or {}
    with db.get_db() as session:
        policy = session.execute(
            select(LoyaltyPolicy).where(LoyaltyPolicy.tenant_id == get_current_context().tenant_id)
        ).scalar_one_or_none()
        if not policy:
            policy = LoyaltyPolicy(tenant_id=get_current_context().tenant_id)
            session.add(policy)
        allowed_fields = {
            "name", "earn_per_100_paise", "earn_base", "min_order_paise",
            "multiplier_bronze", "multiplier_silver", "multiplier_gold", "multiplier_platinum",
            "min_redeem_points", "max_redeem_pct", "expiry_days", "active",
        }
        for field in allowed_fields:
            if field in data:
                setattr(policy, field, data[field])
        session.commit()
        session.refresh(policy)
        return jsonify({"success": True, "policy": policy.to_dict()}), 200


@bp.post("/adjust")
@require_role("manager")
def adjust():
    data = request.get_json(force=True) or {}
    customer_id = data.get("customer_id")
    delta = data.get("delta")
    reason = data.get("reason", "manual_adjustment")
    ikey = data.get("idempotency_key") or str(uuid.uuid4())
    if not customer_id or delta is None:
        return jsonify({"success": False, "message": "customer_id and delta required"}), 400
    with db.get_db() as session:
        try:
            entry = loyalty_engine.adjust_points(
                session, tenant_id=get_current_context().tenant_id,
                customer_id=uuid.UUID(customer_id),
                delta=int(delta), reason=reason,
                idempotency_key=ikey, actor_id=g.current_user["id"] if g.current_user else None,
            )
            # Check tier upgrade
            cust = session.execute(select(Customer).where(Customer.id == uuid.UUID(customer_id))).scalar_one_or_none()
            if cust:
                maybe_upgrade_tier(session, customer=cust)
            session.commit()
            return jsonify({
                "success": True,
                "delta": entry.delta,
                "balance_after": entry.balance_after,
                "idempotency_key": ikey,
            }), 200
        except loyalty_engine.InsufficientBalanceError as e:
            return jsonify({"success": False, "message": str(e)}), 409
        except loyalty_engine.LoyaltyError as e:
            return jsonify({"success": False, "message": str(e)}), 400


@bp.get("/tiers")
@require_role("staff")
def list_tiers():
    with db.get_db() as session:
        tiers = session.execute(
            select(LoyaltyTierConfig)
            .where(LoyaltyTierConfig.tenant_id == get_current_context().tenant_id, LoyaltyTierConfig.active == True)
            .order_by(LoyaltyTierConfig.rank)
        ).scalars().all()
        if not tiers:
            return jsonify({"success": True, "tiers": [
                {"name": "bronze",   "rank": 1, "spend_threshold_paise": 0,       "badge_color": "#cd7f32"},
                {"name": "silver",   "rank": 2, "spend_threshold_paise": 500000,  "badge_color": "#c0c0c0"},
                {"name": "gold",     "rank": 3, "spend_threshold_paise": 1500000, "badge_color": "#ffd700"},
                {"name": "platinum", "rank": 4, "spend_threshold_paise": 5000000, "badge_color": "#e5e4e2"},
            ]}), 200
        return jsonify({
            "success": True,
            "tiers": [
                {
                    "id": str(t.id), "name": t.name, "rank": t.rank,
                    "spend_threshold_paise": t.spend_threshold_paise,
                    "order_threshold": t.order_threshold,
                    "badge_color": t.badge_color,
                }
                for t in tiers
            ],
        }), 200


@bp.get("/ledger")
@require_role("staff")
def get_ledger():
    with db.get_db() as session:
        from models import LoyaltyLedger
        entries = session.execute(
            select(LoyaltyLedger)
            .where(LoyaltyLedger.tenant_id == get_current_context().tenant_id)
            .order_by(LoyaltyLedger.created_at.desc())
            .limit(200)
        ).scalars().all()
        return jsonify({
            "success": True,
            "data": [
                {
                    "id": str(e.id),
                    "customer_id": str(e.customer_id),
                    "delta": e.delta,
                    "balance_after": e.balance_after,
                    "reason": e.reason,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in entries
            ]
        }), 200

