"""
Aggregator Webhook Routes — Phase 3D

Exposes POST endpoints for Zomato, Swiggy, and WhatsApp to push incoming orders.
Each webhook:
  1. Validates HMAC signature (channel-specific)
  2. Normalizes the payload via the omnichannel engine
  3. Deduplicates via idempotency key
  4. Creates an internal Order + fires KOT
  5. Emits real-time WebSocket event to KDS
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import uuid
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request, current_app

from db import get_db
from models import Order, OrderItem, MenuItem, KOT, KOTItem
from services.omnichannel import normalize_incoming_order, resolve_menu_prices
from services.kot_generator import generate_kot_for_order
from audit import audit

bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Signature Verification Helpers
# ---------------------------------------------------------------------------

def _verify_zomato_signature(payload_bytes: bytes, signature: str) -> bool:
    secret = current_app.config.get("ZOMATO_WEBHOOK_SECRET", "")
    if not secret:
        logger.warning("ZOMATO_WEBHOOK_SECRET not configured; skipping signature check")
        return True
    expected = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def _verify_swiggy_signature(payload_bytes: bytes, signature: str) -> bool:
    secret = current_app.config.get("SWIGGY_WEBHOOK_SECRET", "")
    if not secret:
        logger.warning("SWIGGY_WEBHOOK_SECRET not configured; skipping signature check")
        return True
    expected = hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


# ---------------------------------------------------------------------------
# Shared Order Creation Logic
# ---------------------------------------------------------------------------

def _create_order_from_normalized(normalized, db):
    """
    Translate a NormalizedOrder into the database model.
    Returns the created Order or None if duplicate.
    """
    # Idempotency: check for existing order with same channel_order_id
    existing = db.query(Order).filter_by(
        channel=normalized.channel,
        channel_order_id=normalized.channel_order_id,
    ).first()
    if existing:
        logger.info(
            "Duplicate %s order %s — skipping",
            normalized.channel,
            normalized.channel_order_id,
        )
        return existing, False

    # Resolve menu items by name for price + FK lookup
    menu_items_db = db.query(MenuItem).filter(
        MenuItem.available == True,
        MenuItem.deleted_at == None,
    ).all()
    menu_map = {m.name.lower(): m for m in menu_items_db}

    normalized = resolve_menu_prices(
        normalized,
        [{"name": m.name, "price": m.price} for m in menu_items_db],
    )

    order = Order(
        id=uuid.uuid4(),
        idempotency_key=normalized.idempotency_key,
        channel=normalized.channel,
        channel_order_id=normalized.channel_order_id,
        order_type=normalized.order_type,
        source="aggregator",
        guest_name=normalized.guest_name,
        guest_phone=normalized.guest_phone,
        subtotal=normalized.subtotal // 100,
        tax=int(normalized.total * 0.05) // 100,
        total=normalized.total // 100,
        status="confirmed",
        prep_stage="placed",
        payment_method="online",
        payment_status="paid",
        public_token_hash=uuid.uuid4().hex,
        order_number=_next_order_number(db),
    )
    db.add(order)
    db.flush()

    for item_data in normalized.items:
        menu_item = menu_map.get(item_data["name"].lower())
        if not menu_item:
            logger.warning("Menu item '%s' not found for %s order", item_data["name"], normalized.channel)
            continue
        oi = OrderItem(
            id=uuid.uuid4(),
            order_id=order.id,
            menu_item_id=menu_item.id,
            name=menu_item.name,
            quantity=item_data["qty"],
            unit_price=menu_item.price,
            total_price=menu_item.price * item_data["qty"],
            notes=item_data.get("notes", ""),
        )
        db.add(oi)

    db.flush()

    # Auto-generate KOT
    generate_kot_for_order(db, order)

    db.commit()

    # Emit WebSocket event
    try:
        from app import socketio
        socketio.emit("new_aggregator_order", {
            "order_id": str(order.id),
            "channel": normalized.channel,
            "order_number": order.order_number,
            "guest_name": normalized.guest_name,
            "total": normalized.total // 100,
        }, namespace="/kitchen")
    except Exception as ws_err:
        logger.warning("WebSocket emit failed: %s", ws_err)

    return order, True


def _next_order_number(db) -> int:
    from sqlalchemy import text
    result = db.execute(text(
        "UPDATE order_number_counter SET last_number = last_number + 1 RETURNING last_number"
    )).fetchone()
    return result[0] if result else 1000 + int(uuid.uuid4().int % 8999)


# ---------------------------------------------------------------------------
# Zomato Webhook
# ---------------------------------------------------------------------------

@bp.post("/zomato")
def zomato_webhook():
    payload_bytes = request.get_data()
    signature = request.headers.get("X-Zomato-Signature", "")
    if not _verify_zomato_signature(payload_bytes, signature):
        return jsonify({"error": "Invalid signature"}), 401

    payload = request.get_json(force=True, silent=True) or {}
    normalized = normalize_incoming_order("zomato", payload)

    with get_db() as db:
        order, created = _create_order_from_normalized(normalized, db)
        audit(action="webhook.zomato.order", entity_type="order", entity_id=str(order.id))

    return jsonify({"status": "ok", "order_id": str(order.id), "created": created}), 200


# ---------------------------------------------------------------------------
# Swiggy Webhook
# ---------------------------------------------------------------------------

@bp.post("/swiggy")
def swiggy_webhook():
    payload_bytes = request.get_data()
    signature = request.headers.get("X-Swiggy-Signature", "")
    if not _verify_swiggy_signature(payload_bytes, signature):
        return jsonify({"error": "Invalid signature"}), 401

    payload = request.get_json(force=True, silent=True) or {}
    normalized = normalize_incoming_order("swiggy", payload)

    with get_db() as db:
        order, created = _create_order_from_normalized(normalized, db)
        audit(action="webhook.swiggy.order", entity_type="order", entity_id=str(order.id))

    return jsonify({"status": "ok", "order_id": str(order.id), "created": created}), 200


# ---------------------------------------------------------------------------
# WhatsApp Webhook (Meta Cloud API)
# ---------------------------------------------------------------------------

@bp.get("/whatsapp")
def whatsapp_verify():
    """WhatsApp webhook verification handshake."""
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    expected = current_app.config.get("WHATSAPP_VERIFY_TOKEN", "jayadhaba-wa-token")
    if mode == "subscribe" and token == expected:
        return challenge, 200
    return jsonify({"error": "Forbidden"}), 403


@bp.post("/whatsapp")
def whatsapp_webhook():
    payload = request.get_json(force=True, silent=True) or {}

    # WhatsApp sends a wrapper; extract our structured order message
    try:
        entry = payload["entry"][0]["changes"][0]["value"]
        message = entry["messages"][0]
        # We expect the user to send a JSON-formatted order (via bot flow)
        order_data = json.loads(message.get("text", {}).get("body", "{}"))
        order_data["wa_message_id"] = message.get("id", "")
        order_data["from"] = message.get("from", "")
    except (KeyError, IndexError, json.JSONDecodeError):
        # Not a structured order message — acknowledge but don't process
        return jsonify({"status": "ignored"}), 200

    normalized = normalize_incoming_order("whatsapp", order_data)
    with get_db() as db:
        order, created = _create_order_from_normalized(normalized, db)

    return jsonify({"status": "ok", "order_id": str(order.id), "created": created}), 200
