"""
JayaAI Intelligence & Automation Blueprint:
Exposes grounded read-only analytics, action preview & confirmation,
demand forecasting, BCG menu matrix, predictive churn, and voice POS staging.
"""
from __future__ import annotations
import uuid
from flask import Blueprint, request, jsonify
from sqlalchemy import select

import db
from services.jaya_ai_query_engine import JayaAIQueryEngine, UnsafeQueryError
from services.jaya_ai_action_engine import JayaAIActionEngine
from services.ai_intelligence_engines import (
    AIDemandForecaster, AIMenuEngineeringEngine, AICustomerIntelligenceEngine, AIMarketBasketEngine
)
from services.voice_pos_engine import VoicePOSEngine
from auth import require_auth
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context

jaya_ai_bp = Blueprint("jaya_ai", __name__, url_prefix="/api/v1/ai")


# =============================================================================
# 1. READ + EXPLAIN GROUNDED RESTAURANT INTELLIGENCE
# =============================================================================

@jaya_ai_bp.route("/query", methods=["POST"])
@require_auth
def execute_ai_query():
    data = request.get_json() or {}
    query_text = data.get("query")
    if not query_text:
        return jsonify({"error": "query string is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        try:
            result = JayaAIQueryEngine.execute_analytics_query(
                session=session,
                natural_query=query_text,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            return jsonify(result), 200
        except UnsafeQueryError as u_err:
            return jsonify({"error": u_err.message}), 403
        except Exception as ex:
            return jsonify({"error": str(ex)}), 500


# =============================================================================
# 2. ACTION MODE (READ -> EXPLAIN -> PREVIEW -> CONFIRM -> EXECUTE)
# =============================================================================

@jaya_ai_bp.route("/action/preview", methods=["POST"])
@require_auth
def preview_action():
    data = request.get_json() or {}
    action_type = data.get("action_type")
    params = data.get("params", {})
    reason = data.get("reason")

    if not action_type:
        return jsonify({"error": "action_type is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID
    actor_id = getattr(ctx, "actor_id", None) if ctx else None

    with db.get_db() as session:
        try:
            log = JayaAIActionEngine.preview_action(
                session=session,
                action_type=action_type,
                params=params,
                actor_id=actor_id,
                reason=reason,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            session.commit()

            return jsonify({
                "action_id": log.action_id,
                "action_type": log.action_type,
                "status": log.status,
                "preview_data": log.preview_data,
                "instructions": "Review preview_data and send POST /api/v1/ai/action/confirm with action_id to execute.",
            }), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@jaya_ai_bp.route("/action/confirm", methods=["POST"])
@require_auth
def confirm_action():
    data = request.get_json() or {}
    action_id = data.get("action_id")
    if not action_id:
        return jsonify({"error": "action_id is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    actor_id = getattr(ctx, "actor_id", None) if ctx else None

    with db.get_db() as session:
        try:
            res = JayaAIActionEngine.confirm_and_execute(
                session=session,
                action_id=action_id,
                actor_id=actor_id,
                tenant_id=tenant_id,
            )
            session.commit()
            return jsonify(res), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@jaya_ai_bp.route("/action/rollback", methods=["POST"])
@require_auth
def rollback_action():
    data = request.get_json() or {}
    action_id = data.get("action_id")
    if not action_id:
        return jsonify({"error": "action_id is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    actor_id = getattr(ctx, "actor_id", None) if ctx else None

    with db.get_db() as session:
        try:
            res = JayaAIActionEngine.rollback_action(
                session=session,
                action_id=action_id,
                actor_id=actor_id,
                tenant_id=tenant_id,
            )
            session.commit()
            return jsonify(res), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


# =============================================================================
# 3. AI INTELLIGENCE DASHBOARD ENDPOINTS
# =============================================================================

@jaya_ai_bp.route("/forecast", methods=["GET"])
@require_auth
def get_demand_forecast():
    days = int(request.args.get("days", 7))
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        forecasts = AIDemandForecaster.generate_demand_forecast(
            session=session,
            forecast_days_ahead=days,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        session.commit()

        return jsonify({
            "forecast_days": days,
            "forecasts": [
                {
                    "forecast_date": f.forecast_date.strftime("%Y-%m-%d"),
                    "predicted_order_volume": float(f.predicted_value),
                    "confidence_lower": float(f.confidence_lower),
                    "confidence_upper": float(f.confidence_upper),
                    "model": f.model_version,
                }
                for f in forecasts
            ]
        }), 200


@jaya_ai_bp.route("/menu-matrix", methods=["GET"])
@require_auth
def get_menu_matrix():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        matrix = AIMenuEngineeringEngine.calculate_bcg_matrix(
            session=session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        session.commit()

        return jsonify({
            "items_analyzed": len(matrix),
            "quadrant_breakdown": {
                "stars": [m.item_name for m in matrix if m.quadrant == "STAR"],
                "plowhorses": [m.item_name for m in matrix if m.quadrant == "PLOWHORSE"],
                "puzzles": [m.item_name for m in matrix if m.quadrant == "PUZZLE"],
                "dogs": [m.item_name for m in matrix if m.quadrant == "DOG"],
            },
            "matrix": [
                {
                    "item_name": m.item_name,
                    "sales_volume": m.sales_volume,
                    "total_revenue": float(m.total_revenue),
                    "gross_profit": float(m.gross_profit),
                    "quadrant": m.quadrant,
                    "recommended_action": m.recommended_action,
                }
                for m in matrix
            ]
        }), 200


@jaya_ai_bp.route("/churn-risks", methods=["GET"])
@require_auth
def get_churn_risks():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID

    with db.get_db() as session:
        risks = AICustomerIntelligenceEngine.compute_churn_risks(session, tenant_id)
        session.commit()

        return jsonify({
            "evaluated_customers": len(risks),
            "high_risk_count": sum(1 for r in risks if r.risk_tier in ["HIGH", "CRITICAL"]),
            "risks": [
                {
                    "customer_id": str(r.customer_id),
                    "churn_probability": r.churn_probability,
                    "days_inactive": r.days_since_last_order,
                    "risk_tier": r.risk_tier,
                    "suggested_voucher": r.suggested_voucher_code,
                }
                for r in risks
            ]
        }), 200


@jaya_ai_bp.route("/upsell-rules", methods=["GET"])
@require_auth
def get_upsell_rules():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        rules = AIMarketBasketEngine.build_upsell_rules(session, tenant_id, outlet_id)
        session.commit()

        return jsonify({
            "rules_count": len(rules),
            "upsell_rules": [
                {
                    "antecedent": r.antecedent_items,
                    "consequent": r.consequent_items,
                    "support": r.support,
                    "confidence": r.confidence,
                    "lift": r.lift,
                    "suggestion_phrase": r.suggested_upsell_phrase,
                }
                for r in rules
            ]
        }), 200


# =============================================================================
# 4. VOICE POS STAGING
# =============================================================================

@jaya_ai_bp.route("/voice-pos/stage", methods=["POST"])
@require_auth
def stage_voice_order():
    data = request.get_json() or {}
    speech_text = data.get("speech_text")
    if not speech_text:
        return jsonify({"error": "speech_text is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID
    actor_id = getattr(ctx, "actor_id", None) if ctx else None

    with db.get_db() as session:
        staged = VoicePOSEngine.parse_and_stage_voice_command(
            session=session,
            voice_text=speech_text,
            waiter_id=actor_id,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify(staged), 200
