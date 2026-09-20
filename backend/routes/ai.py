"""
JayaAI API Routes — Phase 4

Exposes:
  GET  /api/ai/forecast          — Sales & footfall forecasting
  GET  /api/ai/churn-risk        — At-risk customer list
  POST /api/ai/compute-churn     — Trigger churn score recomputation
  POST /api/ai/query             — NL-to-SQL restaurant intelligence
  GET  /api/ai/menu-performance  — BCG menu performance matrix
  POST /api/ai/recommendations   — Smart cart upsell recommendations
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from db import get_db
from request_context import DEFAULT_OUTLET_ID, get_current_context
from services.jaya_ai import ChurnPredictor, NLRestaurantIntelligence, SalesForecaster
from services.menu_engineering import MenuEngineeringEngine

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")


def _get_outlet_id():
    ctx = get_current_context()
    return (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID


# ---------------------------------------------------------------------------
# Sales Forecasting
# ---------------------------------------------------------------------------

@ai_bp.get("/forecast")
def sales_forecast():
    """7-day ahead sales forecast using Holt's double exponential smoothing."""
    horizon = int(request.args.get("days", 7))
    horizon = min(max(horizon, 1), 30)
    outlet_id = _get_outlet_id()
    with get_db() as db:
        forecasts = SalesForecaster.forecast(db, outlet_id=outlet_id, horizon_days=horizon)
    return jsonify({"forecasts": forecasts, "outlet_id": str(outlet_id)}), 200


# ---------------------------------------------------------------------------
# Churn Risk
# ---------------------------------------------------------------------------

@ai_bp.get("/churn-risk")
def churn_risk():
    """Returns customers at high churn risk (score >= threshold)."""
    threshold = float(request.args.get("threshold", 0.6))
    limit = int(request.args.get("limit", 50))
    with get_db() as db:
        customers = ChurnPredictor.get_at_risk_customers(db, threshold=threshold, limit=limit)
    return jsonify({"customers": customers, "threshold": threshold}), 200


@ai_bp.post("/compute-churn")
def compute_churn():
    """Triggers a full churn score recomputation for all customers."""
    with get_db() as db:
        updated = ChurnPredictor.compute_churn_scores(db)
        db.commit()
    return jsonify({"updated": updated, "status": "complete"}), 200


# ---------------------------------------------------------------------------
# NL-to-SQL Intelligence
# ---------------------------------------------------------------------------

@ai_bp.post("/query")
def nl_query():
    """
    Accepts a natural language query about the restaurant and returns data.
    Body: { "query": "Top 5 selling items last week" }
    """
    body = request.get_json(silent=True) or {}
    nl = body.get("query", "").strip()
    if not nl:
        return jsonify({"error": "query is required"}), 400

    with get_db() as db:
        result = NLRestaurantIntelligence.execute_nl_query(db, nl)

    return jsonify(result), 200 if result.get("success") else 422


# ---------------------------------------------------------------------------
# Menu Performance
# ---------------------------------------------------------------------------

@ai_bp.get("/menu-performance")
def menu_performance():
    """BCG star/plow-horse/puzzle/dog classification of menu items."""
    days = int(request.args.get("days", 30))
    with get_db() as db:
        items = MenuEngineeringEngine.get_menu_performance(db, days=days)
    return jsonify({"items": items, "days": days}), 200


# ---------------------------------------------------------------------------
# Smart Upsell Recommendations
# ---------------------------------------------------------------------------

@ai_bp.post("/recommendations")
def get_recommendations():
    """
    Returns smart upsell recommendations based on current cart contents.
    Body: { "cart_item_ids": ["uuid1", "uuid2"] }
    """
    body = request.get_json(silent=True) or {}
    cart_item_ids = [str(i) for i in body.get("cart_item_ids", [])]
    top_n = int(body.get("top_n", 5))

    if not cart_item_ids:
        return jsonify({"recommendations": []}), 200

    # Refresh co-occurrence if stale (in production this is done by APScheduler)
    from services.menu_engineering import _last_computed
    if _last_computed is None:
        from datetime import timezone
        from datetime import datetime
        with get_db() as db:
            MenuEngineeringEngine.compute_co_occurrence(db)

    with get_db() as db:
        recs = MenuEngineeringEngine.get_recommendations(
            cart_item_ids=cart_item_ids,
            top_n=top_n,
            session=db,
        )

    return jsonify({"recommendations": recs}), 200
