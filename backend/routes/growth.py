from __future__ import annotations
from request_context import get_current_context
from flask import Blueprint, g, jsonify
from auth import require_role
import db
from services.analytics_engine import (
    growth_overview, loyalty_stats, coupon_stats, campaign_stats
)
from services.rfm_engine import rfm_distribution

bp = Blueprint("growth", __name__, url_prefix="/api/growth")


@bp.get("/overview")
@require_role("manager")
def overview():
    with db.get_db() as session:
        data = growth_overview(session, tenant_id=get_current_context().tenant_id)
        return jsonify({"success": True, **data}), 200


@bp.get("/loyalty")
@bp.get("/loyalty-stats")
@require_role("manager")
def loyalty():
    with db.get_db() as session:
        data = loyalty_stats(session, tenant_id=get_current_context().tenant_id)
        return jsonify({"success": True, **data}), 200


@bp.get("/coupons")
@bp.get("/coupon-stats")
@require_role("manager")
def coupons():
    with db.get_db() as session:
        data = coupon_stats(session, tenant_id=get_current_context().tenant_id)
        return jsonify({"success": True, **data}), 200


@bp.get("/campaigns")
@bp.get("/campaign-stats")
@require_role("manager")
def campaigns():
    with db.get_db() as session:
        data = campaign_stats(session, tenant_id=get_current_context().tenant_id)
        return jsonify({"success": True, **data}), 200


@bp.get("/rfm")
@require_role("manager")
def rfm():
    with db.get_db() as session:
        dist = rfm_distribution(session, tenant_id=get_current_context().tenant_id)
        return jsonify({"success": True, "tier_distribution": dist}), 200
