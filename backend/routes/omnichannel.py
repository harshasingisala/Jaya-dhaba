"""
Omnichannel Webhook Ingress & Management API Routes:
Provides webhook endpoints for Zomato, Swiggy, DotPe, Direct Web, and WhatsApp.
Handles menu sync queries, item 86ing, channel settings, and rider tracking.
"""
from __future__ import annotations
import uuid
from decimal import Decimal
from flask import Blueprint, request, jsonify, g
from sqlalchemy import select

import db
from models import OmnichannelChannel, AggregatorOrder, MenuSyncLog
from services.omnichannel_ingestion import OmnichannelIngestionService, IngestionError
from services.channel_menu_sync import ChannelMenuSyncService
from auth import require_auth
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context

omnichannel_bp = Blueprint("omnichannel", __name__, url_prefix="/api/v1/omnichannel")


# =============================================================================
# 1. INBOUND WEBHOOK INGRESS (No JWT Auth, Secured via HMAC-SHA256 & Replay Protection)
# =============================================================================

@omnichannel_bp.route("/webhook/<channel>", methods=["POST"])
def inbound_webhook(channel: str):
    """
    Ingress endpoint for external delivery platforms (Zomato, Swiggy, DotPe, WhatsApp, etc.).
    Verifies cryptographic signature, enforces replay defense, and idempotently ingests order.
    """
    raw_body = request.get_data()
    payload = request.get_json(silent=True) or {}
    headers = dict(request.headers)

    try:
        with db.get_db() as session:
            result, status_code = OmnichannelIngestionService.handle_webhook(
                session=session,
                channel_code=channel,
                raw_body=raw_body,
                payload=payload,
                headers=headers,
            )
            session.commit()
            return jsonify(result), status_code
    except IngestionError as err:
        return jsonify({"error": err.message}), err.status_code
    except Exception as ex:
        return jsonify({"error": f"Internal webhook processing error: {str(ex)}"}), 500


# =============================================================================
# 2. CHANNEL MANAGEMENT (Owner / Admin Authenticated)
# =============================================================================

@omnichannel_bp.route("/channels", methods=["GET"])
@require_auth
def list_channels():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        channels = session.execute(
            select(OmnichannelChannel).filter_by(tenant_id=tenant_id, outlet_id=outlet_id)
        ).scalars().all()

        return jsonify({
            "channels": [
                {
                    "id": str(c.id),
                    "channel_code": c.channel_code,
                    "display_name": c.display_name,
                    "is_enabled": c.is_enabled,
                    "markup_percent": float(c.markup_percent),
                    "store_id": c.store_id,
                    "config": c.config,
                }
                for c in channels
            ]
        }), 200


@omnichannel_bp.route("/channels/<channel_code>", methods=["PATCH"])
@require_auth
def update_channel(channel_code: str):
    data = request.get_json() or {}
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        ch = session.execute(
            select(OmnichannelChannel).filter_by(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                channel_code=channel_code.upper().strip()
            )
        ).scalar_one_or_none()

        if not ch:
            return jsonify({"error": f"Channel '{channel_code}' not found"}), 404

        if "is_enabled" in data:
            ch.is_enabled = bool(data["is_enabled"])
        if "markup_percent" in data:
            ch.markup_percent = Decimal(str(data["markup_percent"]))
        if "webhook_secret" in data:
            ch.webhook_secret = data["webhook_secret"]
        if "api_key" in data:
            ch.api_key = data["api_key"]
        if "store_id" in data:
            ch.store_id = data["store_id"]
        if "config" in data and isinstance(data["config"], dict):
            ch.config = data["config"]

        session.commit()
        return jsonify({
            "message": f"Channel '{channel_code}' updated successfully",
            "channel_code": ch.channel_code,
            "is_enabled": ch.is_enabled,
            "markup_percent": float(ch.markup_percent),
        }), 200


# =============================================================================
# 3. CHANNEL MENU & 86ing OVERRIDES
# =============================================================================

@omnichannel_bp.route("/menu/<channel_code>", methods=["GET"])
@require_auth
def get_channel_menu(channel_code: str):
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        catalog = ChannelMenuSyncService.get_channel_catalog(
            session=session,
            channel_code=channel_code,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify(catalog), 200


@omnichannel_bp.route("/menu/<channel_code>/override", methods=["POST"])
@require_auth
def set_channel_override(channel_code: str):
    data = request.get_json() or {}
    menu_item_id_str = data.get("menu_item_id")
    if not menu_item_id_str:
        return jsonify({"error": "menu_item_id is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        try:
            m_id = uuid.UUID(menu_item_id_str)
            ov = ChannelMenuSyncService.set_item_override(
                session=session,
                channel_code=channel_code,
                menu_item_id=m_id,
                is_available=data.get("is_available"),
                is_86ed=data.get("is_86ed"),
                channel_price=Decimal(str(data["channel_price"])) if "channel_price" in data and data["channel_price"] is not None else None,
                channel_markup_percent=Decimal(str(data["channel_markup_percent"])) if "channel_markup_percent" in data and data["channel_markup_percent"] is not None else None,
                reason=data.get("reason"),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            session.commit()
            return jsonify({
                "message": f"Override set for item on {channel_code}",
                "menu_item_id": str(ov.menu_item_id),
                "is_86ed": ov.is_86ed,
                "channel_price": float(ov.channel_price) if ov.channel_price is not None else None,
            }), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


# =============================================================================
# 4. AGGREGATOR ORDER STATUS & RIDER TRACKING
# =============================================================================

@omnichannel_bp.route("/orders", methods=["GET"])
@require_auth
def list_aggregator_orders():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        orders = session.execute(
            select(AggregatorOrder).filter_by(tenant_id=tenant_id, outlet_id=outlet_id).order_by(AggregatorOrder.created_at.desc()).limit(50)
        ).scalars().all()

        return jsonify({
            "orders": [
                {
                    "id": str(o.id),
                    "order_id": str(o.order_id),
                    "channel": o.channel,
                    "external_order_id": o.external_order_id,
                    "external_status": o.external_status,
                    "customer_name": o.customer_name,
                    "customer_phone": o.customer_phone,
                    "delivery_address": o.delivery_address,
                    "rider_name": o.rider_name,
                    "rider_phone": o.rider_phone,
                    "rider_status": o.rider_status,
                    "prep_time_minutes": o.prep_time_minutes,
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                }
                for o in orders
            ]
        }), 200
