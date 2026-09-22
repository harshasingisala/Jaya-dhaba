"""
chat.py — REST and SSE Routes for Jaya Customer AI Concierge.

Endpoints:
- POST /api/chat (SSE streaming or JSON response with first-chunk [[STAFF_ALERT]] stripping)
- POST /api/jaya-concierge (JSON compatibility alias)
- GET /api/chat/escalations (Staff view for active customer alerts)
- POST /api/chat/escalations/<id>/resolve (Staff resolution workflow)
- GET /api/chat/status (Health and readiness probe)
"""

from __future__ import annotations

import os
import threading
from typing import Dict, Any, List

from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    request,
)
from flask_jwt_extended import jwt_required, get_jwt_identity

import db
from audit import audit
from request_context import get_current_context, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
from services.chat_service import generate_jaya_response, stream_jaya_response
from services.chat_escalation_service import list_escalations, resolve_escalation

bp = Blueprint("chat", __name__, url_prefix="/api")


def _save_chat_turn(db_url: str, session_id: str, user_message: str, assistant_reply: str):
    """Asynchronously records customer and assistant chat turns in chat_log."""
    try:
        with db.transaction(db_url) as conn:
            now = db.utc_now()
            conn.execute(
                """
                INSERT INTO chat_log (session_id, role, message, created_at)
                VALUES (?, 'user', ?, ?)
                """,
                (session_id, user_message, now),
            )
            conn.execute(
                """
                INSERT INTO chat_log (session_id, role, message, created_at)
                VALUES (?, 'assistant', ?, ?)
                """,
                (session_id, assistant_reply, now),
            )
            audit(
                conn,
                "chat.response",
                "chat",
                session_id,
                {"chars": len(assistant_reply)},
            )
    except Exception as log_err:
        pass



@bp.route("/chat", methods=["POST"])
@bp.route("/jaya-concierge", methods=["POST"])
def chat_endpoint():
    """Handles both streaming SSE and JSON requests for the customer chatbot."""
    data: Dict[str, Any] = request.get_json(silent=True) or {}

    raw_message = data.get("message")
    if not isinstance(raw_message, str) or not raw_message.strip():
        return jsonify({"error": "message required", "success": False}), 400

    message = raw_message.strip()[:2000]
    session_id = str(data.get("session_id") or data.get("sessionId") or "guest-session")[:120]
    table_no = data.get("table_no") or data.get("tableNo")
    cart_data = data.get("cart") or data.get("order_state") or data.get("orderState")

    # History normalization (supports both 'history' and 'conversation_history')
    raw_history = data.get("conversation_history") or data.get("history") or []
    normalized_history: List[Dict[str, str]] = []
    if isinstance(raw_history, list):
        for item in raw_history[-15:]:
            if isinstance(item, dict):
                role = item.get("role")
                content = item.get("content") or item.get("text")
                if role in {"user", "assistant", "model"} and isinstance(content, str):
                    normalized_history.append({
                        "role": "user" if role == "user" else "assistant",
                        "content": content.strip()[:1500],
                    })

    # Tenancy context resolution
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    # Streaming detection: Header Accept text/event-stream or explicit stream flag or POST /api/chat by default
    wants_stream = (
        request.headers.get("Accept") == "text/event-stream"
        or data.get("stream") is True
        or (request.path.endswith("/chat") and data.get("stream") is not False)
    )

    if wants_stream:
        return Response(
            stream_jaya_response(
                message=message,
                history=normalized_history,
                session_id=session_id,
                cart_data=cart_data,
                table_no=table_no,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            ),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    # Standard JSON response
    response_data = generate_jaya_response(
        message=message,
        history=normalized_history,
        session_id=session_id,
        cart_data=cart_data,
        table_no=table_no,
        tenant_id=tenant_id,
        outlet_id=outlet_id,
    )

    db_url = current_app.config.get("DATABASE_URL")
    if session_id and db_url:
        threading.Thread(
            target=_save_chat_turn,
            args=(db_url, session_id, message, response_data["reply"]),
            daemon=True,
        ).start()

    return jsonify(response_data), 200


@bp.route("/chat/escalations", methods=["GET"])
def get_escalations():
    """Returns active and recent customer escalations for staff."""
    status_filter = request.args.get("status")
    limit = int(request.args.get("limit", 50))
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None)

    results = list_escalations(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        status_filter=status_filter,
        limit=limit,
    )
    return jsonify({"escalations": results, "count": len(results)}), 200


@bp.route("/chat/escalations/<int:escalation_id>/resolve", methods=["POST"])
def resolve_escalation_endpoint(escalation_id: int):
    """Allows staff or floor manager to acknowledge or resolve customer alert."""
    payload = request.get_json(silent=True) or {}
    notes = payload.get("notes") or payload.get("resolution_notes") or ""
    new_status = payload.get("status") or "resolved"

    resolved = resolve_escalation(
        escalation_id=escalation_id,
        notes=notes,
        new_status=new_status,
    )
    if not resolved:
        return jsonify({"error": "Escalation not found", "success": False}), 404

    return jsonify({"escalation": resolved, "success": True}), 200


@bp.route("/chat/status", methods=["GET"])
def chat_status():
    """Readiness probe for AI concierge services."""
    from services.chat_service import _GEMINI_MODEL
    has_gemini = bool(os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"))
    return jsonify({
        "status": "ready",
        "service": "Jaya Concierge",
        "engine": _GEMINI_MODEL if has_gemini else "grounded-fallback",
        "gemini_configured": has_gemini,
        "streaming_supported": True,
        "escalation_active": True,
    }), 200


@bp.route("/chat/recommendations", methods=["GET"])
def get_recommendations():
    """Returns smart curated dish recommendations for conversational chips."""
    from services.conversational_cart_service import get_smart_recommendations

    is_veg_param = request.args.get("is_veg")
    is_veg = None
    if is_veg_param is not None:
        is_veg = is_veg_param.lower() in {"true", "1", "yes"}

    category = request.args.get("category")
    limit = int(request.args.get("limit", 4))

    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    recommendations = get_smart_recommendations(
        category_preference=category,
        is_veg=is_veg,
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        limit=limit,
    )
    return jsonify({
        "recommendations": recommendations,
        "count": len(recommendations),
        "success": True,
    }), 200

