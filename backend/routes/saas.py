"""
SaaS Subscriptions, Plan Quotas, Tenant Provisioning & White-Label Branding API Routes.
"""

from __future__ import annotations

import uuid
from flask import Blueprint, jsonify, request
from sqlalchemy import select
from db import get_db

from models import SaaSSubscriptionPlan, TenantSubscription, TenantUsageMeter
from request_context import DEFAULT_TENANT_ID, get_current_context
from services.saas_entitlement_service import SaaSEntitlementService
from services.tenant_provisioning_service import TenantProvisioningService
from services.branding_service import BrandingService

saas_bp = Blueprint("saas", __name__, url_prefix="/api/v1/saas")


@saas_bp.route("/plans", methods=["GET"])
def list_plans():
    """Lists all available commercial SaaS subscription plans."""
    with get_db() as db:
        plans = db.execute(select(SaaSSubscriptionPlan).where(SaaSSubscriptionPlan.is_active == True)).scalars().all()
        return jsonify({"plans": [p.to_dict() for p in plans]}), 200


@saas_bp.route("/subscription", methods=["GET"])
def get_subscription():
    """Retrieves current tenant's active subscription and plan details."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        plan = SaaSEntitlementService.get_tenant_plan(session=db, tenant_id=tenant_id)
        return jsonify({"tenant_id": str(tenant_id), "plan": plan.to_dict() if plan else None}), 200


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
