"""
SaaS Subscriptions, Plan Quotas, Tenant Provisioning & White-Label Branding API Routes.
"""

from __future__ import annotations

import uuid
from flask import Blueprint, jsonify, request
from datetime import datetime, timezone
from sqlalchemy import select, and_, func
from db import get_db

from models import SaaSSubscriptionPlan, TenantSubscription, TenantUsageMeter, FeatureFlag, Outlet, User
from request_context import DEFAULT_TENANT_ID, get_current_context
from services.saas_entitlement_service import SaaSEntitlementService
from services.tenant_provisioning_service import TenantProvisioningService
from services.branding_service import BrandingService

saas_bp = Blueprint("saas", __name__, url_prefix="/api/v1/saas")


@saas_bp.route("/plans", methods=["GET"])
def list_plans():
    """Lists all available commercial SaaS subscription plans."""
    with get_db() as db:
        SaaSEntitlementService.seed_default_plans(db)
        plans = db.execute(select(SaaSSubscriptionPlan).where(SaaSSubscriptionPlan.is_active == True)).scalars().all()
        return jsonify({"plans": [p.to_dict() for p in plans]}), 200


@saas_bp.route("/subscription", methods=["GET"])
def get_subscription():
    """Retrieves current tenant's active subscription, renewal dates, and plan details."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        plan = SaaSEntitlementService.get_tenant_plan(session=db, tenant_id=tenant_id)
        sub = db.execute(
            select(TenantSubscription)
            .where(
                and_(
                    TenantSubscription.tenant_id == tenant_id,
                    TenantSubscription.status.in_(["active", "trialing"]),
                )
            )
            .order_by(TenantSubscription.created_at.desc())
            .execution_options(skip_tenant_isolation=True)
        ).scalars().first()
        return jsonify({
            "tenant_id": str(tenant_id),
            "plan": plan.to_dict() if plan else None,
            "subscription": sub.to_dict() if sub else None,
        }), 200


@saas_bp.route("/subscription", methods=["POST"])
def update_subscription():
    """Creates or upgrades a tenant's subscription plan tier."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}
    tier_code = body.get("tier_code", "growth")
    billing_cycle = body.get("billing_cycle", "monthly")

    with get_db() as db:
        sub = SaaSEntitlementService.create_or_update_subscription(
            session=db,
            tenant_id=tenant_id,
            tier_code=tier_code,
            billing_cycle=billing_cycle,
        )
        db.commit()
        return jsonify({"status": "updated", "subscription": sub.to_dict()}), 200


@saas_bp.route("/subscription/usage", methods=["GET"])
def get_subscription_usage():
    """Returns current billing cycle usage vs plan limits for orders, outlets, and staff."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    period_month = datetime.now(timezone.utc).strftime("%Y-%m")

    with get_db() as db:
        plan = SaaSEntitlementService.get_tenant_plan(session=db, tenant_id=tenant_id)
        
        # Monthly orders count
        orders_qty = db.execute(
            select(TenantUsageMeter.quantity).where(
                and_(
                    TenantUsageMeter.tenant_id == tenant_id,
                    TenantUsageMeter.metric_name == "orders_count",
                    TenantUsageMeter.period_month == period_month,
                )
            )
        ).scalar_one_or_none() or 0

        # Outlets count
        outlets_count = db.execute(
            select(func.count(Outlet.id)).where(
                and_(Outlet.tenant_id == tenant_id, Outlet.status == "active")
            )
        ).scalar_one() or 0

        # Staff count
        staff_count = db.execute(
            select(func.count(User.id)).where(
                and_(User.tenant_id == tenant_id, User.deleted_at.is_(None))
            )
        ).scalar_one() or 0

        max_orders = plan.max_monthly_orders if plan else 1000
        max_outlets = plan.max_outlets if plan else 1
        max_staff = plan.max_staff_accounts if plan else 5

        return jsonify({
            "period_month": period_month,
            "plan_tier": plan.tier_code if plan else "starter",
            "usage": {
                "orders": {
                    "used": orders_qty,
                    "limit": max_orders,
                    "percent": min(100.0, round((orders_qty / max(1, max_orders)) * 100, 1)),
                },
                "outlets": {
                    "used": outlets_count,
                    "limit": max_outlets,
                    "percent": min(100.0, round((outlets_count / max(1, max_outlets)) * 100, 1)),
                },
                "staff": {
                    "used": staff_count,
                    "limit": max_staff,
                    "percent": min(100.0, round((staff_count / max(1, max_staff)) * 100, 1)),
                },
            }
        }), 200


@saas_bp.route("/subscription/cancel", methods=["POST"])
def cancel_subscription():
    """Sets subscription to cancel at the end of the current billing period."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        sub = db.execute(
            select(TenantSubscription)
            .where(
                and_(
                    TenantSubscription.tenant_id == tenant_id,
                    TenantSubscription.status.in_(["active", "trialing"]),
                )
            )
            .order_by(TenantSubscription.created_at.desc())
            .execution_options(skip_tenant_isolation=True)
        ).scalars().first()
        if not sub:
            sub = SaaSEntitlementService.create_or_update_subscription(
                session=db, tenant_id=tenant_id, tier_code="starter"
            )
        sub.cancel_at_period_end = True
        db.commit()
        return jsonify({"status": "updated", "message": "Subscription set to cancel at period end", "subscription": sub.to_dict()}), 200


@saas_bp.route("/feature-flags", methods=["GET"])
def get_feature_flags():
    """Returns resolved feature flags for the current tenant."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        plan = SaaSEntitlementService.get_tenant_plan(session=db, tenant_id=tenant_id)
        plan_features = plan.features if plan and plan.features else []
        
        tenant_flags = db.execute(
            select(FeatureFlag).where(FeatureFlag.tenant_id == tenant_id)
        ).scalars().all()
        overrides = {f.flag_key: f.is_enabled for f in tenant_flags}

        all_known_features = [
            "pos_billing", "thermal_printing", "qr_ordering", 
            "basic_reports", "inventory_basics", "omnichannel_sync",
            "recipe_cogs", "kds_multistation", "expediter_bump_bar",
            "loyalty_crm", "developer_api", "central_kitchen",
            "inter_outlet_transfers", "franchise_royalty",
            "white_label", "jaya_ai_briefings", "fraud_detection_ai"
        ]

        resolved = []
        for feat in all_known_features:
            is_enabled = overrides.get(feat, feat in plan_features)
            has_override = feat in overrides
            resolved.append({
                "flag_key": feat,
                "is_enabled": is_enabled,
                "source": "tenant_override" if has_override else "plan_entitlement",
                "in_plan": feat in plan_features,
            })
        return jsonify({"feature_flags": resolved}), 200


@saas_bp.route("/feature-flags", methods=["POST"])
def set_feature_flag():
    """Toggles or creates a tenant feature flag override."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}
    flag_key = body.get("flag_key")
    is_enabled = body.get("is_enabled", True)
    if not flag_key:
        return jsonify({"error": "flag_key is required"}), 400

    with get_db() as db:
        flag = db.execute(
            select(FeatureFlag).where(
                and_(FeatureFlag.tenant_id == tenant_id, FeatureFlag.flag_key == flag_key)
            )
        ).scalars().first()
        if flag:
            flag.is_enabled = is_enabled
        else:
            flag = FeatureFlag(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                flag_key=flag_key,
                is_enabled=is_enabled,
                description=f"Tenant override for {flag_key}",
            )
            db.add(flag)
        db.commit()
        return jsonify({"status": "saved", "feature_flag": flag.to_dict()}), 200


import re
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash
from models import Tenant, User

@saas_bp.route("/provision", methods=["POST"])
def provision_tenant():
    """One-click atomic tenant provisioning endpoint."""
    body = request.get_json(force=True) or {}
    name = body.get("tenant_name")
    subdomain = body.get("subdomain")
    admin_email = body.get("admin_email")
    template = body.get("template_type", "dhaba")
    plan = body.get("plan_tier", "starter")

    if not name or not subdomain or not admin_email:
        return jsonify({"error": "Missing required fields"}), 400

    if not re.match(r"^[a-z0-9-]+$", subdomain):
        return jsonify({"error": "Invalid subdomain format"}), 400
        
    if template not in ["dhaba", "qsr"]:
        return jsonify({"error": "Invalid template type"}), 400
        
    if plan not in ["starter", "growth", "enterprise"]:
        return jsonify({"error": "Invalid plan tier"}), 400

    with get_db() as db:
        # Check uniqueness
        if db.execute(select(Tenant).where(Tenant.subdomain == subdomain)).scalar_one_or_none():
            return jsonify({"error": "Subdomain already in use"}), 409
            
        if db.execute(select(User).where(User.email == admin_email)).scalar_one_or_none():
            return jsonify({"error": "Email already registered"}), 409

        result = TenantProvisioningService.provision_new_tenant(
            session=db,
            tenant_name=name,
            subdomain=subdomain,
            admin_email=admin_email,
            template_type=template,
            plan_tier=plan,
        )
        
        # Create Owner User
        owner = User(
            id=uuid.uuid4(),
            email=admin_email,
            password_hash=generate_password_hash("Changeme123!"),
            role="owner",
            tenant_id=uuid.UUID(result["tenant_id"]),
            outlet_id=uuid.UUID(result["outlet_id"]),
        )
        db.add(owner)
        db.commit()
        return jsonify(result), 201


@saas_bp.route("/white-label", methods=["GET"])
def get_white_label():
    """Retrieves branding styling config for tenant."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        config = BrandingService.get_or_create_config(session=db, tenant_id=tenant_id)
        return jsonify(config.to_dict()), 200


@saas_bp.route("/white-label", methods=["POST"])
def update_white_label():
    """Updates branding styling and receipt customizations."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    with get_db() as db:
        config = BrandingService.update_config(session=db, tenant_id=tenant_id, updates=body)
        db.commit()
        return jsonify({"status": "updated", "white_label": config.to_dict()}), 200


@saas_bp.route("/receipt/<order_id>", methods=["GET"])
def get_receipt(order_id):
    """Generates formatted thermal receipt text for an order."""
    o_id = uuid.UUID(order_id)
    width = int(request.args.get("width", 80))
    with get_db() as db:
        text_receipt = BrandingService.generate_receipt_text(session=db, order_id=o_id, paper_width=width)
        return jsonify({"order_id": order_id, "receipt_text": text_receipt}), 200
