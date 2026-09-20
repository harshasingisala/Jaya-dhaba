"""
Phase 3D Migration -- Omnichannel Aggregators, Advanced Kitchen OS & JayaAI Layer
Idempotent: safe to run multiple times. Zero-downtime: no DROP/ALTER on existing tables.
Seeds standard channels and standard kitchen stations if missing.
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

from sqlalchemy import text, select
import db
from models import (
    Base,
    OmnichannelChannel,
    AggregatorOrder,
    WebhookEventLog,
    ChannelMenuOverride,
    MenuSyncLog,
    AggregatorSettlement,
    AggregatorOrderReconciliation,
    KitchenStation,
    ItemPrepSLA,
    KitchenStationTicket,
    DeliveryZone,
    CustomerAddress,
    RiderAssignment,
    AIActionAuditLog,
    AIDemandForecast,
    AIMenuEngineeringSnapshot,
    AICustomerChurnRisk,
    AIMarketBasketRule,
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Phase3DMigration")


def run_migration(db_url=None):
    logger.info("Starting Phase 3D Migration: Omnichannel + Advanced Kitchen + JayaAI...")

    if db_url:
        db.configure(db_url)
    elif not db.engine:
        db_url = os.getenv("DATABASE_URL") or "sqlite:///restaurant.db"
        db.configure(db_url)
    engine = db.engine

    # Ensure all tables are created
    Base.metadata.create_all(bind=engine)
    logger.info("Phase 3D schema tables verified/created.")

    with engine.begin() as conn:
        is_sqlite = engine.dialect.name == "sqlite"

        # Safe column additions on kitchen_stations if existing
        if is_sqlite:
            _add_col_if_missing(conn, "kitchen_stations", "station_type", "VARCHAR(30) DEFAULT 'COOK'")
            _add_col_if_missing(conn, "kitchen_stations", "printer_ip", "VARCHAR(50)")
            _add_col_if_missing(conn, "kitchen_stations", "assigned_categories", "JSON")

            # Indexes
            _idx(conn, "ix_omnichannel_tenant_outlet_channel", "omnichannel_channels", ["tenant_id", "outlet_id", "channel_code"], unique=True)
            _idx(conn, "ix_aggregator_orders_tenant_chan_ext", "aggregator_orders", ["tenant_id", "channel", "external_order_id"], unique=True)
            _idx(conn, "ix_webhook_event_logs_idempotency", "webhook_event_logs", ["idempotency_key"], unique=True)
            _idx(conn, "ix_channel_menu_override_unique", "channel_menu_overrides", ["tenant_id", "outlet_id", "channel_code", "menu_item_id"], unique=True)
            _idx(conn, "ix_item_prep_slas_tenant_outlet_item", "item_prep_slas", ["tenant_id", "outlet_id", "menu_item_id"], unique=True)
            _idx(conn, "ix_ai_action_audit_logs_action_id", "ai_action_audit_logs", ["action_id"], unique=True)
            _idx(conn, "ix_ai_demand_forecasts_date_type", "ai_demand_forecasts", ["forecast_date", "forecast_type"])
            _idx(conn, "ix_ai_menu_eng_date_item", "ai_menu_engineering_snapshots", ["snapshot_date", "menu_item_id"])
            _idx(conn, "ix_ai_churn_customer", "ai_customer_churn_risks", ["customer_id"])

    # Seed default channels and kitchen stations
    with db.get_db() as session:
        _seed_default_channels(session)
        _seed_default_stations(session)
        _seed_default_delivery_zones(session)
        session.commit()

    logger.info("Phase 3D Migration complete.")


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


def _seed_default_channels(session):
    channels = [
        {"code": "ZOMATO", "name": "Zomato Online", "markup": Decimal("15.00")},
        {"code": "SWIGGY", "name": "Swiggy Online", "markup": Decimal("18.00")},
        {"code": "DOTPE", "name": "DotPe / Magicpin", "markup": Decimal("10.00")},
        {"code": "DIRECT_WEB", "name": "Direct Web Store", "markup": Decimal("0.00")},
        {"code": "WHATSAPP", "name": "WhatsApp Commerce", "markup": Decimal("0.00")},
    ]

    for c in channels:
        existing = session.execute(
            select(OmnichannelChannel).filter_by(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                channel_code=c["code"]
            )
        ).scalar_one_or_none()
        if not existing:
            ch = OmnichannelChannel(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                channel_code=c["code"],
                display_name=c["name"],
                is_enabled=True,
                markup_percent=c["markup"],
                config={"auto_accept": True, "prep_time_minutes": 25}
            )
            session.add(ch)
            logger.info(f"Seeded channel: {c['code']}")


def _seed_default_stations(session):
    stations = [
        {"name": "Tandoor Station", "code": "TANDOOR", "type": "COOK", "order": 1, "cats": ["Tandoor", "Kebabs", "Roti", "Naan"]},
        {"name": "Wok & Chinese Station", "code": "WOK", "type": "COOK", "order": 2, "cats": ["Noodles Veg", "Noodles Non Veg", "Starters", "Indo-Chinese"]},
        {"name": "Biryani & Rice Station", "code": "BIRYANI", "type": "COOK", "order": 3, "cats": ["Biryani", "Fried Rice Veg", "Fried Rice Non Veg"]},
        {"name": "Curry & Gravy Station", "code": "CURRY", "type": "COOK", "order": 4, "cats": ["Veg Curries", "Non Veg Curries", "Mutton Curries", "Dal"]},
        {"name": "Bar & Beverage Station", "code": "BAR", "type": "BAR", "order": 5, "cats": ["Beverages", "Ice Creams", "Desserts"]},
        {"name": "Expediter & Assembly Station", "code": "EXPEDITER", "type": "EXPEDITER", "order": 6, "cats": []},
    ]

    for s in stations:
        existing = session.execute(
            select(KitchenStation).filter_by(code=s["code"])
        ).scalar_one_or_none()
        if not existing:
            st = KitchenStation(
                tenant_id=DEFAULT_TENANT_ID,
                outlet_id=DEFAULT_OUTLET_ID,
                name=s["name"],
                code=s["code"],
                station_type=s["type"],
                display_order=s["order"],
                active=True,
                assigned_categories=s["cats"]
            )
            session.add(st)
            logger.info(f"Seeded kitchen station: {s['code']}")


def _seed_default_delivery_zones(session):
    existing = session.execute(
        select(DeliveryZone).filter_by(
            tenant_id=DEFAULT_TENANT_ID,
            outlet_id=DEFAULT_OUTLET_ID,
            name="Standard Hyderabad Radius"
        )
    ).scalar_one_or_none()
    if not existing:
        zone = DeliveryZone(
            tenant_id=DEFAULT_TENANT_ID,
            outlet_id=DEFAULT_OUTLET_ID,
            name="Standard Hyderabad Radius",
            max_radius_km=Decimal("12.00"),
            min_order_amount=Decimal("199.00"),
            base_delivery_fee=Decimal("35.00"),
            per_km_fee=Decimal("5.00"),
            free_delivery_threshold=Decimal("799.00"),
            estimated_minutes=35,
            is_active=True
        )
        session.add(zone)
        logger.info("Seeded default delivery zone")


if __name__ == "__main__":
    run_migration()
