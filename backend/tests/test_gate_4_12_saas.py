"""
Gate 4.12 Verification Suite — SaaS Platform & Subscription Governance:
- Commercial SaaS Subscription Plans (Starter, Growth, Enterprise)
- Subscription Lifecycle, Upgrades, Billing Cycles & Renewal Tracking
- Feature Gate Enforcement & Plan Entitlement Verification
- Hard Multi-Tenant Quota Enforcement (Orders, Outlets, Staff Accounts)
- Monthly Usage Metering & Usage Statistics API
- Granular Feature Flag Dynamic Overrides & Hierarchy
- Subscription Cancellation at Period End
"""
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
import pytest
from flask_jwt_extended import create_access_token

import db
from models import (
    User, Outlet, Tenant, SaaSSubscriptionPlan, TenantSubscription,
    TenantUsageMeter, FeatureFlag
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.saas_entitlement_service import (
    SaaSEntitlementService, PlanQuotaExceededError, FeatureNotEntitledError
)
from tests.conftest import get_csrf


def _auth_headers(client, app, role="owner"):
    email = f"saas_admin_{uuid.uuid4().hex[:6]}@jayadhaba.com"
    with app.app_context():
        with db.get_db() as s:
            u = User(
                id=uuid.uuid4(),
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                email=email,
                role=role,
                phone=f"{uuid.uuid4().int % 10000000000:010d}",
                password_hash="test-hash",
            )
            s.add(u)
            s.commit()
            user_id = str(u.id)
        token = create_access_token(identity=user_id)
        csrf = get_csrf(client)
        return {
            "Authorization": f"Bearer {token}",
            "X-CSRF-Token": csrf,
            "Content-Type": "application/json",
            "X-Tenant-Id": str(DEFAULT_TENANT_ID),
            "X-Outlet-Id": str(DEFAULT_OUTLET_ID),
        }


def test_01_saas_plans_catalog(client, app):
    """Verifies that all commercial SaaS tiers exist with correct quotas and pricing."""
    headers = _auth_headers(client, app)
    resp = client.get("/api/v1/saas/plans", headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert "plans" in data
    plans = {p["tier_code"]: p for p in data["plans"]}

    assert "starter" in plans
    assert "growth" in plans
    assert "enterprise" in plans

    # Verify starter constraints
    assert plans["starter"]["max_outlets"] == 1
    assert plans["starter"]["max_monthly_orders"] >= 1000
    assert "pos_billing" in plans["starter"]["features"]

    # Verify enterprise breadth
    assert plans["enterprise"]["max_outlets"] >= 100
    assert "central_kitchen" in plans["enterprise"]["features"]
    assert "developer_api" in plans["enterprise"]["features"]


def test_02_subscription_upgrade_and_retrieval(client, app):
    """Verifies subscription creation, upgrade to growth/enterprise, and plan retrieval."""
    headers = _auth_headers(client, app)

    # 1. Upgrade to Growth Plan
    r_upgrade = client.post("/api/v1/saas/subscription", json={
        "tier_code": "growth",
        "billing_cycle": "annual"
    }, headers=headers)
    assert r_upgrade.status_code == 200
    sub_data = r_upgrade.get_json()["subscription"]
    assert sub_data["status"] == "active"
    assert sub_data["billing_cycle"] == "annual"

    # 2. Retrieve Subscription Details
    r_sub = client.get("/api/v1/saas/subscription", headers=headers)
    assert r_sub.status_code == 200
    details = r_sub.get_json()
    assert details["plan"]["tier_code"] == "growth"
    assert details["subscription"] is not None
    assert details["subscription"]["billing_cycle"] == "annual"


def test_03_feature_gate_entitlements(app):
    """Verifies SaaSEntitlementService feature gates against tenant plan entitlements."""
    with app.app_context():
        with db.get_db() as s:
            # Seed and set tenant to starter plan
            SaaSEntitlementService.create_or_update_subscription(
                session=s,
                tenant_id=DEFAULT_TENANT_ID,
                tier_code="starter",
                billing_cycle="monthly",
            )
            s.commit()

            # Starter has pos_billing
            assert SaaSEntitlementService.is_feature_enabled(s, DEFAULT_TENANT_ID, "pos_billing") is True
            # Starter does NOT have central_kitchen
            assert SaaSEntitlementService.is_feature_enabled(s, DEFAULT_TENANT_ID, "central_kitchen") is False

            # require_feature raises FeatureNotEntitledError
            with pytest.raises(FeatureNotEntitledError):
                SaaSEntitlementService.require_feature(s, DEFAULT_TENANT_ID, "central_kitchen")

            # Upgrade to enterprise
            SaaSEntitlementService.create_or_update_subscription(
                session=s,
                tenant_id=DEFAULT_TENANT_ID,
                tier_code="enterprise",
                billing_cycle="annual",
            )
            s.commit()

            # Enterprise now has central_kitchen
            assert SaaSEntitlementService.is_feature_enabled(s, DEFAULT_TENANT_ID, "central_kitchen") is True
            # Should not raise
            SaaSEntitlementService.require_feature(s, DEFAULT_TENANT_ID, "central_kitchen")


def test_04_quota_enforcement(app):
    """Verifies quota limits enforcement (orders, outlets, staff)."""
    with app.app_context():
        with db.get_db() as s:
            # Set to starter (max_outlets = 1, max_monthly_orders = 1500)
            SaaSEntitlementService.create_or_update_subscription(
                session=s,
                tenant_id=DEFAULT_TENANT_ID,
                tier_code="starter",
            )
            s.commit()

            # Orders quota check within limits
            assert SaaSEntitlementService.check_quota(s, DEFAULT_TENANT_ID, "orders", count_to_add=10) is True

            # Breaching orders quota must raise PlanQuotaExceededError
            with pytest.raises(PlanQuotaExceededError) as exc_info:
                SaaSEntitlementService.check_quota(s, DEFAULT_TENANT_ID, "orders", count_to_add=10000)
            assert "limit" in str(exc_info.value).lower()

            # Outlets quota: 1 is allowed, 100 exceeds starter limit of 1
            with pytest.raises(PlanQuotaExceededError):
                SaaSEntitlementService.check_quota(s, DEFAULT_TENANT_ID, "outlets", count_to_add=10)


def test_05_usage_metering_and_usage_endpoint(client, app):
    """Verifies usage meter recording and GET /api/v1/saas/subscription/usage."""
    headers = _auth_headers(client, app)

    # 1. Record usage via service
    with app.app_context():
        with db.get_db() as s:
            SaaSEntitlementService.record_usage(s, DEFAULT_TENANT_ID, "orders_count", quantity=42)
            s.commit()

    # 2. Check usage endpoint
    resp = client.get("/api/v1/saas/subscription/usage", headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert "usage" in data
    assert data["usage"]["orders"]["used"] >= 42
    assert "percent" in data["usage"]["orders"]
    assert "outlets" in data["usage"]
    assert "staff" in data["usage"]


def test_06_feature_flag_override(client, app):
    """Verifies tenant-specific feature flag overrides take precedence over plan."""
    headers = _auth_headers(client, app)

    # 1. Downgrade to starter
    client.post("/api/v1/saas/subscription", json={"tier_code": "starter"}, headers=headers)

    # By default, starter does not have jaya_ai_briefings
    with app.app_context():
        with db.get_db() as s:
            assert SaaSEntitlementService.is_feature_enabled(s, DEFAULT_TENANT_ID, "jaya_ai_briefings") is False

    # 2. Set tenant override via API
    r_flag = client.post("/api/v1/saas/feature-flags", json={
        "flag_key": "jaya_ai_briefings",
        "is_enabled": True
    }, headers=headers)
    assert r_flag.status_code == 200

    # 3. Verify override is active
    with app.app_context():
        with db.get_db() as s:
            assert SaaSEntitlementService.is_feature_enabled(s, DEFAULT_TENANT_ID, "jaya_ai_briefings") is True

    # 4. Check list feature flags endpoint
    r_list = client.get("/api/v1/saas/feature-flags", headers=headers)
    assert r_list.status_code == 200
    flags = r_list.get_json()["feature_flags"]
    ai_flag = next((f for f in flags if f["flag_key"] == "jaya_ai_briefings"), None)
    assert ai_flag is not None
    assert ai_flag["is_enabled"] is True
    assert ai_flag["source"] == "tenant_override"


def test_07_subscription_cancellation(client, app):
    """Verifies setting cancel_at_period_end on active subscription."""
    headers = _auth_headers(client, app)
    # Ensure active subscription
    client.post("/api/v1/saas/subscription", json={"tier_code": "growth"}, headers=headers)

    r_cancel = client.post("/api/v1/saas/subscription/cancel", headers=headers)
    assert r_cancel.status_code == 200
    data = r_cancel.get_json()
    assert data["subscription"]["cancel_at_period_end"] is True

    # Check via subscription query
    r_sub = client.get("/api/v1/saas/subscription", headers=headers)
    assert r_sub.status_code == 200
    assert r_sub.get_json()["subscription"]["cancel_at_period_end"] is True
