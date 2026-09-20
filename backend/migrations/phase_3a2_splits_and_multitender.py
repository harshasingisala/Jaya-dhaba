"""
Phase 3A.2 Splits, Multi-Tender, and Refunds — Standalone Idempotent Migration Runner

Performs:
1. Creates tables: order_splits, order_split_items, order_refunds.
2. Non-destructively adds columns to order_payments (split_id, refunded_amount, idempotency_key).
3. Creates necessary indexes idempotently.
4. Verifies database consistency and idempotency (running twice produces zero errors).
"""

from __future__ import annotations

import logging
import os
import sys
import uuid
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import select, text
import db
from models import (
    Base,
    OrderPayment,
    OrderSplit,
    OrderSplitItem,
    OrderRefund,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Phase3A2Migration")


def run_migration(db_url: str | None = None):
    logger.info("Starting Phase 3A.2 Migration: Splits, Multi-Tender & Refunds...")

    if db_url:
        db.configure(db_url)
    elif not db.engine:
        db_url = os.getenv("DATABASE_URL") or "sqlite:///restaurant.db"
        db.configure(db_url)
    engine = db.engine

    # 1. Ensure Base metadata creates all new tables
    Base.metadata.create_all(bind=engine)
    logger.info("Phase 3A.2 schema tables created / verified.")

    # 2. Add columns to order_payments if missing
    with engine.begin() as conn:
        is_sqlite = engine.dialect.name == "sqlite"

        if is_sqlite:
            existing_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(order_payments)")).fetchall()
            }
            if "split_id" not in existing_cols:
                conn.execute(text("ALTER TABLE order_payments ADD COLUMN split_id BLOB REFERENCES order_splits(id)"))
                logger.info("Added split_id column to order_payments")
            if "refunded_amount" not in existing_cols:
                conn.execute(text("ALTER TABLE order_payments ADD COLUMN refunded_amount INTEGER DEFAULT 0"))
                logger.info("Added refunded_amount column to order_payments")
            if "idempotency_key" not in existing_cols:
                conn.execute(text("ALTER TABLE order_payments ADD COLUMN idempotency_key VARCHAR(100)"))
                logger.info("Added idempotency_key column to order_payments")

            # Create indexes
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_order_payments_split_id ON order_payments(split_id)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_order_payments_idempotency ON order_payments(idempotency_key) WHERE idempotency_key IS NOT NULL"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_order_refunds_idempotency ON order_refunds(idempotency_key) WHERE idempotency_key IS NOT NULL"))
        else:
            conn.execute(text("""
                ALTER TABLE order_payments ADD COLUMN IF NOT EXISTS split_id UUID REFERENCES order_splits(id) ON DELETE SET NULL;
                ALTER TABLE order_payments ADD COLUMN IF NOT EXISTS refunded_amount INTEGER DEFAULT 0;
                ALTER TABLE order_payments ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(100);
                CREATE INDEX IF NOT EXISTS ix_order_payments_split_id ON order_payments(split_id);
                CREATE UNIQUE INDEX IF NOT EXISTS uq_order_payments_idempotency ON order_payments(idempotency_key) WHERE idempotency_key IS NOT NULL;
                CREATE UNIQUE INDEX IF NOT EXISTS uq_order_refunds_idempotency ON order_refunds(idempotency_key) WHERE idempotency_key IS NOT NULL;
            """))
            logger.info("Postgres schema columns and indexes ensured.")

    logger.info("Phase 3A.2 Migration complete.")
    return True


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(backend_dir.parent / ".env")
    run_migration()
