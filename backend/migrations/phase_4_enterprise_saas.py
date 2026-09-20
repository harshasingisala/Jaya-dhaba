import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta

os.environ.setdefault("APP_ENV", "development")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from sqlalchemy import text
import db
from models import (
    Base,
    SaaSSubscriptionPlan,
    TenantSubscription,
    TenantUsageMeter,
    FeatureFlag,
    CentralKitchenFacility,
    CentralKitchenBatch,
    InterOutletTransfer,
    InterOutletTransferItem,
    FranchiseAgreement,
    FranchiseRoyaltyLedger,
    EmployeeProfile,
    ShiftRoster,
    AttendanceRecord,
    TipsDistributionLedger,
    PayrollRun,
    PayrollEmployeeItem,
    WhiteLabelConfig,
    CustomDomainMapping,
    TenantApiKey,
    DeveloperWebhookSubscription,
    DeveloperWebhookDelivery,
    PrinterStationMapping,
    DevicePairingCode,
    FraudIncident,
    AIGovernanceMetric,
)

logger = logging.getLogger("Phase4Migration")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

DEFAULT_PLANS = [
    {
        "id": uuid.UUID("11111111-1111-1111-1111-111111111111"),
        "name": "STARTER",
        "tier_code": "starter",
        "price_monthly": 2999.00,
        "price_annual": 29990.00,
        "max_outlets": 1,
        "max_monthly_orders": 1500,
        "max_staff_accounts": 5,
        "features": ["pos", "basic_inventory", "table_qr", "basic_reports"],
    },
    {
        "id": uuid.UUID("22222222-2222-2222-2222-222222222222"),
        "name": "GROWTH",
        "tier_code": "growth",
        "price_monthly": 6999.00,
        "price_annual": 69990.00,
        "max_outlets": 3,
        "max_monthly_orders": 8000,
        "max_staff_accounts": 20,
        "features": ["pos", "advanced_inventory", "recipe_cogs", "multi_station_kds", "omnichannel_sync", "crm_loyalty", "ai_forecasting"],
    },
    {
        "id": uuid.UUID("33333333-3333-3333-3333-333333333333"),
        "name": "ENTERPRISE",
        "tier_code": "enterprise",
        "price_monthly": 14999.00,
        "price_annual": 149990.00,
        "max_outlets": 25,
        "max_monthly_orders": 50000,
        "max_staff_accounts": 100,
        "features": ["pos", "central_kitchen", "inter_outlet_transfers", "franchise_management", "workforce_payroll", "developer_api", "white_label", "custom_domains", "fraud_detection", "ai_governance"],
    },
]


def run_phase_4_migration(db_url=None):
    """Executes the DDL statements and seeds SaaS plans."""
    logger.info("Executing Phase 4 Enterprise SaaS Migration...")

    if db_url:
        db.configure(db_url)
    elif not db.engine:
        db_url = os.getenv("DATABASE_URL") or "sqlite:///restaurant.db"
        db.configure(db_url)
    engine = db.engine

    # 1. Create all Phase 4 tables idempotently
    Base.metadata.create_all(bind=engine)
    logger.info("Phase 4 schema tables verified/created via Base.metadata.create_all.")

    # 2. Seed Default SaaS Plans if missing
    with engine.begin() as conn:
        for plan in DEFAULT_PLANS:
            existing = conn.execute(
                text("SELECT id FROM saas_subscription_plans WHERE tier_code = :tc"),
                {"tc": plan["tier_code"]},
            ).fetchone()
            if not existing:
                conn.execute(
                    text("""
                        INSERT INTO saas_subscription_plans (
                            id, name, tier_code, price_monthly, price_annual,
                            max_outlets, max_monthly_orders, max_staff_accounts,
                            features, is_active, created_at
                        ) VALUES (
                            :id, :name, :tier_code, :price_monthly, :price_annual,
                            :max_outlets, :max_monthly_orders, :max_staff_accounts,
                            :features, 1, :created_at
                        )
                    """),
                    {
                        "id": str(plan["id"]),
                        "name": plan["name"],
                        "tier_code": plan["tier_code"],
                        "price_monthly": plan["price_monthly"],
                        "price_annual": plan["price_annual"],
                        "max_outlets": plan["max_outlets"],
                        "max_monthly_orders": plan["max_monthly_orders"],
                        "max_staff_accounts": plan["max_staff_accounts"],
                        "features": json.dumps(plan["features"]),
                        "created_at": datetime.now(timezone.utc),
                    },
                )
    logger.info("Phase 4 Enterprise SaaS Migration completed successfully!")


if __name__ == "__main__":
    run_phase_4_migration()
    print("Phase 4 migration executed cleanly!")

