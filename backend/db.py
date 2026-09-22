import logging
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import Session, sessionmaker, scoped_session
from sqlalchemy.pool import QueuePool

from models import (
    Base, User, MenuCategory, RestaurantTable, MenuItem, Floor, Section,
    KitchenStation, KOT, KOTItem, ItemPortion, ModifierGroup, ModifierOption,
    MenuItemModifierGroup, ChannelPricing, OutletPricingOverride, OrderItemModifier, OutboxEvent,
    OrderSplit, OrderSplitItem, OrderRefund,
    Supplier, RawMaterial, UnitConversion, StockBatch, StockLedgerEntry,
    Recipe, RecipeItem, OrderCogsSnapshot, OrderCogsItemSnapshot,
    PurchaseOrder, PurchaseOrderItem, GoodsReceipt, GoodsReceiptItem,
    StockCountSession, StockCountItem, WastageRecord,
    # Phase 3C — Customer 360, Loyalty, Campaigns, Growth
    Customer, CustomerMergeLog,
    LoyaltyPolicy, LoyaltyTierConfig, LoyaltyTierHistory,
    CouponRedemptionLog, VoucherRedemption,
    MarketingCampaign, CampaignAudienceSnapshot, CampaignAttribution,
    CustomerSegment, ConsentLog, MessageLog,
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_GROUP_ID, DEFAULT_BRAND_ID, DEFAULT_OUTLET_ID
from isolation import register_tenant_isolation_hooks
from utils.encryption import Encryptor
from utils.crypto import hash_password

logger = logging.getLogger(__name__)

# Constants for status/roles
ORDER_STATUSES = ("pending", "confirmed", "preparing", "ready", "served", "cancelled")
PAYMENT_STATUSES = ("pending", "completed", "failed", "refunded")
RESERVATION_STATUSES = ("pending", "confirmed", "cancelled")
ROLES = ("customer", "staff", "manager", "owner")
SERVICE_TYPES = ("dine_in", "pickup", "delivery")

# Encryption setup
ENCRYPTION_KEY = os.getenv("DB_ENCRYPTION_KEY", "development-encryption-key-32bytes!!")
encryptor = Encryptor(ENCRYPTION_KEY)

# Database Engine Setup
DATABASE_URL = os.getenv("DATABASE_URL") or (
    "sqlite:///restaurant.db" if os.getenv("FLASK_ENV") == "testing" else ""
)
engine = None
SessionLocal = None
db_session = None


def configure(database_url: str):
    global DATABASE_URL, engine, SessionLocal, db_session
    DATABASE_URL = database_url
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required; production must use Supabase Postgres")
    app_env = (os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "").lower()
    if app_env not in {"development", "dev", "local", "test", "testing"} and DATABASE_URL.startswith("sqlite"):
        raise RuntimeError("SQLite is forbidden outside tests; set DATABASE_URL to Supabase Postgres")
    if DATABASE_URL.startswith("postgresql"):
        postgres_pool_size = int(os.getenv("DB_POOL_SIZE", "10" if app_env == "production" else "20"))
        postgres_max_overflow = int(os.getenv("DB_MAX_OVERFLOW", "10" if app_env == "production" else "40"))
        
        connect_args = {}
        if app_env == "production" and os.getenv("DB_REQUIRE_SSL", "true").lower() == "true":
            connect_args["sslmode"] = "require"
            
        engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            pool_size=postgres_pool_size,
            max_overflow=postgres_max_overflow,
            pool_timeout=30,
            pool_recycle=1800,
            connect_args=connect_args,
        )
    else:
        engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            pool_size=1,
            max_overflow=0,
            pool_timeout=30,
            poolclass=QueuePool,
            connect_args={"check_same_thread": False, "timeout": 30},
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db_session = scoped_session(SessionLocal)
    register_tenant_isolation_hooks()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_user(conn, *, email: str, phone: str | None, password: str, role: str = "customer", tenant_id: str | None = None, outlet_id: str | None = None):
    user_id = uuid.uuid4().hex
    t_id = tenant_id or (DEFAULT_TENANT_ID.hex if engine and engine.dialect.name == "sqlite" else str(DEFAULT_TENANT_ID))
    o_id = outlet_id or (DEFAULT_OUTLET_ID.hex if engine and engine.dialect.name == "sqlite" else str(DEFAULT_OUTLET_ID))
    conn.execute(
        """
        INSERT INTO users (id, email, phone, password_hash, role, loyalty_points, mfa_enabled,
                           login_attempts, created_at, tenant_id, outlet_id)
        VALUES (?, ?, ?, ?, ?, 0, 0, 0, ?, ?, ?)
        """,
        (user_id, email, phone, hash_password(password), role, utc_now(), t_id, o_id),
    )
    return user_id


@contextmanager
def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(seed: bool = True):
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_compatibility()
    _ensure_table_qr_schema()
    _ensure_settings_schema()
    _ensure_order_lifecycle_schema()
    _ensure_pos_schema()
    _ensure_floor_and_kot_schema()
    _ensure_contact_submissions_schema()
    _ensure_saas_foundation_schema()
    _ensure_order_number_counter()
    _ensure_modifiers_and_pricing_schema()
    _ensure_omnichannel_and_ai_schema()
    if engine.dialect.name == "postgresql":
        return
    if seed:
        seed_db()

def _ensure_omnichannel_and_ai_schema():
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as conn:
        def _add_col(table, col, definition):
            try:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {definition}"))
            except Exception as e:
                if "duplicate column name" not in str(e).lower():
                    pass

        _add_col("orders", "channel", "VARCHAR(50) DEFAULT 'direct'")
        _add_col("orders", "channel_order_id", "VARCHAR(100)")
        _add_col("menu_categories", "routing_station", "VARCHAR(50) DEFAULT 'Main Kitchen'")
        _add_col("menu_items", "prep_time_seconds", "INTEGER DEFAULT 600")
        _add_col("kot_items", "station_id", "VARCHAR(50) DEFAULT 'Main Kitchen'")
        _add_col("kot_items", "target_completion_time", "TIMESTAMP WITH TIME ZONE")
        _add_col("customers", "churn_risk_score", "FLOAT DEFAULT 0.0")

def _ensure_saas_foundation_schema():
    with engine.begin() as conn:
        is_postgres = engine.dialect.name == "postgresql"
        t_id = str(DEFAULT_TENANT_ID) if is_postgres else DEFAULT_TENANT_ID.hex
        g_id = str(DEFAULT_GROUP_ID) if is_postgres else DEFAULT_GROUP_ID.hex
        b_id = str(DEFAULT_BRAND_ID) if is_postgres else DEFAULT_BRAND_ID.hex
        o_id = str(DEFAULT_OUTLET_ID) if is_postgres else DEFAULT_OUTLET_ID.hex

        # 1. Deterministic Hierarchy Bootstrap
        if is_postgres:
            conn.execute(text("""
                INSERT INTO tenants (id, name, subdomain, status, created_at)
                VALUES (:id, 'Jaya Dhaba', 'jayadhaba', 'active', NOW())
                ON CONFLICT (id) DO NOTHING
            """), {"id": t_id})
            conn.execute(text("""
                INSERT INTO restaurant_groups (id, tenant_id, name, created_at)
                VALUES (:id, :tenant_id, 'Jaya Dhaba Hospitality', NOW())
                ON CONFLICT (id) DO NOTHING
            """), {"id": g_id, "tenant_id": t_id})
            conn.execute(text("""
                INSERT INTO brands (id, tenant_id, group_id, name, created_at)
                VALUES (:id, :tenant_id, :group_id, 'Jaya Dhaba Heritage', NOW())
                ON CONFLICT (id) DO NOTHING
            """), {"id": b_id, "tenant_id": t_id, "group_id": g_id})
            conn.execute(text("""
                INSERT INTO outlets (id, tenant_id, group_id, brand_id, name, code, address, phone, status, created_at)
                VALUES (:id, :tenant_id, :group_id, :brand_id, 'East Marredpally Main', 'MAIN-01', 'East Marredpally, Secunderabad', '07386185823', 'active', NOW())
                ON CONFLICT (id) DO NOTHING
            """), {"id": o_id, "tenant_id": t_id, "group_id": g_id, "brand_id": b_id})
        else:
            conn.execute(text("""
                INSERT INTO tenants (id, name, subdomain, status, created_at)
                VALUES (:id, 'Jaya Dhaba', 'jayadhaba', 'active', CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO NOTHING
            """), {"id": t_id})
            conn.execute(text("""
                INSERT INTO restaurant_groups (id, tenant_id, name, created_at)
                VALUES (:id, :tenant_id, 'Jaya Dhaba Hospitality', CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO NOTHING
            """), {"id": g_id, "tenant_id": t_id})
            for col, dt in [("code", "VARCHAR(30) DEFAULT ''"), ("cuisine_type", "VARCHAR(80) DEFAULT ''"), ("packaging_guidelines", "TEXT DEFAULT ''"), ("status", "VARCHAR(20) DEFAULT 'active'")]:
                try:
                    conn.execute(text(f"ALTER TABLE brands ADD COLUMN {col} {dt}"))
                except Exception:
                    pass
            conn.execute(text("""
                INSERT INTO brands (id, tenant_id, group_id, name, code, created_at)
                VALUES (:id, :tenant_id, :group_id, 'Jaya Dhaba Heritage', 'JDH', CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO NOTHING
            """), {"id": b_id, "tenant_id": t_id, "group_id": g_id})
            conn.execute(text("""
                INSERT INTO outlets (id, tenant_id, group_id, brand_id, name, code, address, gstin, fssai_lic, phone, status, created_at)
                VALUES (:id, :tenant_id, :group_id, :brand_id, 'East Marredpally Main', 'MAIN-01', 'East Marredpally, Secunderabad', '36AAACJ1234F1Z5', '13621014000123', '07386185823', 'active', CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO NOTHING
            """), {"id": o_id, "tenant_id": t_id, "group_id": g_id, "brand_id": b_id})

        # 2. Add columns to business tables
        scoped_tables = [
            "users", "sessions", "kitchen_stations", "floors", "sections", "tables",
            "menu_categories", "menu_items", "orders", "order_items", "kots", "kot_items",
            "payments", "order_payments", "split_charges", "shifts", "cash_movements",
            "inventory_items", "stock_transactions", "reservations", "dish_ratings",
            "feedback", "loyalty_ledger", "daily_closures", "audit_log", "campaigns",
            "vouchers", "referrals", "pricing_rules", "pairing_rules", "chat_log",
            "order_number_counter"
        ]

        outlet_scoped = {
            "users", "sessions", "kitchen_stations", "floors", "sections", "tables",
            "menu_categories", "menu_items",
            "orders", "order_items", "kots", "kot_items", "payments", "order_payments",
            "split_charges", "shifts", "cash_movements", "inventory_items", "stock_transactions",
            "reservations", "dish_ratings", "feedback", "daily_closures", "audit_log", "devices",
            "order_number_counter"
        }

        # Ensure users.role_id column exists
        if is_postgres:
            try:
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS role_id UUID REFERENCES roles(id) ON DELETE SET NULL"))
            except Exception:
                pass
        else:
            try:
                u_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
                if u_cols and "role_id" not in u_cols:
                    conn.execute(text("ALTER TABLE users ADD COLUMN role_id CHAR(32)"))
            except Exception as e:
                logger.debug("Error adding role_id to users: %s", e)

        for tbl in scoped_tables:
            if is_postgres:
                conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS tenant_id UUID REFERENCES tenants(id)"))
                if tbl in outlet_scoped:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS outlet_id UUID REFERENCES outlets(id)"))
            else:
                try:
                    cols = [row[1] for row in conn.execute(text(f"PRAGMA table_info({tbl})")).fetchall()]
                    if cols:
                        if "tenant_id" not in cols:
                            conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN tenant_id CHAR(32)"))
                        if tbl in outlet_scoped and "outlet_id" not in cols:
                            conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN outlet_id CHAR(32)"))
                except Exception as e:
                    logger.debug("Table %s not found or error adding cols: %s", tbl, e)

            # Backfill existing rows with defaults
            try:
                conn.execute(text(f"UPDATE {tbl} SET tenant_id = :t_id WHERE tenant_id IS NULL"), {"t_id": t_id})
                if tbl in outlet_scoped:
                    conn.execute(text(f"UPDATE {tbl} SET outlet_id = :o_id WHERE outlet_id IS NULL"), {"o_id": o_id})
            except Exception:
                pass

        # 3. Compound indexes for high-throughput lookup
        for tbl in ["orders", "kots", "order_payments", "tables", "shifts", "inventory_items", "reservations"]:
            try:
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_tenant_outlet ON {tbl} (tenant_id, outlet_id)"))
            except Exception:
                pass
        for tbl in ["orders", "kots", "shifts"]:
            try:
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_tenant_outlet_status ON {tbl} (tenant_id, outlet_id, status)"))
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_tenant_created ON {tbl} (tenant_id, created_at)"))
            except Exception:
                pass

        if not is_postgres:
            try:
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS idx_order_number_counter_tenant_outlet_name ON order_number_counter (tenant_id, outlet_id, name)"))
            except Exception:
                pass


def _ensure_modifiers_and_pricing_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("""
                ALTER TABLE order_items ADD COLUMN IF NOT EXISTS portion_id UUID REFERENCES item_portions(id) ON DELETE SET NULL;
                ALTER TABLE order_items ADD COLUMN IF NOT EXISTS portion_name VARCHAR(50) DEFAULT '';
                ALTER TABLE order_items ADD COLUMN IF NOT EXISTS base_unit_price INTEGER DEFAULT 0;
                ALTER TABLE menu_items ADD COLUMN IF NOT EXISTS outlet_id UUID REFERENCES outlets(id) ON DELETE SET NULL;
                ALTER TABLE menu_categories ADD COLUMN IF NOT EXISTS outlet_id UUID REFERENCES outlets(id) ON DELETE SET NULL;
            """))
        else:
            try:
                cols = [row[1] for row in conn.execute(text("PRAGMA table_info(order_items)")).fetchall()]
                if "portion_id" not in cols:
                    conn.execute(text("ALTER TABLE order_items ADD COLUMN portion_id BLOB REFERENCES item_portions(id)"))
                if "portion_name" not in cols:
                    conn.execute(text("ALTER TABLE order_items ADD COLUMN portion_name VARCHAR(50) DEFAULT ''"))
                if "base_unit_price" not in cols:
                    conn.execute(text("ALTER TABLE order_items ADD COLUMN base_unit_price INTEGER DEFAULT 0"))

                mi_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(menu_items)")).fetchall()]
                if "outlet_id" not in mi_cols:
                    conn.execute(text("ALTER TABLE menu_items ADD COLUMN outlet_id BLOB REFERENCES outlets(id)"))

                mc_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(menu_categories)")).fetchall()]
                if "outlet_id" not in mc_cols:
                    conn.execute(text("ALTER TABLE menu_categories ADD COLUMN outlet_id BLOB REFERENCES outlets(id)"))
            except Exception as e:
                logger.debug("Error in _ensure_modifiers_and_pricing_schema: %s", e)


def _ensure_floor_and_kot_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS floor_id UUID REFERENCES floors(id)"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS section_id UUID REFERENCES sections(id)"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE'"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS shape VARCHAR(20) NOT NULL DEFAULT 'square'"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS x INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS y INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS width INTEGER NOT NULL DEFAULT 100"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS height INTEGER NOT NULL DEFAULT 100"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS rotation INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS occupied_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS reserved_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS merged_into_table_id UUID REFERENCES tables(id)"))
            conn.execute(text("ALTER TABLE menu_categories ADD COLUMN IF NOT EXISTS station_id UUID REFERENCES kitchen_stations(id)"))
            conn.execute(text("ALTER TABLE menu_items ADD COLUMN IF NOT EXISTS station_id UUID REFERENCES kitchen_stations(id)"))
            return

        # SQLite
        tbl_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(tables)")).fetchall()]
        if "floor_id" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN floor_id CHAR(32)"))
        if "section_id" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN section_id CHAR(32)"))
        if "status" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE'"))
        if "shape" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN shape VARCHAR(20) NOT NULL DEFAULT 'square'"))
        if "x" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN x INTEGER NOT NULL DEFAULT 0"))
        if "y" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN y INTEGER NOT NULL DEFAULT 0"))
        if "width" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN width INTEGER NOT NULL DEFAULT 100"))
        if "height" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN height INTEGER NOT NULL DEFAULT 100"))
        if "rotation" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN rotation INTEGER NOT NULL DEFAULT 0"))
        if "occupied_at" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN occupied_at DATETIME"))
        if "reserved_at" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN reserved_at DATETIME"))
        if "merged_into_table_id" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN merged_into_table_id CHAR(32)"))

        cat_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(menu_categories)")).fetchall()]
        if "station_id" not in cat_cols:
            conn.execute(text("ALTER TABLE menu_categories ADD COLUMN station_id CHAR(32)"))

        item_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(menu_items)")).fetchall()]
        if "station_id" not in item_cols:
            conn.execute(text("ALTER TABLE menu_items ADD COLUMN station_id CHAR(32)"))


def _ensure_order_number_counter():
    with engine.begin() as conn:
        max_order_number = conn.execute(text("SELECT COALESCE(MAX(order_number), 0) FROM orders")).scalar() or 0
        try:
            max_kot_number = conn.execute(text("SELECT COALESCE(MAX(kot_number), 0) FROM kots")).scalar() or 0
        except Exception:
            max_kot_number = 0
        kot_start = max(int(max_kot_number) + 1, 1001)

        t_id = DEFAULT_TENANT_ID.hex if engine.dialect.name == "sqlite" else str(DEFAULT_TENANT_ID)
        o_id = DEFAULT_OUTLET_ID.hex if engine.dialect.name == "sqlite" else str(DEFAULT_OUTLET_ID)

        if engine.dialect.name == "postgresql":
            conn.execute(
                text(
                    """
                    INSERT INTO order_number_counter (name, next_value, tenant_id, outlet_id)
                    VALUES ('orders', :next_value, :tenant_id, :outlet_id)
                    ON CONFLICT (tenant_id, outlet_id, name) DO UPDATE
                    SET next_value = GREATEST(order_number_counter.next_value, EXCLUDED.next_value),
                        tenant_id = COALESCE(order_number_counter.tenant_id, EXCLUDED.tenant_id),
                        outlet_id = COALESCE(order_number_counter.outlet_id, EXCLUDED.outlet_id)
                    """
                ),
                {"next_value": int(max_order_number) + 1, "tenant_id": t_id, "outlet_id": o_id},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO order_number_counter (name, next_value, tenant_id, outlet_id)
                    VALUES ('kots', :next_value, :tenant_id, :outlet_id)
                    ON CONFLICT (tenant_id, outlet_id, name) DO UPDATE
                    SET next_value = GREATEST(order_number_counter.next_value, EXCLUDED.next_value),
                        tenant_id = COALESCE(order_number_counter.tenant_id, EXCLUDED.tenant_id),
                        outlet_id = COALESCE(order_number_counter.outlet_id, EXCLUDED.outlet_id)
                    """
                ),
                {"next_value": kot_start, "tenant_id": t_id, "outlet_id": o_id},
            )
        else:
            conn.execute(
                text(
                    """
                    INSERT INTO order_number_counter (name, next_value, tenant_id, outlet_id)
                    VALUES ('orders', :next_value, :tenant_id, :outlet_id)
                    ON CONFLICT (tenant_id, outlet_id, name) DO UPDATE
                    SET next_value = MAX(order_number_counter.next_value, excluded.next_value),
                        tenant_id = COALESCE(order_number_counter.tenant_id, excluded.tenant_id),
                        outlet_id = COALESCE(order_number_counter.outlet_id, excluded.outlet_id)
                    """
                ),
                {"next_value": int(max_order_number) + 1, "tenant_id": t_id, "outlet_id": o_id},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO order_number_counter (name, next_value, tenant_id, outlet_id)
                    VALUES ('kots', :next_value, :tenant_id, :outlet_id)
                    ON CONFLICT (tenant_id, outlet_id, name) DO UPDATE
                    SET next_value = MAX(order_number_counter.next_value, excluded.next_value),
                        tenant_id = COALESCE(order_number_counter.tenant_id, excluded.tenant_id),
                        outlet_id = COALESCE(order_number_counter.outlet_id, excluded.outlet_id)
                    """
                ),
                {"next_value": kot_start, "tenant_id": t_id, "outlet_id": o_id},
            )


def _ensure_contact_submissions_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS contact_submissions (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(200) NOT NULL,
                    phone VARCHAR(20),
                    subject VARCHAR(200),
                    message TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    is_read BOOLEAN DEFAULT FALSE
                )
            """))
            return

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS contact_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(200) NOT NULL,
                phone VARCHAR(20),
                subject VARCHAR(200),
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_read INTEGER DEFAULT 0
            )
        """))


def _ensure_settings_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE settings ADD COLUMN IF NOT EXISTS upi_id VARCHAR(120) NOT NULL DEFAULT ''"))
            return

        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(settings)")).fetchall()]
        if "upi_id" not in columns:
            conn.execute(text("ALTER TABLE settings ADD COLUMN upi_id VARCHAR(120) NOT NULL DEFAULT ''"))


def _ensure_table_qr_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS qr_rotated_at TIMESTAMPTZ"))
            return
        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(tables)")).fetchall()]
        if "qr_rotated_at" not in columns:
            conn.execute(text("ALTER TABLE tables ADD COLUMN qr_rotated_at DATETIME"))


def _ensure_order_lifecycle_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS is_archived BOOLEAN NOT NULL DEFAULT false"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS confirmed_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS preparing_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS served_at TIMESTAMPTZ"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS source VARCHAR(20) NOT NULL DEFAULT 'customer'"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_method VARCHAR(20) NOT NULL DEFAULT ''"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_status VARCHAR(20) NOT NULL DEFAULT 'unpaid'"))
            conn.execute(text("UPDATE orders SET status = 'pending' WHERE status IS NULL"))
            return

        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(orders)")).fetchall()]
        if "is_archived" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT 0"))
        if "archived_at" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN archived_at DATETIME"))
        if "confirmed_at" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN confirmed_at DATETIME"))
        if "preparing_at" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN preparing_at DATETIME"))
        if "served_at" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN served_at DATETIME"))
        if "source" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN source VARCHAR(20) NOT NULL DEFAULT 'customer'"))
        if "payment_method" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN payment_method VARCHAR(20) NOT NULL DEFAULT ''"))
        if "payment_status" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN payment_status VARCHAR(20) NOT NULL DEFAULT 'unpaid'"))
        conn.execute(text("UPDATE orders SET status = 'pending' WHERE status IS NULL"))


def _ensure_pos_schema():
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS channel VARCHAR(30) NOT NULL DEFAULT 'dine_in'"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_amount INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS discount_reason VARCHAR(100) NOT NULL DEFAULT ''"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS parcel_charge INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS round_off INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS paid_cash INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS paid_online INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS change_returned INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS waiter_name VARCHAR(100) NOT NULL DEFAULT ''"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS cashier_name VARCHAR(100) NOT NULL DEFAULT ''"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS shift_id UUID REFERENCES shifts(id)"))
            conn.execute(text("ALTER TABLE orders ADD COLUMN IF NOT EXISTS inventory_deducted BOOLEAN NOT NULL DEFAULT false"))
            conn.execute(text("ALTER TABLE stock_transactions ADD COLUMN IF NOT EXISTS order_id UUID REFERENCES orders(id)"))
            conn.execute(text("ALTER TABLE stock_transactions ADD COLUMN IF NOT EXISTS reference_key VARCHAR(120)"))
            conn.execute(text("ALTER TABLE tables ADD COLUMN IF NOT EXISTS active_order_id UUID REFERENCES orders(id)"))
            return

        # SQLite
        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(orders)")).fetchall()]
        if "channel" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN channel VARCHAR(30) NOT NULL DEFAULT 'dine_in'"))
        if "discount_amount" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN discount_amount INTEGER NOT NULL DEFAULT 0"))
        if "discount_reason" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN discount_reason VARCHAR(100) NOT NULL DEFAULT ''"))
        if "parcel_charge" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN parcel_charge INTEGER NOT NULL DEFAULT 0"))
        if "round_off" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN round_off INTEGER NOT NULL DEFAULT 0"))
        if "paid_cash" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN paid_cash INTEGER NOT NULL DEFAULT 0"))
        if "paid_online" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN paid_online INTEGER NOT NULL DEFAULT 0"))
        if "change_returned" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN change_returned INTEGER NOT NULL DEFAULT 0"))
        if "waiter_name" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN waiter_name VARCHAR(100) NOT NULL DEFAULT ''"))
        if "cashier_name" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN cashier_name VARCHAR(100) NOT NULL DEFAULT ''"))
        if "shift_id" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN shift_id CHAR(32)"))
        if "inventory_deducted" not in columns:
            conn.execute(text("ALTER TABLE orders ADD COLUMN inventory_deducted BOOLEAN NOT NULL DEFAULT 0"))

        st_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(stock_transactions)")).fetchall()]
        if "order_id" not in st_cols:
            conn.execute(text("ALTER TABLE stock_transactions ADD COLUMN order_id CHAR(32)"))
        if "reference_key" not in st_cols:
            conn.execute(text("ALTER TABLE stock_transactions ADD COLUMN reference_key VARCHAR(120)"))

        tbl_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(tables)")).fetchall()]
        if "active_order_id" not in tbl_cols:
            conn.execute(text("ALTER TABLE tables ADD COLUMN active_order_id CHAR(32)"))


def _ensure_sqlite_compatibility():
    if engine.dialect.name != "sqlite":
        return

    def _needs_rewrite(table_name: str, columns: dict[str, bool]) -> bool:
        rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
        if not rows:
            return False
        for col_name, allow_null in columns.items():
            row = next((row for row in rows if row[1] == col_name), None)
            if row is None:
                continue
            if int(row[3]) == 1 and allow_null:
                return True
        return False

    def _rewrite_table(create_sql: str, table_name: str, indexes: list[str]) -> None:
        old_columns = [row[1] for row in conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()]
        conn.execute(text("PRAGMA foreign_keys=OFF"))
        conn.execute(text(f"DROP TABLE IF EXISTS {table_name}_new"))
        conn.execute(text(create_sql))
        new_columns = [row[1] for row in conn.execute(text(f"PRAGMA table_info({table_name}_new)")).fetchall()]
        common_columns = [column for column in old_columns if column in new_columns]
        quoted_columns = ", ".join(f'"{column}"' for column in common_columns)
        conn.execute(text(f"INSERT INTO {table_name}_new ({quoted_columns}) SELECT {quoted_columns} FROM {table_name}"))
        conn.execute(text(f"DROP TABLE {table_name}"))
        conn.execute(text(f"ALTER TABLE {table_name}_new RENAME TO {table_name}"))
        for index_sql in indexes:
            conn.execute(text(index_sql))
        conn.execute(text("PRAGMA foreign_keys=ON"))

    with engine.begin() as conn:
        if _needs_rewrite("audit_log", {"user_id": True}):
            _rewrite_table(
                """
                    CREATE TABLE IF NOT EXISTS audit_log_new (
                        id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                        user_id CHAR(32) REFERENCES users(id) ON DELETE SET NULL,
                        action VARCHAR(100) NOT NULL,
                        entity_type VARCHAR(50) NOT NULL,
                        entity_id VARCHAR(100) NOT NULL,
                        payload JSON NOT NULL,
                        ip_address VARCHAR(45) NOT NULL,
                        user_agent TEXT NOT NULL,
                        created_at DATETIME NOT NULL
                    )
                """,
                "audit_log",
                [
                    "CREATE INDEX IF NOT EXISTS idx_audit_log_entity ON audit_log (entity_type, entity_id)",
                    "CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON audit_log (user_id)",
                    "CREATE INDEX IF NOT EXISTS idx_audit_log_created ON audit_log (created_at DESC)",
                ],
            )

        if _needs_rewrite("orders", {"user_id": True, "table_id": True}):
            _rewrite_table(
                """
                    CREATE TABLE IF NOT EXISTS orders_new (
                        id CHAR(32) NOT NULL,
                        order_number INTEGER NOT NULL,
                        user_id CHAR(32) REFERENCES users(id),
                        table_id CHAR(32) REFERENCES tables(id),
                        status VARCHAR(20) NOT NULL,
                        prep_stage VARCHAR(20) NOT NULL,
                        occasion VARCHAR(50) NOT NULL,
                        idempotency_key VARCHAR(100) NOT NULL,
                        version INTEGER NOT NULL,
                        subtotal INTEGER NOT NULL,
                        tax INTEGER NOT NULL,
                        total INTEGER NOT NULL,
                        loyalty_discount INTEGER NOT NULL,
                        guest_name VARCHAR(100) NOT NULL,
                        guest_phone VARCHAR(20) NOT NULL,
                        public_token_hash VARCHAR(255) NOT NULL,
                        order_type VARCHAR(20) NOT NULL,
                        pickup_time DATETIME,
                        status_history JSON NOT NULL,
                        confirmed_at DATETIME,
                        served_at DATETIME,
                        created_at DATETIME NOT NULL,
                        updated_at DATETIME NOT NULL,
                        PRIMARY KEY (id),
                        UNIQUE (order_number),
                        UNIQUE (idempotency_key),
                        FOREIGN KEY(user_id) REFERENCES users (id),
                        FOREIGN KEY(table_id) REFERENCES tables (id)
                    )
                """,
                "orders",
                [
                    "CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders (created_at)",
                ],
            )

        if _needs_rewrite("chat_log", {"user_id": True}):
            _rewrite_table(
                """
                    CREATE TABLE IF NOT EXISTS chat_log_new (
                        id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                        user_id CHAR(32) REFERENCES users(id),
                        session_id VARCHAR(120) NOT NULL,
                        role VARCHAR(20) NOT NULL,
                        message TEXT NOT NULL,
                        created_at DATETIME NOT NULL
                    )
                """,
                "chat_log",
                [
                    "CREATE INDEX IF NOT EXISTS idx_chat_log_session ON chat_log (session_id)",
                ],
            )

        max_price = conn.execute(text("SELECT COALESCE(MAX(price), 0) FROM menu_items")).scalar() or 0
        if int(max_price) > 1000:
            conn.execute(text("UPDATE menu_items SET price = CAST(ROUND(price / 100.0) AS INTEGER)"))
            conn.execute(text("UPDATE order_items SET unit_price = CAST(ROUND(unit_price / 100.0) AS INTEGER)"))
            conn.execute(text("""
                UPDATE orders
                SET subtotal = CAST(ROUND(subtotal / 100.0) AS INTEGER),
                    tax = CAST(ROUND(tax / 100.0) AS INTEGER),
                    total = CAST(ROUND(total / 100.0) AS INTEGER)
            """))
            conn.execute(text("UPDATE payments SET amount = CAST(ROUND(amount / 100.0) AS INTEGER)"))

        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_payments_razorpay_order_id "
            "ON payments (razorpay_order_id) WHERE razorpay_order_id IS NOT NULL"
        ))
        for statement in (
            "ALTER TABLE order_items ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'pending'",
            "ALTER TABLE order_items ADD COLUMN started_at DATETIME",
            "ALTER TABLE order_items ADD COLUMN ready_at DATETIME",
        ):
            try:
                conn.execute(text(statement))
            except Exception:
                pass
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_order_items_status ON order_items(status)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_order_items_order_status ON order_items(order_id, status)"))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS split_charges (
                id CHAR(32) NOT NULL PRIMARY KEY,
                order_id CHAR(32) NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                name VARCHAR(100) NOT NULL,
                phone VARCHAR(20),
                amount INTEGER NOT NULL,
                razorpay_link_id VARCHAR(120) UNIQUE NOT NULL,
                short_url VARCHAR(500) NOT NULL,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                expires_at DATETIME NOT NULL,
                created_at DATETIME NOT NULL
            )
        """))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_split_charges_order_id ON split_charges(order_id)"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS idx_split_charges_link_id ON split_charges(razorpay_link_id)"))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER NOT NULL PRIMARY KEY,
                name VARCHAR(120) NOT NULL,
                tagline VARCHAR(160) NOT NULL,
                hours VARCHAR(120) NOT NULL,
                contact VARCHAR(40) NOT NULL,
                status VARCHAR(40) NOT NULL,
                address VARCHAR(240) NOT NULL,
                tax_rate INTEGER NOT NULL,
                currency VARCHAR(10) NOT NULL,
                upi_id VARCHAR(120) NOT NULL DEFAULT '',
                updated_at DATETIME NOT NULL
            )
        """))
        conn.execute(text("""
            INSERT INTO settings
            (id, name, tagline, hours, contact, status, address, tax_rate, currency, updated_at)
            VALUES
            (1, 'Jaya Dhaba', 'Heritage Restored. Flavor Perfected.',
             '11:00 AM - 11:00 PM', '07386185823', 'open',
             'East Marredpally, Secunderabad', 5, 'INR', CURRENT_TIMESTAMP)
            ON CONFLICT(id) DO NOTHING
        """))

        # Kitchen Stations column defense
        ks_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(kitchen_stations)")).fetchall()]
        if ks_cols:
            if "station_type" not in ks_cols:
                conn.execute(text("ALTER TABLE kitchen_stations ADD COLUMN station_type VARCHAR(30) NOT NULL DEFAULT 'preparation'"))
            if "printer_ip" not in ks_cols:
                conn.execute(text("ALTER TABLE kitchen_stations ADD COLUMN printer_ip VARCHAR(60)"))
            if "assigned_categories" not in ks_cols:
                conn.execute(text("ALTER TABLE kitchen_stations ADD COLUMN assigned_categories JSON DEFAULT '[]'"))

        # Customer Escalations table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS customer_escalations (
                id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                session_id VARCHAR(120) NOT NULL,
                table_no VARCHAR(30),
                customer_phone VARCHAR(30),
                customer_name VARCHAR(100),
                reason VARCHAR(255) NOT NULL DEFAULT 'Staff assistance requested via Jaya Chatbot',
                customer_message TEXT NOT NULL,
                bot_reply TEXT,
                status VARCHAR(30) NOT NULL DEFAULT 'pending',
                resolution_notes TEXT,
                resolved_by CHAR(32) REFERENCES users(id) ON DELETE SET NULL,
                resolved_at DATETIME,
                created_at DATETIME NOT NULL,
                outlet_id CHAR(32) REFERENCES outlets(id) ON DELETE CASCADE,
                tenant_id CHAR(32) REFERENCES tenants(id) ON DELETE CASCADE
            )
        """))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_customer_escalations_session ON customer_escalations(session_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_customer_escalations_status ON customer_escalations(status)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_customer_escalations_outlet ON customer_escalations(outlet_id)"))



def seed_db():
    with get_db() as db:
        # 1. Seed Kitchen Stations
        stations_data = [
            ("Main Kitchen", "MAIN", 10),
            ("Tandoor", "TANDOOR", 20),
            ("Chinese", "CHINESE", 30),
            ("Curry", "CURRY", 40),
            ("Beverage", "BEV", 50),
        ]
        station_map = {}
        for st_name, st_code, st_order in stations_data:
            st = db.execute(select(KitchenStation).filter_by(name=st_name)).scalar_one_or_none()
            if not st:
                st = KitchenStation(name=st_name, code=st_code, display_order=st_order)
                db.add(st)
                db.flush()
            station_map[st_name] = st.id

        # 2. Seed Floor and Sections
        ground_floor = db.execute(select(Floor).filter_by(name="Ground Floor")).scalar_one_or_none()
        if not ground_floor:
            ground_floor = Floor(name="Ground Floor", display_order=10)
            db.add(ground_floor)
            db.flush()

        sections_data = [
            ("AC Family Hall", 10),
            ("Main Dining", 20),
            ("Outdoor Garden", 30),
        ]
        section_map = {}
        for s_name, s_order in sections_data:
            sec = db.execute(select(Section).filter_by(floor_id=ground_floor.id, name=s_name)).scalar_one_or_none()
            if not sec:
                sec = Section(floor_id=ground_floor.id, name=s_name, display_order=s_order)
                db.add(sec)
                db.flush()
            section_map[s_name] = sec.id

        # 3. Seed Tables
        tables_data = [
            ("table-1", "Table 1", 4, "AC Family Hall", 20, 20, "square"),
            ("table-2", "Table 2", 4, "AC Family Hall", 160, 20, "square"),
            ("family-table", "Family Table", 8, "AC Family Hall", 300, 20, "rectangle"),
            ("t-1", "T1", 4, "AC Family Hall", 20, 140, "square"),
            ("t-2", "T2", 4, "AC Family Hall", 160, 140, "square"),
            ("t-3", "T3", 6, "AC Family Hall", 300, 140, "rectangle"),
            ("t-4", "T4", 4, "AC Family Hall", 20, 260, "square"),
            ("t-5", "T5", 8, "AC Family Hall", 160, 260, "rectangle"),
            ("t-6", "T6", 2, "Main Dining", 20, 20, "round"),
            ("t-7", "T7", 4, "Main Dining", 160, 20, "square"),
            ("t-8", "T8", 4, "Main Dining", 300, 20, "square"),
            ("t-9", "T9", 6, "Main Dining", 20, 140, "rectangle"),
            ("t-10", "T10", 2, "Main Dining", 160, 140, "round"),
            ("t-11", "T11", 4, "Outdoor Garden", 20, 20, "round"),
            ("t-12", "T12", 4, "Outdoor Garden", 160, 20, "round"),
            ("t-13", "T13", 6, "Outdoor Garden", 300, 20, "rectangle"),
            ("t-14", "T14", 8, "Outdoor Garden", 20, 140, "rectangle"),
        ]
        for token, label, capacity, sec_name, x, y, shape in tables_data:
            tbl = db.execute(select(RestaurantTable).filter_by(qr_token=token)).scalar_one_or_none()
            sec_id = section_map.get(sec_name)
            if not tbl:
                db.add(RestaurantTable(
                    qr_token=token,
                    label=label,
                    capacity=capacity,
                    floor_id=ground_floor.id,
                    section_id=sec_id,
                    x=x,
                    y=y,
                    shape=shape,
                    status="AVAILABLE",
                ))
            else:
                if not tbl.section_id:
                    tbl.section_id = sec_id
                if not tbl.floor_id:
                    tbl.floor_id = ground_floor.id
                if not tbl.status:
                    tbl.status = "AVAILABLE"

        # 4. Seed Categories
        cat_station_map = {
            "Starters": station_map.get("Chinese"),
            "Biryani": station_map.get("Main Kitchen"),
            "Curries": station_map.get("Curry"),
            "Breads": station_map.get("Tandoor"),
            "Rice": station_map.get("Curry"),
            "Beverages": station_map.get("Beverage"),
            "Desserts": station_map.get("Beverage"),
        }
        categories_data = [
            ("Starters", 10, 2.5, 2.5),
            ("Biryani", 20, 2.5, 2.5),
            ("Curries", 30, 2.5, 2.5),
            ("Breads", 40, 2.5, 2.5),
            ("Rice", 50, 2.5, 2.5),
            ("Beverages", 60, 2.5, 2.5),
            ("Desserts", 70, 2.5, 2.5),
        ]
        for name, order, cgst, sgst in categories_data:
            cat_station_id = cat_station_map.get(name)
            exists = db.execute(select(MenuCategory).filter_by(name=name)).scalar_one_or_none()
            if not exists:
                db.add(MenuCategory(name=name, display_order=order, cgst_rate=cgst, sgst_rate=sgst, station_id=cat_station_id))
            elif cat_station_id and not exists.station_id:
                exists.station_id = cat_station_id
        
        db.commit()

        # Map for menu items
        cat_map = {c.name: c.id for c in db.execute(select(MenuCategory)).scalars()}

        # 3. Seed Menu Items
        menu_data = [
            ("chicken65", "Starters", "Chicken 65", "Spicy fried chicken tempered with curry leaves.", 160, "/chicken.png", ["non-veg", "spicy"]),
            ("paneer-tikka", "Starters", "Paneer Tikka", "Charcoal-grilled paneer with dhaba masala.", 150, "/paneer.png", ["vegetarian"]),
            ("veg-manchurian", "Starters", "Veg Manchurian Dry", "Crispy veg bites in soy-garlic glaze.", 120, "/kofta.png", ["vegetarian"]),
            ("chilli-chicken", "Starters", "Chilli Chicken", "Indo-Chinese chicken with peppers.", 170, "/chicken.png", ["non-veg"]),
            ("masala-papad", "Starters", "Masala Papad", "Crisp papad topped with onion, tomato and lime.", 80, "/naan.png", ["vegetarian"]),
            ("veg-biryani", "Biryani", "Veg Dum Biryani", "Dum rice with seasonal vegetables and saffron.", 150, "/biryani.png", ["vegetarian"]),
            ("chicken-biryani", "Biryani", "Chicken Biryani", "Hyderabadi dum biryani with tender chicken.", 220, "/biryani.png", ["best-seller"]),
            ("mutton-biryani", "Biryani", "Mutton Biryani", "Slow-cooked mutton dum biryani.", 280, "/biryani.png", ["premium"]),
            ("egg-biryani", "Biryani", "Egg Biryani", "Fragrant rice layered with boiled eggs and masala.", 170, "/biryani.png", ["spicy"]),
            ("family-biryani", "Biryani", "Chicken Family Pack Biryani", "Generous chicken biryani pack for sharing.", 520, "/biryani.png", ["family"]),
            ("butter-chicken", "Curries", "Butter Chicken", "Creamy tomato gravy with tandoori chicken.", 240, "/mutton.png", ["non-veg"]),
            ("chicken-curry", "Curries", "Dhaba Chicken Curry", "Home-style chicken curry with robust masala.", 210, "/chicken.png", ["spicy"]),
            ("mutton-rogan", "Curries", "Mutton Rogan Josh", "Rich mutton curry with Kashmiri spices.", 270, "/mutton.png", ["premium"]),
            ("paneer-butter", "Curries", "Paneer Butter Masala", "Paneer cubes in creamy makhani gravy.", 190, "/paneer.png", ["vegetarian"]),
            ("dal-tadka", "Curries", "Dal Tadka", "Yellow dal tempered with ghee, garlic and cumin.", 130, "/kofta.png", ["vegetarian"]),
            ("tandoori-roti", "Breads", "Tandoori Roti", "Whole wheat roti from the tandoor.", 25, "/naan.png", ["vegetarian"]),
            ("butter-naan", "Breads", "Butter Naan", "Soft naan brushed with butter.", 45, "/naan.png", ["vegetarian"]),
            ("garlic-naan", "Breads", "Garlic Naan", "Naan topped with garlic and coriander.", 55, "/naan.png", ["vegetarian"]),
            ("plain-paratha", "Breads", "Plain Paratha", "Layered tawa paratha.", 45, "/naan.png", ["vegetarian"]),
            ("rumali-roti", "Breads", "Rumali Roti", "Thin soft roti folded fresh.", 35, "/naan.png", ["vegetarian"]),
            ("jeera-rice", "Rice", "Jeera Rice", "Basmati rice tossed with cumin.", 110, "/biryani.png", ["vegetarian"]),
            ("plain-rice", "Rice", "Plain Rice", "Steamed rice for curry pairings.", 90, "/biryani.png", ["vegetarian"]),
            ("curd-rice", "Rice", "Curd Rice", "Cooling curd rice with tempering.", 100, "/biryani.png", ["vegetarian"]),
            ("veg-fried-rice", "Rice", "Veg Fried Rice", "Wok-tossed rice with vegetables.", 130, "/biryani.png", ["vegetarian"]),
            ("egg-fried-rice", "Rice", "Egg Fried Rice", "Fried rice with egg and spring onion.", 140, "/biryani.png", ["egg"]),
            ("sweet-lassi", "Beverages", "Sweet Lassi", "Thick chilled yogurt drink.", 70, "/lassi.png", ["vegetarian"]),
            ("rose-lassi", "Beverages", "Rose Lassi", "Cooling lassi with rose syrup.", 80, "/lassi.png", ["vegetarian"]),
            ("buttermilk", "Beverages", "Masala Buttermilk", "Spiced chaas with roasted cumin.", 50, "/lassi.png", ["vegetarian"]),
            ("lime-soda", "Beverages", "Fresh Lime Soda", "Sweet or salted lime soda.", 60, "/lassi.png", ["vegetarian"]),
            ("tea", "Beverages", "Irani Chai", "Strong tea with milk and cardamom.", 30, "/lassi.png", ["vegetarian"]),
            ("double-meetha", "Desserts", "Double Ka Meetha", "Hyderabadi bread dessert with rabdi.", 100, "/double.png", ["vegetarian"]),
            ("kheer", "Desserts", "Jaya Special Kheer", "Rice pudding with saffron and cardamom.", 90, "/kheer.png", ["vegetarian"]),
            ("gulab-jamun", "Desserts", "Gulab Jamun", "Warm milk-solid dumplings in syrup.", 80, "/kheer.png", ["vegetarian"]),
            ("qubani", "Desserts", "Qubani Ka Meetha", "Apricot dessert with cream.", 120, "/double.png", ["vegetarian"]),
            ("ice-cream", "Desserts", "Vanilla Ice Cream", "Classic vanilla scoop.", 70, "/kheer.png", ["vegetarian"]),
        ]
        item_station_overrides = {
            "Paneer Tikka": station_map.get("Tandoor"),
            "Masala Papad": station_map.get("Main Kitchen"),
            "Tandoori Roti": station_map.get("Tandoor"),
            "Butter Naan": station_map.get("Tandoor"),
            "Garlic Naan": station_map.get("Tandoor"),
            "Plain Paratha": station_map.get("Tandoor"),
            "Rumali Roti": station_map.get("Tandoor"),
        }
        canonical_names = set()
        for client_id, cat_name, name, desc, price, img, tags in menu_data:
            canonical_names.add(name)
            target_station_id = item_station_overrides.get(name) or cat_station_map.get(cat_name)
            exists = db.execute(select(MenuItem).filter_by(name=name)).scalar_one_or_none()
            if exists:
                exists.category_id = cat_map[cat_name]
                if target_station_id and not exists.station_id:
                    exists.station_id = target_station_id
                exists.description = desc
                exists.price = price
                exists.image_url = img
                exists.dietary_tags = tags
                exists.available = True
                exists.deleted_at = None
            else:
                db.add(MenuItem(
                    category_id=cat_map[cat_name],
                    station_id=target_station_id,
                    name=name,
                    description=desc,
                    price=price,
                    image_url=img,
                    dietary_tags=tags,
                    available=True
                ))

        legacy_demo_names = {
            "Hyderabadi Haleem",
            "Malai Kofta - Golden Heritage",
            "Tandoori Chicken",
            "Special Double Ka Meetha",
        }
        for item in db.execute(select(MenuItem).where(MenuItem.name.in_(legacy_demo_names))).scalars():
            if item.name not in canonical_names:
                item.available = False
                item.deleted_at = utc_now()

        # 4. Bootstrap Admin only when private deployment variables are explicitly configured.
        admin_email = (os.getenv("ADMIN_BOOTSTRAP_EMAIL") or "").strip().lower()
        admin_pass = os.getenv("ADMIN_BOOTSTRAP_PASSWORD") or ""
        if bool(admin_email) != bool(admin_pass):
            logger.warning("Admin bootstrap skipped: set both ADMIN_BOOTSTRAP_EMAIL and ADMIN_BOOTSTRAP_PASSWORD.")
        elif admin_email and admin_pass:
            exists = db.execute(select(User).filter_by(email=admin_email)).scalar_one_or_none()
            if not exists:
                db.add(User(
                    email=admin_email,
                    password_hash=hash_password(admin_pass),
                    role="owner"
                ))
            else:
                exists.password_hash = hash_password(admin_pass)
                if exists.role not in {"owner", "admin"}:
                    exists.role = "owner"

        db.commit()


from sqlalchemy import text

# Compatibility Layers for legacy code
class LegacyConn:
    """
    Wraps SQLAlchemy Connection to support legacy raw SQL with ? placeholders.
    Handles transaction lifecycle: begin() is automatic via engine.begin(),
    commit/rollback are explicit.
    """
    def __init__(self, conn):
        self.conn = conn
        self._in_transaction = True

    def execute(self, sql, params=None):
        if isinstance(sql, str):
            # Convert ? placeholders to :p0, :p1, ... named params for SQLAlchemy
            if params and isinstance(params, (list, tuple)) and '?' in sql:
                new_sql = sql
                param_dict = {}
                for i, val in enumerate(params):
                    # Replace only the first ? each time
                    new_sql = new_sql.replace('?', f':p{i}', 1)
                    param_dict[f'p{i}'] = val
                sql = text(new_sql)
                params = param_dict
            else:
                sql = text(sql)
                if params is None:
                    params = {}
        res = self.conn.execute(sql, params or {})
        return LegacyResult(res)

    def commit(self):
        """Commit the transaction. Called explicitly by legacy code."""
        if self._in_transaction:
            self.conn.commit()
            self._in_transaction = False

    def rollback(self):
        """Rollback the transaction. For explicit error recovery."""
        if self._in_transaction:
            self.conn.rollback()
            self._in_transaction = False


class LegacyResult:
    """Wraps SQLAlchemy result to support both iteration and .fetchone()/.fetchall()"""
    def __init__(self, result):
        self._result = result
        self._mappings = None

    def _get_mappings(self):
        if self._mappings is None:
            try:
                self._mappings = self._result.mappings().all()
            except Exception:
                self._mappings = []
        return self._mappings

    def fetchone(self):
        rows = self._get_mappings()
        return rows[0] if rows else None

    def fetchall(self):
        return self._get_mappings()

    @property
    def lastrowid(self):
        try:
            return self._result.lastrowid
        except Exception:
            return None

    def __iter__(self):
        return iter(self._get_mappings())

    def __len__(self):
        return len(self._get_mappings())

@contextmanager
def connect(url: str = None) -> Generator:
    """Read-only connection. Auto-commits after context exit."""
    with engine.connect() as conn:
        yield LegacyConn(conn)

@contextmanager
def transaction(url: str = None) -> Generator:
    """Transactional connection. Auto-commits on success, auto-rollbacks on exception."""
    with engine.begin() as conn:
        legacy = LegacyConn(conn)
        try:
            yield legacy
            # Implicit commit() happens on context exit if no exception
        except Exception:
            # Implicit rollback() happens on exception
            raise

def run_write(operation_func):
    """Execute operation with automatic transaction handling."""
    try:
        return operation_func()
    except Exception as e:
        raise e


class LegacyResult:
    """Wraps SQLAlchemy result to support both iteration and .fetchone()/.fetchall()"""
    def __init__(self, result):
        self._result = result
        self._mappings = None

    def _get_mappings(self):
        if self._mappings is None:
            try:
                self._mappings = self._result.mappings().all()
            except Exception:
                self._mappings = []
        return self._mappings

    def fetchone(self):
        rows = self._get_mappings()
        return rows[0] if rows else None

    def fetchall(self):
        return self._get_mappings()

    @property
    def lastrowid(self):
        try:
            return self._result.lastrowid
        except Exception:
            return None

    def __iter__(self):
        return iter(self._get_mappings())

    def __len__(self):
        return len(self._get_mappings())

@contextmanager
def connect(url: str = None) -> Generator:
    with engine.connect() as conn:
        yield LegacyConn(conn)

def atomic_write(func, url: str = None):
    with engine.begin() as conn:
        return func(LegacyConn(conn))

@contextmanager
def transaction(url: str = None) -> Generator:
    with engine.begin() as conn:
        yield LegacyConn(conn)

def run_write(operation_func):
    try:
        return operation_func()
    except Exception as e:
        raise e


def check_health() -> bool:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True

def select(val):
    # Compatibility with SQLAlchemy select
    from sqlalchemy import select as sa_select
    return sa_select(text(str(val)) if isinstance(val, (int, str)) else val)

def encode_json(obj):
    import json
    return json.dumps(obj)

def decode_json(val, fallback=None):
    import json
    if not val: return fallback
    try: return json.loads(val)
    except: return fallback

# Helper for encryption
def encrypt_pii(data: str) -> str:
    return encryptor.encrypt(data)

def decrypt_pii(data: str) -> str:
    return encryptor.decrypt(data)

def backup_db():
    # Basic backup logic for SQLite/Postgres
    import shutil
    from datetime import datetime
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "backups")
    os.makedirs(backup_dir, exist_ok=True)
    
    if "sqlite" in DATABASE_URL:
        db_path = DATABASE_URL.replace("sqlite:///", "")
        if os.path.exists(db_path):
            shutil.copy2(db_path, os.path.join(backup_dir, f"backup_{timestamp}.db"))
            return True
    
    # For Postgres, we'd normally use pg_dump, but we'll just log the intent here
    # or implement a more complex logic if needed.
    return False
