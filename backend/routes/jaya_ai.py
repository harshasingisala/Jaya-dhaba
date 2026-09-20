"""
JayaAI Intelligence & Automation Blueprint:
Exposes grounded read-only analytics, explain mode, action preview & confirmation,
demand forecasting, BCG menu matrix, predictive churn, and voice POS staging.
Strictly guarantees:
1. READ -> EXPLAIN -> PREVIEW -> CONFIRM -> EXECUTE pipeline
2. AI actions never bypass RBAC authorization (non-managers cannot execute mutations)
3. Estimated financial figures are explicitly flagged, never labeled exact
"""
from __future__ import annotations
import uuid
from flask import Blueprint, request, jsonify, g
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


@jaya_ai_bp.route("/explain", methods=["POST"])
@require_auth
def explain_ai_metric():
    data = request.get_json() or {}
    topic_or_query = data.get("topic") or data.get("query")
    if not topic_or_query:
        return jsonify({"error": "topic or query string is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        try:
            explanation = JayaAIQueryEngine.explain_query_or_metric(
                session=session,
                topic_or_query=topic_or_query,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            return jsonify(explanation), 200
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
    actor_id = getattr(ctx, "actor_id", None) or (getattr(g, "current_user", {}).get("id"))
    actor_role = getattr(ctx, "role", None) or (getattr(g, "current_user", {}).get("role", "manager"))

    with db.get_db() as session:
        try:
            log = JayaAIActionEngine.preview_action(
                session=session,
                action_type=action_type,
                params=params,
                actor_id=uuid.UUID(str(actor_id)) if actor_id else None,
                actor_role=actor_role,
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
@jaya_ai_bp.route("/action/execute", methods=["POST"])
@require_auth
def confirm_action():
    data = request.get_json() or {}
    action_id = data.get("action_id")
    if not action_id:
        return jsonify({"error": "action_id is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    actor_id = getattr(ctx, "actor_id", None) or (getattr(g, "current_user", {}).get("id"))
    actor_role = getattr(ctx, "role", None) or (getattr(g, "current_user", {}).get("role", "waiter"))
    permissions = getattr(ctx, "permissions", None) or (getattr(g, "current_user", {}).get("permissions", []))

    with db.get_db() as session:
        try:
            res = JayaAIActionEngine.confirm_and_execute(
                session=session,
                action_id=action_id,
                actor_id=uuid.UUID(str(actor_id)) if actor_id else None,
                actor_role=actor_role,
                permissions=permissions,
                tenant_id=tenant_id,
            )
            session.commit()
            return jsonify(res), 200
        except PermissionError as p_err:
            return jsonify({"error": str(p_err)}), 403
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
    actor_id = getattr(ctx, "actor_id", None) or (getattr(g, "current_user", {}).get("id"))
    actor_role = getattr(ctx, "role", None) or (getattr(g, "current_user", {}).get("role", "waiter"))
    permissions = getattr(ctx, "permissions", None) or (getattr(g, "current_user", {}).get("permissions", []))

    with db.get_db() as session:
        try:
            res = JayaAIActionEngine.rollback_action(
                session=session,
                action_id=action_id,
                actor_id=uuid.UUID(str(actor_id)) if actor_id else None,
                actor_role=actor_role,
                permissions=permissions,
                tenant_id=tenant_id,
            )
            session.commit()
            return jsonify(res), 200
        except PermissionError as p_err:
            return jsonify({"error": str(p_err)}), 403
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@jaya_ai_bp.route("/action/logs", methods=["GET"])
@require_auth
def list_action_logs():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else None
    status = request.args.get("status")
    limit = int(request.args.get("limit", 50))

    with db.get_db() as session:
        logs = JayaAIActionEngine.list_action_logs(
            session=session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            status=status,
            limit=limit,
        )
        return jsonify({"action_logs": logs}), 200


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
    actor_id = getattr(ctx, "actor_id", None) or (getattr(g, "current_user", {}).get("id"))

    with db.get_db() as session:
        staged = VoicePOSEngine.parse_and_stage_voice_command(
            session=session,
            voice_text=speech_text,
            waiter_id=uuid.UUID(str(actor_id)) if actor_id else None,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify(staged), 200
