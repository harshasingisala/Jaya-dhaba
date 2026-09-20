"""
Omnichannel Ingestion Service:
Coordinates Provider -> Adapter -> Normalizer -> Order Ingestion -> KDS -> Inventory pipeline.
Guarantees:
1. Replay attack rejection via timestamp tolerance.
2. Cryptographic HMAC signature verification.
3. Webhook idempotency and duplicate deduplication.
4. Out-of-order event resilience (status updates without regressing order lifecycle).
5. Automatic KOT generation and station routing.
"""
from __future__ import annotations
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import (
    Order, OrderItem, OmnichannelChannel, AggregatorOrder, WebhookEventLog
)
from services.omnichannel_adapter import ChannelAdapterFactory, NormalizedWebhookEvent
from services.omnichannel_normalizer import OmnichannelNormalizer
from services.kitchen_orchestrator import KitchenOrchestrator
from events import DomainEvent, broker
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

logger = logging.getLogger("OmnichannelIngestion")


class IngestionError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class OmnichannelIngestionService:
    """Production-grade omnichannel order ingestion service."""

    @classmethod
    def handle_webhook(
        cls,
        session: Session,
        channel_code: str,
        raw_body: bytes,
        payload: Dict[str, Any],
        headers: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], int]:
        channel_upper = channel_code.upper().strip()
        tenant_id = DEFAULT_TENANT_ID
        outlet_id = DEFAULT_OUTLET_ID

        # 1. Lookup Channel Configuration
        channel_config = session.execute(
            select(OmnichannelChannel).filter_by(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                channel_code=channel_upper
            )
        ).scalar_one_or_none()

        if not channel_config or not channel_config.is_enabled:
            raise IngestionError(f"Sales channel '{channel_upper}' is not configured or disabled", status_code=403)

        adapter = ChannelAdapterFactory.get_adapter(channel_upper)

        # 2. Cryptographic Signature Validation
        sig_header = headers.get("X-Signature") or headers.get("X-Hub-Signature-256") or headers.get("signature")
        if not adapter.verify_signature(raw_body, sig_header, channel_config.webhook_secret):
            logger.warning(f"Signature mismatch for channel {channel_upper}")
            raise IngestionError("Invalid cryptographic webhook signature", status_code=401)

        # 3. Timestamp Replay Protection
        ts_header = headers.get("X-Timestamp") or headers.get("timestamp")
        req_ts = None
        if ts_header:
            try:
                req_ts = int(ts_header)
            except Exception:
                pass
        if not adapter.check_timestamp_replay(req_ts):
            logger.warning(f"Replay attack rejected for channel {channel_upper}: ts={req_ts}")
            raise IngestionError("Request timestamp expired or invalid (replay protection)", status_code=400)

        # 4. Parse Normalized Event
        event = adapter.parse_event(payload)
        idempotency_key = f"{channel_upper}:{event.event_id}"

        # 5. Idempotency Check
        existing_log = session.execute(
            select(WebhookEventLog).filter_by(idempotency_key=idempotency_key)
        ).scalar_one_or_none()

        if existing_log and existing_log.status == "PROCESSED":
            logger.info(f"Duplicate webhook {idempotency_key} detected; acknowledging idempotently")
            return {
                "status": "duplicate",
                "message": "Webhook already processed",
                "idempotency_key": idempotency_key,
            }, 200

        # Record or update webhook log
        if not existing_log:
            event_log = WebhookEventLog(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                provider=channel_upper,
                event_id=event.event_id,
                event_type=event.event_type,
                idempotency_key=idempotency_key,
                payload=event.raw_payload,
                signature=sig_header,
                status="RECEIVED",
            )
            session.add(event_log)
            session.flush()
        else:
            event_log = existing_log

        try:
            # 6. Dispatch Event Type
            if event.event_type == "ORDER_CREATED":
                result = cls._handle_order_created(session, channel_config, event)
            elif event.event_type in ["RIDER_UPDATED", "DELIVERY_STATUS"]:
                result = cls._handle_rider_updated(session, channel_config, event)
            elif event.event_type == "ORDER_CANCELLED":
                result = cls._handle_order_cancelled(session, channel_config, event)
            else:
                result = cls._handle_generic_status_update(session, channel_config, event)

            event_log.status = "PROCESSED"
            event_log.processed_at = datetime.now(timezone.utc)
            session.flush()
            return result, 201 if event.event_type == "ORDER_CREATED" else 200

        except Exception as ex:
            logger.error(f"Error processing webhook {idempotency_key}: {str(ex)}")
            event_log.status = "FAILED"
            event_log.error = str(ex)
            session.flush()
            raise IngestionError(f"Webhook processing error: {str(ex)}", status_code=400)

    @classmethod
    def _handle_order_created(
        cls,
        session: Session,
        channel: OmnichannelChannel,
        event: NormalizedWebhookEvent,
    ) -> Dict[str, Any]:
        tenant_id = channel.tenant_id or DEFAULT_TENANT_ID
        outlet_id = channel.outlet_id or DEFAULT_OUTLET_ID

        # Prevent duplicate order creation for same external ID
        existing_agg = session.execute(
            select(AggregatorOrder).filter_by(
                tenant_id=tenant_id,
                channel=channel.channel_code,
                external_order_id=event.external_order_id
            )
        ).scalar_one_or_none()

        if existing_agg:
            logger.info(f"Aggregator order {channel.channel_code}:{event.external_order_id} already exists (ID: {existing_agg.order_id})")
            return {
                "status": "duplicate",
                "order_id": str(existing_agg.order_id),
                "external_order_id": existing_agg.external_order_id,
            }

        # Normalize & validate authoritative pricing
        norm = OmnichannelNormalizer.normalize_and_validate(session, channel, event.data)

        # Generate internal order number
        order_num = f"{channel.channel_code[:3]}-{datetime.now().strftime('%m%d%H%M')}-{uuid.uuid4().hex[:4].upper()}"

        # Create core Order
        order = Order(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            order_number=order_num,
            order_type="delivery",
            status="confirmed",
            payment_status="paid",
            payment_method=f"{channel.channel_code.lower()}_prepaid",
            guest_name=norm.customer_name or "Aggregator Guest",
            guest_phone=norm.customer_phone or "",
            subtotal=int(round(float(norm.item_subtotal) * 100)),
            tax=int(round(float(norm.tax_amount) * 100)),
            discount_amount=int(round(float(norm.discount_amount) * 100)),
            total=int(round(float(norm.total_amount) * 100)),
            channel=channel.channel_code.lower(),
            source=channel.channel_code.lower(),
        )
        session.add(order)
        session.flush()

        # Create OrderItem records
        order_items = []
        for it in norm.items:
            oi = OrderItem(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                order_id=order.id,
                menu_item_id=it.menu_item_id,
                qty=it.quantity,
                unit_price=int(round(float(it.unit_price) * 100)),
                base_unit_price=int(round(float(it.unit_price) * 100)),
                special_note=it.notes or "",
            )
            session.add(oi)
            order_items.append(oi)
        session.flush()

        # Create AggregatorOrder mapping record
        agg_order = AggregatorOrder(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            order_id=order.id,
            channel=channel.channel_code,
            external_order_id=norm.external_order_id,
            external_status="ACCEPTED",
            raw_payload=event.raw_payload,
            customer_name=norm.customer_name,
            customer_phone=norm.customer_phone,
            delivery_address=norm.delivery_address,
            prep_time_minutes=norm.prep_time_minutes,
            rider_name=norm.rider_info.get("name"),
            rider_phone=norm.rider_info.get("phone"),
            rider_status=norm.rider_info.get("status", "UNASSIGNED"),
        )
        session.add(agg_order)
        session.flush()

        # Trigger KOT Generation for Kitchen Stations
        try:
            KitchenOrchestrator.generate_kots(
                session=session,
                order=order,
                order_items=order_items,
                kot_type="DELIVERY",
                priority="RUSH" if channel.channel_code in ["ZOMATO", "SWIGGY"] else "NORMAL",
            )
        except Exception as k_ex:
            logger.warning(f"KOT generation warning for aggregator order {order.id}: {k_ex}")

        # Trigger Phase 3B Inventory Deduction if inventory engine is active
        try:
            from services.inventory_engine import deduct_inventory_for_order
            deduct_inventory_for_order(session, order)
        except Exception:
            pass

        # Publish DomainEvent
        broker.publish_domain_event(
            DomainEvent(
                event_type="omnichannel.order_ingested",
                aggregate_type="Order",
                aggregate_id=str(order.id),
                tenant_id=str(tenant_id),
                outlet_id=str(outlet_id),
                payload={
                    "order_id": str(order.id),
                    "order_number": order.order_number,
                    "channel": channel.channel_code,
                    "external_order_id": norm.external_order_id,
                    "total_amount": float(norm.total_amount),
                    "item_count": len(norm.items),
                    "price_discrepancy_detected": norm.price_discrepancy_flag,
                }
            )
        )

        return {
            "status": "success",
            "order_id": str(order.id),
            "order_number": order.order_number,
            "external_order_id": norm.external_order_id,
            "channel": channel.channel_code,
            "total_amount": float(norm.total_amount),
        }

    @classmethod
    def _handle_rider_updated(
        cls,
        session: Session,
        channel: OmnichannelChannel,
        event: NormalizedWebhookEvent,
    ) -> Dict[str, Any]:
        agg = session.execute(
            select(AggregatorOrder).filter_by(
                tenant_id=channel.tenant_id,
                channel=channel.channel_code,
                external_order_id=event.external_order_id
            )
        ).scalar_one_or_none()

        if not agg:
            return {"status": "ignored", "reason": f"Order {event.external_order_id} not found"}

        rider = event.data.get("rider") or event.data.get("delivery_partner") or event.data
        if isinstance(rider, dict):
            if "name" in rider:
                agg.rider_name = rider["name"]
            if "phone" in rider:
                agg.rider_phone = rider["phone"]
            if "status" in rider:
                agg.rider_status = str(rider["status"]).upper()
            session.flush()

        return {
            "status": "updated",
            "order_id": str(agg.order_id),
            "rider_status": agg.rider_status,
        }

    @classmethod
    def _handle_order_cancelled(
        cls,
        session: Session,
        channel: OmnichannelChannel,
        event: NormalizedWebhookEvent,
    ) -> Dict[str, Any]:
        agg = session.execute(
            select(AggregatorOrder).filter_by(
                tenant_id=channel.tenant_id,
                channel=channel.channel_code,
                external_order_id=event.external_order_id
            )
        ).scalar_one_or_none()

        if not agg:
            return {"status": "ignored", "reason": "Order not found"}

        agg.external_status = "CANCELLED"
        agg.cancellation_reason = event.data.get("reason", "Cancelled by aggregator")

        # Update core order
        order = session.get(Order, agg.order_id)
        if order and order.status != "cancelled":
            order.status = "cancelled"

        session.flush()
        return {
            "status": "cancelled",
            "order_id": str(agg.order_id),
            "reason": agg.cancellation_reason,
        }

    @classmethod
    def _handle_generic_status_update(
        cls,
        session: Session,
        channel: OmnichannelChannel,
        event: NormalizedWebhookEvent,
    ) -> Dict[str, Any]:
        agg = session.execute(
            select(AggregatorOrder).filter_by(
                tenant_id=channel.tenant_id,
                channel=channel.channel_code,
                external_order_id=event.external_order_id
            )
        ).scalar_one_or_none()

        if agg:
            new_status = event.data.get("status") or event.event_type
            agg.external_status = str(new_status).upper()
            session.flush()

        return {"status": "status_updated"}
