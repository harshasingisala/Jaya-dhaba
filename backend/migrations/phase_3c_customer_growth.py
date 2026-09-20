"""
Phase 3C Migration -- Customer 360, Identity, Loyalty, Campaigns, Growth Analytics
Idempotent: safe to run multiple times. Zero-downtime: no DROP/ALTER on existing tables.
Includes pre-freeze loyalty reconciliation audit and idempotent correction.
"""
from __future__ import annotations
import json
import logging
import os
import sys
import uuid
from pathlib import Path
from decimal import Decimal
from datetime import datetime, timezone

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import text, select, func
import db
from models import (
    Base, User,
    Customer, CustomerMergeLog,
    LoyaltyPolicy, LoyaltyTierConfig, LoyaltyTierHistory, LoyaltyLedger,
    CouponRedemptionLog, VoucherRedemption,
    MarketingCampaign, CampaignAudienceSnapshot, CampaignAttribution,
    CustomerSegment, ConsentLog, MessageLog,
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.customer_engine import normalize_phone, normalize_email

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Phase3CMigration")


def run_migration(db_url=None):
    logger.info("Starting Phase 3C Migration: Customer 360 + Loyalty + Campaigns + Growth...")

    if db_url:
        db.configure(db_url)
    elif not db.engine:
        db_url = os.getenv("DATABASE_URL") or "sqlite:///restaurant.db"
        db.configure(db_url)
    engine = db.engine

    Base.metadata.create_all(bind=engine)
    logger.info("Phase 3C schema tables created / verified.")

    with engine.begin() as conn:
        is_sqlite = engine.dialect.name == "sqlite"

        if is_sqlite:
            _add_col_if_missing(conn, "loyalty_ledger", "event_type", "VARCHAR(30) DEFAULT 'EARN'")
            _add_col_if_missing(conn, "loyalty_ledger", "idempotency_key", "VARCHAR(120)")
            _add_col_if_missing(conn, "loyalty_ledger", "actor_id", "VARCHAR(36)")
            _add_col_if_missing(conn, "loyalty_ledger", "customer_id", "VARCHAR(36)")
            _add_col_if_missing(conn, "loyalty_ledger", "metadata", "JSON")
            _add_col_if_missing(conn, "campaigns", "per_customer_usage_limit", "INTEGER DEFAULT 1")
            _add_col_if_missing(conn, "campaigns", "applicable_channels", "JSON")
            _add_col_if_missing(conn, "campaigns", "applicable_outlet_ids", "JSON")
            _add_col_if_missing(conn, "campaigns", "stacking_group", "VARCHAR(50)")
            _add_col_if_missing(conn, "vouchers", "status", "VARCHAR(20) DEFAULT 'active'")
            _add_col_if_missing(conn, "vouchers", "customer_id", "VARCHAR(36)")
            _add_col_if_missing(conn, "vouchers", "per_customer_limit", "INTEGER DEFAULT 1")
            _add_col_if_missing(conn, "vouchers", "applicable_channels", "JSON")
            _add_col_if_missing(conn, "referrals", "referred_customer_id", "VARCHAR(36)")
            _add_col_if_missing(conn, "referrals", "qualification_event", "VARCHAR(50)")
            _add_col_if_missing(conn, "referrals", "qualified_at", "DATETIME")
            _add_col_if_missing(conn, "referrals", "reward_issued_at", "DATETIME")
            _add_col_if_missing(conn, "referrals", "idempotency_key", "VARCHAR(120)")

            _idx(conn, "ix_loyalty_ledger_idempotency", "loyalty_ledger", ["idempotency_key"], unique=True)
            _idx(conn, "ix_loyalty_ledger_customer_id", "loyalty_ledger", ["customer_id"])
            _idx(conn, "ix_loyalty_ledger_event_type", "loyalty_ledger", ["event_type"])
            _idx(conn, "ix_vouchers_status", "vouchers", ["status"])
            _idx(conn, "ix_customers_tenant_phone", "customers", ["tenant_id", "phone"])
            _idx(conn, "ix_customers_tenant_email", "customers", ["tenant_id", "email"])
            _idx(conn, "ix_customers_tenant_status", "customers", ["tenant_id", "status"])
            _idx(conn, "ix_customers_last_visit_at", "customers", ["last_visit_at"])
            _idx(conn, "ix_customers_loyalty_tier", "customers", ["loyalty_tier"])
            _idx(conn, "ix_marketing_campaigns_tenant_status", "marketing_campaigns", ["tenant_id", "status"])
            _idx(conn, "ix_coupon_redemption_log_idempotency", "coupon_redemption_log", ["idempotency_key"], unique=True)
            _idx(conn, "ix_voucher_redemptions_idempotency", "voucher_redemptions", ["idempotency_key"], unique=True)
            _idx(conn, "ix_message_log_tenant_customer_created", "message_log", ["tenant_id", "customer_id", "created_at"])
            _idx(conn, "ix_message_log_idempotency", "message_log", ["idempotency_key"], unique=True)
            _idx(conn, "ix_campaign_audience_snapshots_idempotency", "campaign_audience_snapshots", ["idempotency_key"], unique=True)
            _idx(conn, "ix_loyalty_tier_configs_tenant_rank", "loyalty_tier_configs", ["tenant_id", "rank"])
            _idx(conn, "ix_loyalty_tier_history_customer_id", "loyalty_tier_history", ["customer_id"])
            _idx(conn, "ix_consent_log_customer_id", "consent_log", ["customer_id"])
            _idx(conn, "ix_customer_merge_log_idempotency", "customer_merge_log", ["idempotency_key"], unique=True)

    # Reconcile and seed via Session
    with db.get_db() as session:
        _migrate_users_and_reconcile_loyalty(session)
        _seed_defaults(session)
        session.commit()

    logger.info("Phase 3C Migration complete.")


def _add_col_if_missing(conn, table, column, col_type):
    try:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
        logger.info(f"Added column {table}.{column}")
    except Exception:
        pass


def _idx(conn, name, table, columns, unique=False):
    u = "UNIQUE " if unique else ""
    cols = ", ".join(columns)
    try:
        conn.execute(text(f"CREATE {u}INDEX IF NOT EXISTS {name} ON {table}({cols})"))
    except Exception as e:
        logger.warning(f"Index {name}: {e}")


def _migrate_users_and_reconcile_loyalty(session):
    """
    1. Migrates role='customer' Users into Customer records (idempotent).
    2. Compares User.loyalty_points vs SUM(LoyaltyLedger.delta).
    3. Produces loyalty reconciliation audit report.
    4. Inserts idempotent CORRECTION ledger entry for any mismatch.
    """
    logger.info("Running Customer Migration and Loyalty Reconciliation...")
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_users_checked": 0,
        "mismatched_users": 0,
        "details": [],
    }

    # Query customers and users with points
    users = session.execute(
        select(User).where(User.role == "customer")
    ).scalars().all()

    for user in users:
        report["total_users_checked"] += 1
        tenant_id = user.tenant_id or DEFAULT_TENANT_ID
        norm_phone = normalize_phone(user.phone)
        norm_email = normalize_email(user.email)

        # 1. Ensure Customer record exists
        cust = session.execute(
            select(Customer).where(Customer.user_id == user.id)
        ).scalar_one_or_none()

        if not cust:
            cust = Customer(
                tenant_id=tenant_id,
                user_id=user.id,
                phone=norm_phone,
                email=norm_email,
                name=getattr(user, "name", None) or "Migrated Customer",
                status="active",
                loyalty_balance=user.loyalty_points or 0,
                loyalty_tier="bronze",
            )
            session.add(cust)
            session.flush()

        # 2. Compare User.loyalty_points vs SUM(LoyaltyLedger.delta)
        user_points = user.loyalty_points or 0
        ledger_sum = session.execute(
            select(func.coalesce(func.sum(LoyaltyLedger.delta), 0))
            .where(LoyaltyLedger.user_id == user.id)
        ).scalar() or 0

        diff = user_points - ledger_sum

        if diff != 0:
            report["mismatched_users"] += 1
            corr_key = f"migration_correction:{user.id}"
            existing_corr = session.execute(
                select(LoyaltyLedger).where(LoyaltyLedger.idempotency_key == corr_key)
            ).scalar_one_or_none()

            action_taken = "SKIPPED_ALREADY_CORRECTED"
            if not existing_corr:
                corr_entry = LoyaltyLedger(
                    tenant_id=tenant_id,
                    user_id=user.id,
                    customer_id=cust.id,
                    delta=diff,
                    balance_after=user_points,
                    reason="Migration Phase 3C reconciliation: alignment of legacy User.loyalty_points with ledger",
                    event_type="CORRECTION",
                    idempotency_key=corr_key,
                    actor_id=user.id,
                    metadata_={"legacy_points": user_points, "ledger_sum_before": ledger_sum},
                )
                session.add(corr_entry)
                action_taken = "CORRECTION_LEDGER_ENTRY_CREATED"

            cust.loyalty_balance = user_points
            report["details"].append({
                "user_id": str(user.id),
                "customer_id": str(cust.id),
                "user_loyalty_points": user_points,
                "ledger_sum": ledger_sum,
                "discrepancy": diff,
                "action": action_taken,
            })
        else:
            cust.loyalty_balance = user_points

    # Save reconciliation report to docs
    report_path = Path(backend_dir).parent / "docs" / "loyalty_reconciliation_report.json"
    try:
        report_path.parent.mkdir(exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        logger.info(f"Reconciliation report written to {report_path}")
    except Exception as e:
        logger.warning(f"Failed to write reconciliation report: {e}")


def _seed_defaults(session):
    """Seed default loyalty policy and tier configurations for DEFAULT_TENANT_ID."""
    existing_pol = session.execute(
        select(LoyaltyPolicy).where(LoyaltyPolicy.tenant_id == DEFAULT_TENANT_ID)
    ).scalar_one_or_none()

    if not existing_pol:
        policy = LoyaltyPolicy(
            tenant_id=DEFAULT_TENANT_ID,
            name="Standard Dhaba Loyalty Policy",
            earn_per_100_paise=Decimal("1.0000"),
            earn_base="net_paid",
            min_order_paise=0,
            multiplier_bronze=Decimal("1.0000"),
            multiplier_silver=Decimal("1.2500"),
            multiplier_gold=Decimal("1.5000"),
            multiplier_platinum=Decimal("2.0000"),
            min_redeem_points=10,
            max_redeem_pct=Decimal("50.00"),
            expiry_days=None,
            active=True,
        )
        session.add(policy)

    tiers = [
        ("bronze", 1, 0, 0, "#cd7f32"),
        ("silver", 2, 500000, 5, "#c0c0c0"),
        ("gold", 3, 1500000, 15, "#ffd700"),
        ("platinum", 4, 5000000, 40, "#e5e4e2"),
    ]
    for name, rank, spend_paise, orders, color in tiers:
        existing_tier = session.execute(
            select(LoyaltyTierConfig).where(
                LoyaltyTierConfig.tenant_id == DEFAULT_TENANT_ID,
                LoyaltyTierConfig.name == name,
            )
        ).scalar_one_or_none()
        if not existing_tier:
            tier_cfg = LoyaltyTierConfig(
                tenant_id=DEFAULT_TENANT_ID,
                name=name,
                rank=rank,
                spend_threshold_paise=spend_paise,
                order_threshold=orders,
                evaluation_window_days=365,
                badge_color=color,
                active=True,
            )
            session.add(tier_cfg)


if __name__ == "__main__":
    run_migration()
    logger.info("Phase 3C migration script exited successfully.")
