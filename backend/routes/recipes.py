from __future__ import annotations
"""
Authoritative Recipe, BOM and Menu Engineering Routes for Phase 3B

Provides APIs for:
- Recipe creation and immutable versioning
- Sub-recipe linkages with cycle prevention
- Recipe explosion and BOM costing
- Menu engineering matrix and food cost calculation
"""


from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Optional
import uuid
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request, g
from sqlalchemy import select, desc
import db
from auth import require_role
from audit import audit
from models import (
    Recipe,
    RecipeItem,
    MenuItem,
    ItemPortion,
    ModifierOption,
    RawMaterial,
)
from request_context import get_current_context, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.recipe_engine import (
    detect_recipe_cycle,
    create_recipe_version,
    explode_recipe_bom,
    RecipeCycleError,
    RecipeValidationError,
)
from services.food_cost_engine import (
    calculate_recipe_cost,
    get_authoritative_selling_price,
    compute_food_cost_metrics,
    generate_menu_engineering_matrix,
)

logger = logging.getLogger(__name__)

bp = Blueprint("recipes", __name__, url_prefix="/api/recipes")


def get_tenant_and_outlet() -> tuple[uuid.UUID, uuid.UUID]:
    ctx = get_current_context()
    t_id = getattr(g, "tenant_id", None) or (ctx.tenant_id if ctx else DEFAULT_TENANT_ID)
    o_id = getattr(g, "outlet_id", None) or (ctx.outlet_id if ctx else DEFAULT_OUTLET_ID)
    return uuid.UUID(str(t_id)), uuid.UUID(str(o_id))


@bp.route("", methods=["GET"])
@require_role("staff")
def list_recipes():
    t_id, o_id = get_tenant_and_outlet()
    menu_item_id = request.args.get("menu_item_id")
    portion_id = request.args.get("portion_id")
    is_active = request.args.get("is_active")

    session = db.db_session()
    try:
        stmt = select(Recipe).where(
            Recipe.tenant_id == t_id,
            Recipe.outlet_id == o_id,
        )
        if menu_item_id:
            stmt = stmt.where(Recipe.menu_item_id == uuid.UUID(menu_item_id))
        if portion_id:
            stmt = stmt.where(Recipe.portion_id == uuid.UUID(portion_id))
        if is_active is not None:
            stmt = stmt.where(Recipe.is_active == (is_active.lower() in ("true", "1")))

        stmt = stmt.order_by(desc(Recipe.created_at))
        recipes = session.scalars(stmt).all()
        return jsonify({
            "status": "success",
            "data": [r.to_dict() for r in recipes],
        }), 200
    finally:
        session.close()


@bp.route("", methods=["POST"])
@require_role("manager")
def create_recipe():
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    items_data = data.get("items") or []

    menu_item_id = data.get("menu_item_id")
    portion_id = data.get("portion_id")
    modifier_option_id = data.get("modifier_option_id")
    sub_recipe_name = data.get("sub_recipe_name")

    if not menu_item_id and not modifier_option_id and not sub_recipe_name:
        return jsonify({
            "status": "error",
            "message": "Either menu_item_id, modifier_option_id, or sub_recipe_name is required"
        }), 400

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        rcp = Recipe(
            tenant_id=t_id,
            outlet_id=o_id,
            menu_item_id=uuid.UUID(menu_item_id) if menu_item_id else None,
            portion_id=uuid.UUID(portion_id) if portion_id else None,
            modifier_option_id=uuid.UUID(modifier_option_id) if modifier_option_id else None,
            sub_recipe_name=sub_recipe_name,
            version=1,
            yield_quantity=Decimal(str(data.get("yield_quantity", "1.000"))),
            yield_unit=data.get("yield_unit", "serving"),
            prep_loss_pct=Decimal(str(data.get("prep_loss_pct", "0.00"))),
            cook_loss_pct=Decimal(str(data.get("cook_loss_pct", "0.00"))),
            is_active=True,
            created_by_id=actor_uuid,
        )
        session.add(rcp)
        session.flush()

        for it in items_data:
            sub_id = it.get("sub_recipe_id")
            sub_uuid = uuid.UUID(str(sub_id)) if sub_id else None
            if sub_uuid:
                detect_recipe_cycle(session, rcp.id, sub_uuid)

            rm_id = it.get("raw_material_id")
            rm_uuid = uuid.UUID(str(rm_id)) if rm_id else None

            qty = Decimal(str(it["quantity"]))
            if qty <= Decimal("0.000"):
                raise ValueError("Item quantity must be strictly positive")

            item = RecipeItem(
                tenant_id=t_id,
                outlet_id=o_id,
                recipe_id=rcp.id,
                raw_material_id=rm_uuid,
                sub_recipe_id=sub_uuid,
                quantity=qty,
                unit=it["unit"],
                wastage_pct=Decimal(str(it.get("wastage_pct", "0.00"))),
            )
            session.add(item)

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="recipe_created",
            entity_name="recipes",
            entity_id=str(rcp.id),
            details={
                "menu_item_id": str(rcp.menu_item_id) if rcp.menu_item_id else None,
                "version": rcp.version,
            },
        )
        session.commit()
        return jsonify({"status": "success", "data": rcp.to_dict()}), 201
    except (RecipeCycleError, RecipeValidationError, ValueError) as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to create recipe")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/costing-matrix", methods=["GET"])
@bp.route("/menu-engineering", methods=["GET"])
@require_role("staff")
def get_costing_matrix():
    t_id, o_id = get_tenant_and_outlet()
    channel = request.args.get("channel", "dine_in")
    session = db.db_session()
    try:
        matrix = generate_menu_engineering_matrix(
            session=session,
            tenant_id=t_id,
            outlet_id=o_id,
            channel=channel,
        )
        return jsonify({"status": "success", "data": matrix}), 200
    finally:
        session.close()


@bp.route("/<uuid:recipe_id>", methods=["GET"])
@require_role("staff")
def get_recipe(recipe_id: uuid.UUID):
    t_id, o_id = get_tenant_and_outlet()
    session = db.db_session()
    try:
        rcp = session.get(Recipe, recipe_id)
        if not rcp or rcp.tenant_id != t_id or rcp.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Recipe not found"}), 404

        cost_info = calculate_recipe_cost(session, rcp)
        res = rcp.to_dict()
        res["cost_analysis"] = cost_info
        return jsonify({"status": "success", "data": res}), 200
    finally:
        session.close()


@bp.route("/<uuid:recipe_id>/version", methods=["POST"])
@require_role("manager")
def bump_recipe_version(recipe_id: uuid.UUID):
    t_id, o_id = get_tenant_and_outlet()
    data = request.get_json() or {}
    new_items = data.get("items") or []

    actor_id = getattr(g, "user_id", None)
    actor_uuid = uuid.UUID(str(actor_id)) if actor_id else None

    session = db.db_session()
    try:
        existing = session.get(Recipe, recipe_id)
        if not existing or existing.tenant_id != t_id or existing.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Recipe not found"}), 404

        new_yield_qty = Decimal(str(data["yield_quantity"])) if "yield_quantity" in data else None
        new_yield_unit = data.get("yield_unit")
        new_prep_loss = Decimal(str(data["prep_loss_pct"])) if "prep_loss_pct" in data else None
        new_cook_loss = Decimal(str(data["cook_loss_pct"])) if "cook_loss_pct" in data else None

        new_recipe = create_recipe_version(
            session=session,
            existing_recipe=existing,
            new_items_data=new_items,
            yield_quantity=new_yield_qty,
            yield_unit=new_yield_unit,
            prep_loss_pct=new_prep_loss,
            cook_loss_pct=new_cook_loss,
            created_by_id=actor_uuid,
        )

        audit(
            session=session,
            tenant_id=t_id,
            actor_id=actor_uuid,
            event_type="recipe_version_bumped",
            entity_name="recipes",
            entity_id=str(new_recipe.id),
            details={"old_version": existing.version, "new_version": new_recipe.version},
        )
        session.commit()
        return jsonify({"status": "success", "data": new_recipe.to_dict()}), 201
    except (RecipeCycleError, RecipeValidationError, ValueError) as e:
        session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        session.rollback()
        logger.exception("Failed to bump recipe version")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        session.close()


@bp.route("/food-cost/<uuid:recipe_id>", methods=["GET"])
@require_role("staff")
def get_food_cost_detail(recipe_id: uuid.UUID):
    t_id, o_id = get_tenant_and_outlet()
    channel = request.args.get("channel", "dine_in")
    session = db.db_session()
    try:
        rcp = session.get(Recipe, uuid.UUID(recipe_id))
        if not rcp or rcp.tenant_id != t_id or rcp.outlet_id != o_id:
            return jsonify({"status": "error", "message": "Recipe not found"}), 404

        cost_info = calculate_recipe_cost(session, rcp)
        selling_price = Decimal("0.00")
        if rcp.menu_item_id:
            selling_price = get_authoritative_selling_price(
                session=session,
                menu_item_id=rcp.menu_item_id,
                portion_id=rcp.portion_id,
                channel=channel,
                outlet_id=o_id,
            )

        metrics = compute_food_cost_metrics(cost_info["total_cost"], selling_price)
        return jsonify({
            "status": "success",
            "data": {
                "recipe": rcp.to_dict(),
                "cost_analysis": cost_info,
                "metrics": {
                    "selling_price": float(metrics["selling_price"]),
                    "recipe_cost": float(metrics["recipe_cost"]),
                    "food_cost_pct": float(metrics["food_cost_pct"]),
                    "contribution_margin": float(metrics["contribution_margin"]),
                },
            }
        }), 200
    finally:
        session.close()
