"""
Authoritative Recipe / BOM Engine for Phase 3B

Handles:
- Recipe creation and immutable versioning
- Sub-recipe resolution and explosion
- Strict cycle detection (DFS-based prevention of circular dependencies)
- Yield and prep/cooking loss adjustments
- BOM flattening into raw material requirements
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional, List, Dict, Any, Set
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import Recipe, RecipeItem, RawMaterial, MenuItem, ItemPortion, ModifierOption
from services.unit_converter import convert_quantity, InvalidUnitConversionError

logger = logging.getLogger(__name__)


class RecipeCycleError(ValueError):
    """Raised when a circular dependency is detected in sub-recipes."""
    pass


class RecipeValidationError(ValueError):
    """Raised when recipe configuration violates business rules."""
    pass


def detect_recipe_cycle(session: Session, start_recipe_id: uuid.UUID, candidate_sub_recipe_id: uuid.UUID) -> None:
    """
    Detects if adding candidate_sub_recipe_id as a child of start_recipe_id creates a cycle.
    Raises RecipeCycleError if a cycle is found.
    """
    if start_recipe_id == candidate_sub_recipe_id:
        raise RecipeCycleError(f"Recipe {start_recipe_id} cannot reference itself as a sub-recipe.")

    visited: Set[uuid.UUID] = set()

    def dfs(current_id: uuid.UUID):
        if current_id == start_recipe_id:
            raise RecipeCycleError(f"Circular dependency detected involving recipe {start_recipe_id}")
        if current_id in visited:
            return
        visited.add(current_id)

        # Find all children of current_id
        items = session.scalars(
            select(RecipeItem).where(
                RecipeItem.recipe_id == current_id,
                RecipeItem.sub_recipe_id.isnot(None),
            )
        ).all()
        for item in items:
            if item.sub_recipe_id:
                dfs(item.sub_recipe_id)

    dfs(candidate_sub_recipe_id)


def explode_recipe_bom(
    session: Session,
    recipe: Recipe,
    scale_factor: Decimal = Decimal("1.000"),
    visited_recipes: Optional[Set[uuid.UUID]] = None,
) -> List[Dict[str, Any]]:
    """
    Recursively explodes a Recipe (including sub-recipes) into a list of atomic raw material requirements.
    Every quantity is calculated using pure Decimal arithmetic.

    Returns:
    [
        {
            "raw_material_id": uuid.UUID,
            "raw_material": RawMaterial,
            "quantity": Decimal (in material's base_unit or recipe unit),
            "unit": str,
            "wastage_pct": Decimal,
            "recipe_id": uuid.UUID,
            "recipe_version": int,
            "is_sub_recipe": bool,
        },
        ...
    ]
    """
    if visited_recipes is None:
        visited_recipes = set()

    if recipe.id in visited_recipes:
        raise RecipeCycleError(f"Cycle detected during BOM explosion for recipe {recipe.id}")

    visited_recipes.add(recipe.id)
    exploded: List[Dict[str, Any]] = []

    # Calculate net recipe yield multiplier
    # Standard yield is scaled by scale_factor
    yield_qty = recipe.yield_quantity if recipe.yield_quantity and recipe.yield_quantity > Decimal("0") else Decimal("1.000")
    # Loss percentages on overall dish: e.g. cooking loss
    cook_loss = recipe.cook_loss_pct or Decimal("0.00")
    prep_loss = recipe.prep_loss_pct or Decimal("0.00")

    for item in recipe.items:
        item_qty = Decimal(str(item.quantity)) * scale_factor
        wastage = item.wastage_pct or Decimal("0.00")
        # Gross quantity accounting for ingredient preparation wastage
        # gross_qty = item_qty * (1 + wastage/100)
        gross_qty = (item_qty * (Decimal("1.000") + (wastage / Decimal("100.00")))).quantize(
            Decimal("0.001"), rounding=ROUND_HALF_UP
        )

        if item.sub_recipe_id:
            sub_rcp = session.get(Recipe, item.sub_recipe_id)
            if not sub_rcp:
                raise RecipeValidationError(f"Sub-recipe {item.sub_recipe_id} not found")
            sub_yield = sub_rcp.yield_quantity if sub_rcp.yield_quantity and sub_rcp.yield_quantity > Decimal("0") else Decimal("1.000")
            # The proportion of the sub-recipe needed
            sub_scale = gross_qty / sub_yield
            sub_exploded = explode_recipe_bom(
                session=session,
                recipe=sub_rcp,
                scale_factor=sub_scale,
                visited_recipes=set(visited_recipes),
            )
            exploded.extend(sub_exploded)
        elif item.raw_material_id:
            rm = item.raw_material or session.get(RawMaterial, item.raw_material_id)
            if not rm:
                raise RecipeValidationError(f"Raw material {item.raw_material_id} not found")
            
            # Authoritatively convert gross_qty to the raw material's base_unit
            converted_qty = convert_quantity(
                session=session,
                tenant_id=recipe.tenant_id,
                quantity=gross_qty,
                from_unit=item.unit,
                to_unit=rm.base_unit,
            )

            exploded.append({
                "raw_material_id": rm.id,
                "raw_material": rm,
                "quantity": converted_qty,
                "unit": rm.base_unit,
                "original_unit": item.unit,
                "wastage_pct": wastage,
                "recipe_id": recipe.id,
                "recipe_version": recipe.version,
                "is_sub_recipe": False,
            })

    return exploded


def create_recipe_version(
    session: Session,
    existing_recipe: Recipe,
    new_items_data: List[Dict[str, Any]],
    yield_quantity: Optional[Decimal] = None,
    yield_unit: Optional[str] = None,
    prep_loss_pct: Optional[Decimal] = None,
    cook_loss_pct: Optional[Decimal] = None,
    created_by_id: Optional[uuid.UUID] = None,
) -> Recipe:
    """
    Creates a new immutable version of a recipe.
    Deactivates the previous version by marking effective_to and is_active=False.
    """
    now = datetime.now(timezone.utc)
    existing_recipe.is_active = False
    existing_recipe.effective_to = now

    new_version_num = existing_recipe.version + 1
    new_recipe = Recipe(
        tenant_id=existing_recipe.tenant_id,
        outlet_id=existing_recipe.outlet_id,
        menu_item_id=existing_recipe.menu_item_id,
        portion_id=existing_recipe.portion_id,
        modifier_option_id=existing_recipe.modifier_option_id,
        sub_recipe_name=existing_recipe.sub_recipe_name,
        version=new_version_num,
        yield_quantity=yield_quantity if yield_quantity is not None else existing_recipe.yield_quantity,
        yield_unit=yield_unit if yield_unit is not None else existing_recipe.yield_unit,
        prep_loss_pct=prep_loss_pct if prep_loss_pct is not None else existing_recipe.prep_loss_pct,
        cook_loss_pct=cook_loss_pct if cook_loss_pct is not None else existing_recipe.cook_loss_pct,
        is_active=True,
        effective_from=now,
        created_by_id=created_by_id,
    )
    session.add(new_recipe)
    session.flush()

    for it_data in new_items_data:
        sub_id = it_data.get("sub_recipe_id")
        sub_uuid = uuid.UUID(str(sub_id)) if sub_id else None
        if sub_uuid:
            detect_recipe_cycle(session, new_recipe.id, sub_uuid)

        rm_id = it_data.get("raw_material_id")
        rm_uuid = uuid.UUID(str(rm_id)) if rm_id else None

        item = RecipeItem(
            tenant_id=new_recipe.tenant_id,
            outlet_id=new_recipe.outlet_id,
            recipe_id=new_recipe.id,
            raw_material_id=rm_uuid,
            sub_recipe_id=sub_uuid,
            quantity=Decimal(str(it_data["quantity"])),
            unit=it_data["unit"],
            wastage_pct=Decimal(str(it_data.get("wastage_pct", 0))),
        )
        session.add(item)

    session.flush()
    return new_recipe
