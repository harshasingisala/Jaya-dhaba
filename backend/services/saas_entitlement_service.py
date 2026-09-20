"""
SaaS Entitlement, Subscription Lifecycle & Usage Metering Service.
Enforces plan quotas, feature flags, and multi-tenant tier limits.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from models import (
    SaaSSubscriptionPlan,
    TenantSubscription,
    TenantUsageMeter,
    FeatureFlag,
    Outlet,
    User,
)
from request_context import DEFAULT_TENANT_ID

logger = logging.getLogger(__name__)


class PlanQuotaExceededError(Exception):
    """Raised when an operation breaches a tenant's subscription plan quota."""
    status_code = 402  # Payment Required

    def __init__(self, message: str = "Plan quota exceeded. Upgrade subscription to proceed."):
        super().__init__(message)
        self.message = message


class FeatureNotEntitledError(Exception):
    """Raised when a tenant attempts to use a feature not included in their subscription."""
    status_code = 403  # Forbidden

    def __init__(self, feature_key: str):
        message = f"Feature '{feature_key}' is not available on your current plan."
        super().__init__(message)
        self.feature_key = feature_key
        self.message = message


class SaaSEntitlementService:
    """Production service managing SaaS subscriptions, feature gates, and usage counters."""

    @staticmethod
    def seed_default_plans(session: Session) -> None:
        """Seeds default subscription plans if not present."""
        from decimal import Decimal
        plans_data = [
            {
                "tier_code": "starter",
                "name": "Starter Plan",
                "price_monthly": Decimal("2499.00"),
                "price_annual": Decimal("24990.00"),
                "max_outlets": 1,
                "max_tables_per_outlet": 25,
                "max_staff_accounts": 10,
                "max_monthly_orders": 1500,
                "included_features": [
                    "pos_billing", "thermal_printing", "qr_ordering", 
                    "basic_reports", "inventory_basics"
                ],
            },
            {
                "tier_code": "growth",
                "name": "Growth Plan",
                "price_monthly": Decimal("6999.00"),
                "price_annual": Decimal("69990.00"),
                "max_outlets": 5,
                "max_tables_per_outlet": 100,
                "max_staff_accounts": 50,
                "max_monthly_orders": 25000,
                "included_features": [
                    "pos_billing", "thermal_printing", "qr_ordering", 
                    "basic_reports", "inventory_basics", "omnichannel_sync",
                    "recipe_cogs", "kds_multistation", "expediter_bump_bar",
                    "loyalty_crm"
                ],
            },
            {
                "tier_code": "enterprise",
                "name": "Enterprise Plan",
                "price_monthly": Decimal("19999.00"),
                "price_annual": Decimal("199990.00"),
                "max_outlets": 999,
                "max_tables_per_outlet": 999,
                "max_staff_accounts": 999,
                "max_monthly_orders": 999999,
                "included_features": [
                    "pos_billing", "thermal_printing", "qr_ordering", 
                    "basic_reports", "inventory_basics", "omnichannel_sync",
                    "recipe_cogs", "kds_multistation", "expediter_bump_bar",
                    "loyalty_crm", "developer_api", "central_kitchen",
                    "inter_outlet_transfers", "franchise_royalty",
                    "white_label", "jaya_ai_briefings", "fraud_detection_ai"
                ],
            },
        ]
        for p in plans_data:
            existing = session.execute(
                select(SaaSSubscriptionPlan).where(
                    func.lower(SaaSSubscriptionPlan.tier_code) == p["tier_code"].lower()
                )
            ).scalars().first()
            if not existing:
                plan = SaaSSubscriptionPlan(
                    id=uuid.uuid4(),
                    tier_code=p["tier_code"].lower(),
                    name=p["name"],
                    price_monthly=p["price_monthly"],
                    price_annual=p["price_annual"],
                    max_outlets=p["max_outlets"],
                    max_staff_accounts=p["max_staff_accounts"],
                    max_monthly_orders=p["max_monthly_orders"],
                    features=p["included_features"],
                    is_active=True,
                )
                session.add(plan)
        session.flush()

    @staticmethod
    def get_tenant_plan(session: Session, tenant_id: uuid.UUID) -> Optional[SaaSSubscriptionPlan]:
        """Retrieves the active plan for a tenant."""
        sub = session.execute(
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

        if sub:
            if sub.plan:
                return sub.plan
            if sub.plan_id:
                p = session.get(SaaSSubscriptionPlan, sub.plan_id)
                if p:
                    return p

        # Fallback to STARTER default plan
        starter = session.execute(
            select(SaaSSubscriptionPlan).where(
                func.lower(SaaSSubscriptionPlan.tier_code) == "starter"
            )
        ).scalars().first()
        if not starter:
            SaaSEntitlementService.seed_default_plans(session)
            starter = session.execute(
                select(SaaSSubscriptionPlan).where(
                    func.lower(SaaSSubscriptionPlan.tier_code) == "starter"
                )
            ).scalars().first()
        return starter

    @staticmethod
    def is_feature_enabled(session: Session, tenant_id: uuid.UUID, feature_key: str) -> bool:
        """
        Checks if a feature is enabled via:
        1. Tenant-specific feature flag override.
        2. Global feature flag override.
        3. Subscription plan feature list.
        """
        # 1. Check direct tenant feature flag
        tenant_flag = session.execute(
            select(FeatureFlag).where(
                and_(
                    FeatureFlag.tenant_id == tenant_id,
                    FeatureFlag.flag_key == feature_key,
                )
            )
        ).scalars().first()
        if tenant_flag is not None:
            return tenant_flag.is_enabled

        # 2. Check global feature flag
        global_flag = session.execute(
            select(FeatureFlag).where(
                and_(
                    FeatureFlag.tenant_id.is_(None),
                    FeatureFlag.flag_key == feature_key,
                )
            )
        ).scalars().first()
        if global_flag is not None and not global_flag.is_enabled:
            return False

        # 3. Check subscription plan entitlements
        plan = SaaSEntitlementService.get_tenant_plan(session, tenant_id)
        if plan and plan.features:
            return feature_key in plan.features

        return False

    @staticmethod
    def require_feature(session: Session, tenant_id: uuid.UUID, feature_key: str):
        """Raises FeatureNotEntitledError if feature is not enabled."""
        if not SaaSEntitlementService.is_feature_enabled(session, tenant_id, feature_key):
            raise FeatureNotEntitledError(feature_key)

    @staticmethod
    def record_usage(session: Session, tenant_id: uuid.UUID, metric_name: str, quantity: int = 1) -> int:
        """Increments a tenant's monthly usage counter."""
        period_month = datetime.now(timezone.utc).strftime("%Y-%m")

        meter = session.execute(
            select(TenantUsageMeter).where(
                and_(
                    TenantUsageMeter.tenant_id == tenant_id,
                    TenantUsageMeter.metric_name == metric_name,
                    TenantUsageMeter.period_month == period_month,
                )
            )
        ).scalars().first()

        if not meter:
            meter = TenantUsageMeter(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                metric_name=metric_name,
                period_month=period_month,
                quantity=quantity,
            )
            session.add(meter)
        else:
            meter.quantity += quantity

        session.flush()
        return meter.quantity

    @staticmethod
    def check_quota(session: Session, tenant_id: uuid.UUID, metric_name: str, count_to_add: int = 1) -> bool:
        """
        Validates if adding `count_to_add` exceeds the tenant's plan quota.
        Throws PlanQuotaExceededError if limit breached.
        """
        plan = SaaSEntitlementService.get_tenant_plan(session, tenant_id)
        if not plan:
            return True

        period_month = datetime.now(timezone.utc).strftime("%Y-%m")

        if metric_name == "orders":
            current_qty = session.execute(
                select(TenantUsageMeter.quantity).where(
                    and_(
                        TenantUsageMeter.tenant_id == tenant_id,
                        TenantUsageMeter.metric_name == "orders_count",
                        TenantUsageMeter.period_month == period_month,
                    )
                )
            ).scalar_one_or_none() or 0

            if current_qty + count_to_add > plan.max_monthly_orders:
                raise PlanQuotaExceededError(
                    f"Monthly order limit of {plan.max_monthly_orders} reached on {plan.name} plan."
                )

        elif metric_name == "outlets":
            active_outlets = session.execute(
                select(func.count(Outlet.id)).where(
                    and_(Outlet.tenant_id == tenant_id, Outlet.status == "active")
                )
            ).scalar_one() or 0

            if active_outlets + count_to_add > plan.max_outlets:
                raise PlanQuotaExceededError(
                    f"Max outlets limit of {plan.max_outlets} reached on {plan.name} plan."
                )

        elif metric_name == "staff":
            active_staff = session.execute(
                select(func.count(User.id)).where(
                    and_(User.tenant_id == tenant_id, User.deleted_at.is_(None))
                )
            ).scalar_one() or 0

            if active_staff + count_to_add > plan.max_staff_accounts:
                raise PlanQuotaExceededError(
                    f"Staff account limit of {plan.max_staff_accounts} reached on {plan.name} plan."
                )

        return True

    @staticmethod
    def create_or_update_subscription(
        session: Session,
        tenant_id: uuid.UUID,
        tier_code: str,
        billing_cycle: str = "monthly",
        trial_days: int = 0,
    ) -> TenantSubscription:
        """Creates or upgrades a tenant's subscription to a target tier."""
        norm_code = tier_code.lower().strip()
        plan = session.execute(
            select(SaaSSubscriptionPlan).where(
                func.lower(SaaSSubscriptionPlan.tier_code) == norm_code
            )
        ).scalars().first()
        if not plan:
            SaaSEntitlementService.seed_default_plans(session)
            plan = session.execute(
                select(SaaSSubscriptionPlan).where(
                    func.lower(SaaSSubscriptionPlan.tier_code) == norm_code
                )
            ).scalars().first()
        if not plan:
            raise ValueError(f"Unknown subscription plan tier: {tier_code}")

        now = datetime.now(timezone.utc)
        trial_end = now + timedelta(days=trial_days) if trial_days > 0 else None
        period_days = 365 if billing_cycle == "annual" else 30
        period_end = (trial_end or now) + timedelta(days=period_days)

        # Look for existing active subscription
        sub = session.execute(
            select(TenantSubscription).where(
                and_(
                    TenantSubscription.tenant_id == tenant_id,
                    TenantSubscription.status.in_(["active", "trialing"]),
                )
            ).execution_options(skip_tenant_isolation=True)
        ).scalars().first()

        if sub:
            sub.plan_id = plan.id
            sub.plan = plan
            sub.billing_cycle = billing_cycle
            sub.current_period_end = period_end
            sub.status = "trialing" if trial_end and trial_end > now else "active"
        else:
            sub = TenantSubscription(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                plan_id=plan.id,
                plan=plan,
                status="trialing" if trial_end and trial_end > now else "active",
                billing_cycle=billing_cycle,
                current_period_start=now,
                current_period_end=period_end,
                trial_end=trial_end,
            )
            session.add(sub)

        session.flush()
        return sub
