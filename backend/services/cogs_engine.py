"""
Authoritative COGS Engine for Phase 3B

Handles:
- Exactly-once inventory depletion upon order settlement
- Immutable OrderCogsSnapshot and OrderCogsItemSnapshot creation
- Modifier recipe consumption linkage
- OutboxEvent publishing for durable event processing
- Complete historical immutability (frozen batch costs and recipe versions)
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional, List, Dict, Any
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    Order,
    OrderItem,
    Recipe,
    OrderCogsSnapshot,
    OrderCogsItemSnapshot,
    OutboxEvent,
    AuditLog,
)
from services.recipe_engine import explode_recipe_bom
from services.fifo_fefo_engine import deplete_raw_material_stock, InsufficientStockError

logger = logging.getLogger(__name__)


def find_recipe_for_order_item(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    menu_item_id: uuid.UUID,
    portion_id: Optional[uuid.UUID] = None,
) -> Optional[Recipe]:
    """
    Finds the active Recipe for a menu item, preferring a portion-specific recipe
    over a generic base recipe.
    """
    if portion_id:
        rcp = session.scalars(
            select(Recipe).where(
                Recipe.tenant_id == tenant_id,
                Recipe.outlet_id == outlet_id,
                Recipe.menu_item_id == menu_item_id,
                Recipe.portion_id == portion_id,
                Recipe.is_active.is_(True),
            )
        ).first()
        if rcp:
            return rcp

    # Fallback to base recipe (portion_id is NULL)
    return session.scalars(
        select(Recipe).where(
            Recipe.tenant_id == tenant_id,
            Recipe.outlet_id == outlet_id,
            Recipe.menu_item_id == menu_item_id,
            Recipe.portion_id.is_(None),
            Recipe.is_active.is_(True),
        )
    ).first()


def find_recipe_for_modifier(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    modifier_option_id: uuid.UUID,
) -> Optional[Recipe]:
    """
    Finds an active Recipe linked to a modifier option if one exists.
    """
    return session.scalars(
        select(Recipe).where(
            Recipe.tenant_id == tenant_id,
            Recipe.outlet_id == outlet_id,
            Recipe.modifier_option_id == modifier_option_id,
            Recipe.is_active.is_(True),
        )
    ).first()


def process_order_cogs_and_depletion(
    session: Session,
    order_id: uuid.UUID,
    actor_id: Optional[uuid.UUID] = None,
) -> OrderCogsSnapshot:
    """
    Authoritatively processes inventory consumption and generates an immutable COGS snapshot
    for the settled order.

    Idempotent: If an OrderCogsSnapshot already exists for this order, returns it immediately
    without duplicating batch depletions or stock ledger entries.
    """
    # 1. Check existing snapshot (Idempotency Guard)
    existing_snapshot = session.scalars(
        select(OrderCogsSnapshot).where(OrderCogsSnapshot.order_id == order_id)
    ).first()
    if existing_snapshot:
        logger.info("OrderCogsSnapshot already exists for order %s; returning idempotent result", order_id)
        return existing_snapshot

    order = session.get(Order, order_id)
    if not order:
        raise ValueError(f"Order {order_id} not found")

    tenant_id = order.tenant_id
    outlet_id = order.outlet_id
    total_cogs = Decimal("0.00")
    cogs_item_records: List[OrderCogsItemSnapshot] = []

    # Temporary snapshot to establish relationship
    snapshot = OrderCogsSnapshot(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        order_id=order.id,
        total_cogs=Decimal("0.00"),
        selling_price_total=Decimal(str(order.total_amount or 0)),
        food_cost_pct=Decimal("0.00"),
    )
    session.add(snapshot)
    session.flush()

    for item in order.items:
        item_qty = Decimal(str(item.qty or 1))
        recipes_to_consume: List[tuple[Recipe, Decimal]] = []

        # Find recipe for dish
        dish_recipe = find_recipe_for_order_item(
            session=session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            menu_item_id=item.menu_item_id,
            portion_id=item.portion_id,
        )
        if dish_recipe:
            recipes_to_consume.append((dish_recipe, item_qty))

        # Check modifiers
        if hasattr(item, "modifiers") and item.modifiers:
            for mod in item.modifiers:
                mod_recipe = find_recipe_for_modifier(
                    session=session,
                    tenant_id=tenant_id,
                    outlet_id=outlet_id,
                    modifier_option_id=mod.modifier_option_id,
                )
                if mod_recipe:
                    recipes_to_consume.append((mod_recipe, item_qty))

        # Deplete raw materials for each recipe
        for rcp, scale in recipes_to_consume:
            exploded = explode_recipe_bom(session, rcp, scale)
            for mat_req in exploded:
                rm_id = mat_req["raw_material_id"]
                req_qty = mat_req["quantity"]
                req_unit = mat_req["unit"]

                # Perform FIFO/FEFO depletion
                depletion_slices = deplete_raw_material_stock(
                    session=session,
                    tenant_id=tenant_id,
                    outlet_id=outlet_id,
                    raw_material_id=rm_id,
                    quantity_to_deplete=req_qty,
                    unit=req_unit,
                    transaction_type="SALE_CONSUMPTION",
                    reference_type="order_item",
                    reference_id=str(item.id),
                    actor_id=actor_id,
                    reason=f"Sale consumption for order {order.order_number}",
                )

                for s in depletion_slices:
                    slice_cost = Decimal(str(s["total_cost"]))
                    total_cogs += slice_cost

                    cogs_item = OrderCogsItemSnapshot(
                        snapshot_id=snapshot.id,
                        order_item_id=item.id,
                        raw_material_id=rm_id,
                        batch_id=s["batch_id"],
                        recipe_id=rcp.id,
                        recipe_version=rcp.version,
                        quantity_consumed=Decimal(str(s["quantity"])),
                        unit=s["unit"],
                        unit_cost_at_consumption=Decimal(str(s["unit_cost"])),
                        extended_cost=slice_cost,
                    )
                    session.add(cogs_item)

    # Calculate food cost %
    selling_price = Decimal(str(order.total_amount or 0))
    if selling_price > Decimal("0.00"):
        food_cost_pct = ((total_cogs / selling_price) * Decimal("100.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        food_cost_pct = Decimal("0.00")

    snapshot.total_cogs = total_cogs.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    snapshot.selling_price_total = selling_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    snapshot.food_cost_pct = food_cost_pct

    # Create durable Outbox event
    outbox_event = OutboxEvent(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        event_type="inventory.cogs_snapshot_created",
        payload={
            "aggregate_type": "order",
            "aggregate_id": str(order.id),
            "order_id": str(order.id),
            "order_number": order.order_number,
            "total_cogs": float(snapshot.total_cogs),
            "selling_price": float(snapshot.selling_price_total),
            "food_cost_pct": float(snapshot.food_cost_pct),
            "settled_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    session.add(outbox_event)

    # Create Audit Log
    audit = AuditLog(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        user_id=actor_id,
        action="cogs_snapshot_created",
        entity_type="order_cogs_snapshots",
        entity_id=str(snapshot.id),
        payload={
            "order_id": str(order.id),
            "order_number": order.order_number,
            "total_cogs": str(snapshot.total_cogs),
            "food_cost_pct": str(snapshot.food_cost_pct),
        },
    )
    session.add(audit)

    session.flush()
    return snapshot
