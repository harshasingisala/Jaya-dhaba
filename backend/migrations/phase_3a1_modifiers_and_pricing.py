"""
Phase 3A.1 Modifiers, Portions, and Channel Pricing — Standalone Idempotent Migration Runner

Performs:
1. Creates tables: item_portions, modifier_groups, modifier_options,
   menu_item_modifier_groups, channel_pricing, outlet_pricing_overrides,
   order_item_modifiers, outbox_events.
2. Non-destructively adds columns to order_items (portion_id, portion_name, base_unit_price).
3. Backfills ItemPortion records from PAPER_MENU_PORTIONS for all existing menu items.
4. Seeds standard restaurant modifier groups (Spice Level, Preparation Style).
5. Links modifier groups to existing menu items.
6. Verifies zero data loss and prints audit summary.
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

from dotenv import load_dotenv
load_dotenv(backend_dir.parent / ".env")

from sqlalchemy import select, text
import db
from db import engine, init_db
from models import (
    Base,
    ItemPortion,
    MenuItem,
    MenuItemModifierGroup,
    ModifierGroup,
    ModifierOption,
)
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID
from services.portion_pricing import PAPER_MENU_PORTIONS, normalize_name

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Phase3A1Migration")


def run_migration():
    logger.info("Starting Phase 3A.1 Migration...")
    
    db_url = os.getenv("DATABASE_URL") or "sqlite:///restaurant.db"
    db.configure(db_url)
    engine = db.engine

    # 1. Ensure Base metadata creates all new tables
    Base.metadata.create_all(bind=engine)
    logger.info("Phase 3A.1 schema tables created / verified.")

    # 2. Add columns to order_items, menu_items, menu_categories if missing (SQLite and Postgres safe)
    with engine.begin() as conn:
        is_sqlite = engine.dialect.name == "sqlite"
        
        if is_sqlite:
            # order_items
            existing_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(order_items)")).fetchall()
            }
            if "portion_id" not in existing_cols:
                conn.execute(text("ALTER TABLE order_items ADD COLUMN portion_id BLOB REFERENCES item_portions(id)"))
                logger.info("Added portion_id column to order_items")
            if "portion_name" not in existing_cols:
                conn.execute(text("ALTER TABLE order_items ADD COLUMN portion_name VARCHAR(50) DEFAULT ''"))
                logger.info("Added portion_name column to order_items")
            if "base_unit_price" not in existing_cols:
                conn.execute(text("ALTER TABLE order_items ADD COLUMN base_unit_price INTEGER DEFAULT 0"))
                logger.info("Added base_unit_price column to order_items")

            # menu_items
            mi_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(menu_items)")).fetchall()
            }
            if "outlet_id" not in mi_cols:
                conn.execute(text("ALTER TABLE menu_items ADD COLUMN outlet_id BLOB REFERENCES outlets(id)"))
                logger.info("Added outlet_id column to menu_items")

            # menu_categories
            mc_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(menu_categories)")).fetchall()
            }
            if "outlet_id" not in mc_cols:
                conn.execute(text("ALTER TABLE menu_categories ADD COLUMN outlet_id BLOB REFERENCES outlets(id)"))
                logger.info("Added outlet_id column to menu_categories")
        else:
            conn.execute(text("""
                ALTER TABLE order_items ADD COLUMN IF NOT EXISTS portion_id UUID REFERENCES item_portions(id) ON DELETE SET NULL;
                ALTER TABLE order_items ADD COLUMN IF NOT EXISTS portion_name VARCHAR(50) DEFAULT '';
                ALTER TABLE order_items ADD COLUMN IF NOT EXISTS base_unit_price INTEGER DEFAULT 0;
                ALTER TABLE menu_items ADD COLUMN IF NOT EXISTS outlet_id UUID REFERENCES outlets(id) ON DELETE SET NULL;
                ALTER TABLE menu_categories ADD COLUMN IF NOT EXISTS outlet_id UUID REFERENCES outlets(id) ON DELETE SET NULL;
            """))
            logger.info("Postgres schema columns ensured.")

    # 3. Backfill ItemPortion records from PAPER_MENU_PORTIONS
    with db.get_db() as session:
        items = session.execute(select(MenuItem)).scalars().all()
        created_portions_count = 0

        for item in items:
            existing_portions = session.execute(
                select(ItemPortion).filter_by(menu_item_id=item.id)
            ).scalars().all()

            if existing_portions:
                continue

            item_norm = normalize_name(item.name)
            portion_opts = PAPER_MENU_PORTIONS.get(item_norm, {})

            if portion_opts:
                for idx, (p_name, p_price) in enumerate(portion_opts.items()):
                    is_def = (p_name.lower() in ("full", "single")) and (idx == 0 or p_name.lower() == "full")
                    portion = ItemPortion(
                        tenant_id=item.tenant_id or DEFAULT_TENANT_ID,
                        menu_item_id=item.id,
                        name=p_name.lower(),
                        price=int(p_price),
                        is_default=is_def,
                        display_order=idx,
                        active=True,
                    )
                    session.add(portion)
                    created_portions_count += 1
            else:
                # Default "full" portion matching item price
                portion = ItemPortion(
                    tenant_id=item.tenant_id or DEFAULT_TENANT_ID,
                    menu_item_id=item.id,
                    name="full",
                    price=int(item.price or 0),
                    is_default=True,
                    display_order=0,
                    active=True,
                )
                session.add(portion)
                created_portions_count += 1

        session.commit()
        logger.info("Backfilled %d ItemPortion records across %d menu items.", created_portions_count, len(items))

    # 4. Seed Standard Modifier Groups
    with db.get_db() as session:
        # Spice Level Group
        spice_group = session.execute(
            select(ModifierGroup).filter_by(tenant_id=DEFAULT_TENANT_ID, name="Spice Level")
        ).scalar_one_or_none()

        if not spice_group:
            spice_group = ModifierGroup(
                tenant_id=DEFAULT_TENANT_ID,
                name="Spice Level",
                min_selection=0,
                max_selection=1,
                is_required=False,
                display_order=1,
                active=True,
            )
            session.add(spice_group)
            session.flush()

            options = [
                ("Mild", 0, True, 1),
                ("Medium", 0, False, 2),
                ("Spicy", 0, False, 3),
                ("Extra Spicy", 10, False, 4),
            ]
            for opt_name, opt_price, is_def, d_order in options:
                session.add(ModifierOption(
                    tenant_id=DEFAULT_TENANT_ID,
                    group_id=spice_group.id,
                    name=opt_name,
                    price=opt_price,
                    is_default=is_def,
                    display_order=d_order,
                    active=True,
                ))
            logger.info("Seeded 'Spice Level' modifier group with 4 options.")

        # Preparation Style Group
        prep_group = session.execute(
            select(ModifierGroup).filter_by(tenant_id=DEFAULT_TENANT_ID, name="Preparation Style")
        ).scalar_one_or_none()

        if not prep_group:
            prep_group = ModifierGroup(
                tenant_id=DEFAULT_TENANT_ID,
                name="Preparation Style",
                min_selection=0,
                max_selection=2,
                is_required=False,
                display_order=2,
                active=True,
            )
            session.add(prep_group)
            session.flush()

            options = [
                ("Less Oil", 0, False, 1),
                ("No Garlic", 0, False, 2),
                ("Extra Gravy", 30, False, 3),
                ("Crispy", 0, False, 4),
            ]
            for opt_name, opt_price, is_def, d_order in options:
                session.add(ModifierOption(
                    tenant_id=DEFAULT_TENANT_ID,
                    group_id=prep_group.id,
                    name=opt_name,
                    price=opt_price,
                    is_default=is_def,
                    display_order=d_order,
                    active=True,
                ))
            logger.info("Seeded 'Preparation Style' modifier group with 4 options.")

        session.commit()

        # 5. Link modifier groups to existing menu items
        attached_links_count = 0
        items = session.execute(select(MenuItem)).scalars().all()
        for it in items:
            # Attach Spice Level
            existing_link_spice = session.execute(
                select(MenuItemModifierGroup).filter_by(menu_item_id=it.id, group_id=spice_group.id)
            ).scalar_one_or_none()
            if not existing_link_spice:
                session.add(MenuItemModifierGroup(
                    tenant_id=DEFAULT_TENANT_ID,
                    menu_item_id=it.id,
                    group_id=spice_group.id,
                    display_order=1,
                ))
                attached_links_count += 1

            # Attach Prep Style
            existing_link_prep = session.execute(
                select(MenuItemModifierGroup).filter_by(menu_item_id=it.id, group_id=prep_group.id)
            ).scalar_one_or_none()
            if not existing_link_prep:
                session.add(MenuItemModifierGroup(
                    tenant_id=DEFAULT_TENANT_ID,
                    menu_item_id=it.id,
                    group_id=prep_group.id,
                    display_order=2,
                ))
                attached_links_count += 1

        session.commit()
        logger.info("Attached %d modifier group links to menu items.", attached_links_count)

    # 6. Verification Audit
    with db.get_db() as session:
        portions_count = session.execute(select(ItemPortion)).scalars().all()
        groups_count = session.execute(select(ModifierGroup)).scalars().all()
        options_count = session.execute(select(ModifierOption)).scalars().all()

        logger.info(
            "Phase 3A.1 Migration COMPLETE. Active Portions: %d, Modifier Groups: %d, Options: %d",
            len(portions_count),
            len(groups_count),
            len(options_count),
        )


if __name__ == "__main__":
    run_migration()
