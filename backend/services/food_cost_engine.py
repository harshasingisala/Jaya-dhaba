"""
Authoritative Food Cost and Menu Engineering Engine for Phase 3B

Computes:
- Authoritative Recipe Cost from exploded BOM and batch unit costs
- Food Cost Percentage against Gate 3A.1 authoritative selling prices
- Contribution Margin by item, portion, and sales channel
- Menu engineering matrix (factual metrics without arbitrary rankings)
- Pure Decimal arithmetic with ROUND_HALF_UP
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional, List, Dict, Any
import uuid

from sqlalchemy import select, desc
from sqlalchemy.orm import Session

from models import (
    Recipe,
    RawMaterial,
    StockBatch,
    MenuItem,
    ItemPortion,
    ChannelPricing,
    OutletPricingOverride,
)
from services.recipe_engine import explode_recipe_bom
from services.unit_converter import convert_quantity

logger = logging.getLogger(__name__)


def get_material_authoritative_unit_cost(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    raw_material_id: uuid.UUID,
) -> Decimal:
    """
    Finds the authoritative unit cost for a raw material:
    1. Latest active stock batch unit cost
    2. Fallback to latest received batch unit cost
    3. Fallback to raw_material.standard_cost or cost_per_unit
    """
    # 1. Latest active batch
    active_batch = session.scalars(
        select(StockBatch)
        .where(
            StockBatch.tenant_id == tenant_id,
            StockBatch.outlet_id == outlet_id,
            StockBatch.raw_material_id == raw_material_id,
            StockBatch.status == "ACTIVE",
            StockBatch.remaining_quantity > Decimal("0.000"),
        )
        .order_by(desc(StockBatch.received_at), desc(StockBatch.created_at))
    ).first()
    if active_batch and active_batch.unit_cost is not None:
        return Decimal(str(active_batch.unit_cost))

    # 2. Latest batch regardless of status
    latest_batch = session.scalars(
        select(StockBatch)
        .where(
            StockBatch.tenant_id == tenant_id,
            StockBatch.outlet_id == outlet_id,
            StockBatch.raw_material_id == raw_material_id,
        )
        .order_by(desc(StockBatch.received_at), desc(StockBatch.created_at))
    ).first()
    if latest_batch and latest_batch.unit_cost is not None:
        return Decimal(str(latest_batch.unit_cost))

    # 3. Fallback to raw material master cost
    rm = session.get(RawMaterial, raw_material_id)
    if rm and rm.cost_per_unit is not None:
        return Decimal(str(rm.cost_per_unit))

    return Decimal("0.0000")


def calculate_recipe_cost(
    session: Session,
    recipe: Recipe,
    scale_factor: Decimal = Decimal("1.000"),
) -> Dict[str, Any]:
    """
    Explodes the recipe BOM and computes the total authoritative recipe cost.
    Returns:
    {
        "recipe_id": str,
        "version": int,
        "total_cost": Decimal,
        "ingredients": [
            {
                "raw_material_id": str,
                "name": str,
                "quantity": Decimal,
                "unit": str,
                "unit_cost": Decimal,
                "extended_cost": Decimal,
            }
        ]
    }
    """
    exploded = explode_recipe_bom(session, recipe, scale_factor)
    total_cost = Decimal("0.00")
    ingredients_detail = []

    for item in exploded:
        rm: RawMaterial = item["raw_material"]
        qty: Decimal = item["quantity"]
        unit_cost = get_material_authoritative_unit_cost(
            session=session,
            tenant_id=recipe.tenant_id,
            outlet_id=recipe.outlet_id,
            raw_material_id=rm.id,
        )
        extended = (qty * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_cost += extended

        ingredients_detail.append({
            "raw_material_id": str(rm.id),
            "name": rm.name,
            "quantity": qty,
            "unit": item["unit"],
            "unit_cost": unit_cost,
            "extended_cost": extended,
            "wastage_pct": item["wastage_pct"],
        })

    return {
        "recipe_id": str(recipe.id),
        "version": recipe.version,
        "total_cost": total_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "ingredients": ingredients_detail,
    }


def get_authoritative_selling_price(
    session: Session,
    menu_item_id: uuid.UUID,
    portion_id: Optional[uuid.UUID] = None,
    channel: str = "dine_in",
    outlet_id: Optional[uuid.UUID] = None,
) -> Decimal:
    """
    Resolves authoritative selling price following Gate 3A.1 precedence hierarchy:
    1. Outlet pricing override
    2. Channel pricing override
    3. Item portion price
    4. Base menu item price
    """
    # 1. Outlet override
    if outlet_id:
        out_override = session.scalars(
            select(OutletPricingOverride).where(
                OutletPricingOverride.outlet_id == outlet_id,
                OutletPricingOverride.menu_item_id == menu_item_id,
                OutletPricingOverride.is_active.is_(True),
            )
        ).first()
        if out_override and out_override.price is not None:
            return Decimal(str(out_override.price))

    # 2. Channel pricing
    if channel and channel != "dine_in":
        ch_pricing = session.scalars(
            select(ChannelPricing).where(
                ChannelPricing.menu_item_id == menu_item_id,
                ChannelPricing.channel == channel,
                ChannelPricing.is_active.is_(True),
            )
        ).first()
        if ch_pricing and ch_pricing.price is not None:
            return Decimal(str(ch_pricing.price))

    # 3. Item portion price
    if portion_id:
        portion = session.get(ItemPortion, portion_id)
        if portion and portion.price is not None:
            return Decimal(str(portion.price))

    # 4. Base menu item price
    mi = session.get(MenuItem, menu_item_id)
    if mi and mi.price is not None:
        return Decimal(str(mi.price))

    return Decimal("0.00")


def compute_food_cost_metrics(
    recipe_cost: Decimal,
    selling_price: Decimal,
) -> Dict[str, Decimal]:
    """
    Computes food cost percentage and contribution margin.
    Food Cost % = (Recipe Cost / Selling Price) * 100
    Contribution Margin = Selling Price - Recipe Cost
    """
    if selling_price > Decimal("0.00"):
        food_cost_pct = ((recipe_cost / selling_price) * Decimal("100.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        food_cost_pct = Decimal("0.00")

    margin = (selling_price - recipe_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return {
        "recipe_cost": recipe_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "selling_price": selling_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "food_cost_pct": food_cost_pct,
        "contribution_margin": margin,
    }


def generate_menu_engineering_matrix(
    session: Session,
    tenant_id: uuid.UUID,
    outlet_id: uuid.UUID,
    channel: str = "dine_in",
) -> List[Dict[str, Any]]:
    """
    Generates factual menu engineering matrix for all active recipes in the tenant/outlet.
    """
    active_recipes = session.scalars(
        select(Recipe).where(
            Recipe.tenant_id == tenant_id,
            Recipe.outlet_id == outlet_id,
            Recipe.is_active.is_(True),
            Recipe.menu_item_id.isnot(None),
        )
    ).all()

    matrix = []
    for rcp in active_recipes:
        mi = rcp.menu_item or session.get(MenuItem, rcp.menu_item_id)
        if not mi:
            continue

        cost_info = calculate_recipe_cost(session, rcp)
        recipe_cost = cost_info["total_cost"]
        selling_price = get_authoritative_selling_price(
            session=session,
            menu_item_id=rcp.menu_item_id,
            portion_id=rcp.portion_id,
            channel=channel,
            outlet_id=outlet_id,
        )

        metrics = compute_food_cost_metrics(recipe_cost, selling_price)

        matrix.append({
            "menu_item_id": str(mi.id),
            "item_name": mi.name,
            "recipe_id": str(rcp.id),
            "recipe_version": rcp.version,
            "portion_id": str(rcp.portion_id) if rcp.portion_id else None,
            "portion_name": rcp.portion.name if rcp.portion else "Standard",
            "channel": channel,
            "selling_price": float(metrics["selling_price"]),
            "recipe_cost": float(metrics["recipe_cost"]),
            "food_cost_pct": float(metrics["food_cost_pct"]),
            "contribution_margin": float(metrics["contribution_margin"]),
        })

    return matrix
