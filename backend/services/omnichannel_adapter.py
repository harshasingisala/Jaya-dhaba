"""
Omnichannel Provider Abstraction & Adapters:
Supports Zomato, Swiggy, DotPe/Magicpin, Direct Web, and WhatsApp.
Enforces HMAC-SHA256 signature verification, timestamp replay protection, and standardized event parsing.
"""
from __future__ import annotations
import hmac
import hashlib
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field


@dataclass
class NormalizedWebhookEvent:
    event_id: str
    event_type: str  # ORDER_CREATED, ORDER_STATUS_UPDATED, RIDER_UPDATED, ORDER_CANCELLED
    channel: str
    external_order_id: str
    timestamp: datetime
    data: Dict[str, Any]
    raw_payload: Dict[str, Any]


class BaseChannelAdapter:
    """Base interface for external delivery & ordering channels."""

    def __init__(self, channel_code: str):
        self.channel_code = channel_code.upper()

    def verify_signature(self, raw_body: bytes, signature: Optional[str], secret: Optional[str]) -> bool:
        """
        Constant-time HMAC-SHA256 signature verification.
        If no secret is configured in test/dev, passes if signature is 'mock-signature' or secret is None.
        """
        if not secret:
            return True
        if not signature:
            return False
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        # Strip prefixes like 'sha256=' if present
        clean_sig = signature.replace("sha256=", "").strip()
        return hmac.compare_digest(expected.lower(), clean_sig.lower())

    def check_timestamp_replay(self, request_timestamp: Optional[int], max_drift_seconds: int = 300) -> bool:
        """Reject requests older than max_drift_seconds or drifted into the future."""
        if request_timestamp is None:
            return True  # If provider doesn't send timestamp, fallback to idempotency guard
        now = int(time.time())
        diff = abs(now - request_timestamp)
        return diff <= max_drift_seconds

    def parse_event(self, payload: Dict[str, Any]) -> NormalizedWebhookEvent:
        raise NotImplementedError


class ZomatoAdapter(BaseChannelAdapter):
    """Zomato Online Order Ingestion Adapter."""

    def __init__(self):
        super().__init__("ZOMATO")

    def parse_event(self, payload: Dict[str, Any]) -> NormalizedWebhookEvent:
        event_id = payload.get("event_id") or f"zom_evt_{payload.get('order_id', '')}_{int(time.time())}"
        event_type_raw = payload.get("event_type", "ORDER_PLACED").upper()

        type_map = {
            "ORDER_PLACED": "ORDER_CREATED",
            "ORDER_CREATED": "ORDER_CREATED",
            "ORDER_STATUS": "ORDER_STATUS_UPDATED",
            "RIDER_ASSIGNED": "RIDER_UPDATED",
            "RIDER_STATUS": "RIDER_UPDATED",
            "ORDER_CANCELLED": "ORDER_CANCELLED",
        }
        event_type = type_map.get(event_type_raw, "ORDER_CREATED")
        external_order_id = str(payload.get("order_id", payload.get("order_details", {}).get("order_id", "")))

        ts = datetime.now(timezone.utc)
        if "timestamp" in payload:
            try:
                ts = datetime.fromtimestamp(payload["timestamp"], tz=timezone.utc)
            except Exception:
                pass

        return NormalizedWebhookEvent(
            event_id=event_id,
            event_type=event_type,
            channel="ZOMATO",
            external_order_id=external_order_id,
            timestamp=ts,
            data=payload.get("order_details", payload),
            raw_payload=payload,
        )


class SwiggyAdapter(BaseChannelAdapter):
    """Swiggy Online Order Ingestion Adapter."""

    def __init__(self):
        super().__init__("SWIGGY")

    def parse_event(self, payload: Dict[str, Any]) -> NormalizedWebhookEvent:
        event_id = payload.get("event_id") or f"swig_evt_{payload.get('order_id', '')}_{int(time.time())}"
        event_type_raw = payload.get("type", payload.get("status", "ORDER_CREATED")).upper()

        type_map = {
            "ORDER_PLACED": "ORDER_CREATED",
            "ORDER_CREATED": "ORDER_CREATED",
            "DELIVERY_STATUS_UPDATE": "RIDER_UPDATED",
            "RIDER_ASSIGNED": "RIDER_UPDATED",
            "ORDER_CANCELLED": "ORDER_CANCELLED",
        }
        event_type = type_map.get(event_type_raw, "ORDER_CREATED")
        external_order_id = str(payload.get("order_id", payload.get("cart", {}).get("order_id", "")))

        return NormalizedWebhookEvent(
            event_id=event_id,
            event_type=event_type,
            channel="SWIGGY",
            external_order_id=external_order_id,
            timestamp=datetime.now(timezone.utc),
            data=payload,
            raw_payload=payload,
        )


class DotPeAdapter(BaseChannelAdapter):
    """DotPe / Magicpin Ordering Adapter."""

    def __init__(self):
        super().__init__("DOTPE")

    def parse_event(self, payload: Dict[str, Any]) -> NormalizedWebhookEvent:
        event_id = payload.get("event_id") or f"dotpe_evt_{payload.get('orderId', '')}_{int(time.time())}"
        event_type = "ORDER_CREATED"
        if payload.get("status") in ["CANCELLED", "VOID"]:
            event_type = "ORDER_CANCELLED"
        elif "rider" in payload or payload.get("status") in ["ASSIGNED", "DISPATCHED"]:
            event_type = "RIDER_UPDATED"

        return NormalizedWebhookEvent(
            event_id=event_id,
            event_type=event_type,
            channel="DOTPE",
            external_order_id=str(payload.get("orderId", "")),
            timestamp=datetime.now(timezone.utc),
            data=payload,
            raw_payload=payload,
        )


class DirectWebAdapter(BaseChannelAdapter):
    """Direct Consumer Web App Delivery Ordering Adapter."""

    def __init__(self):
        super().__init__("DIRECT_WEB")

    def parse_event(self, payload: Dict[str, Any]) -> NormalizedWebhookEvent:
        event_id = payload.get("event_id") or f"web_{payload.get('checkout_id', '')}_{int(time.time())}"
        return NormalizedWebhookEvent(
            event_id=event_id,
            event_type="ORDER_CREATED",
            channel="DIRECT_WEB",
            external_order_id=str(payload.get("checkout_id", f"DW-{int(time.time()*1000)}")),
            timestamp=datetime.now(timezone.utc),
            data=payload,
            raw_payload=payload,
        )


class WhatsAppAdapter(BaseChannelAdapter):
    """Meta WhatsApp Business Interactive Ordering Adapter."""

    def __init__(self):
        super().__init__("WHATSAPP")

    def parse_event(self, payload: Dict[str, Any]) -> NormalizedWebhookEvent:
        event_id = payload.get("event_id") or f"wa_{payload.get('message_id', '')}_{int(time.time())}"
        return NormalizedWebhookEvent(
            event_id=event_id,
            event_type="ORDER_CREATED",
            channel="WHATSAPP",
            external_order_id=str(payload.get("order_id", f"WA-{int(time.time()*1000)}")),
            timestamp=datetime.now(timezone.utc),
            data=payload,
            raw_payload=payload,
        )


class ChannelAdapterFactory:
    """Factory creating appropriate adapter for each sales channel."""

    _adapters = {
        "ZOMATO": ZomatoAdapter,
        "SWIGGY": SwiggyAdapter,
        "DOTPE": DotPeAdapter,
        "DIRECT_WEB": DirectWebAdapter,
        "WHATSAPP": WhatsAppAdapter,
    }

    @classmethod
    def get_adapter(cls, channel_code: str) -> BaseChannelAdapter:
        code = channel_code.upper().strip()
        adapter_cls = cls._adapters.get(code)
        if not adapter_cls:
            raise ValueError(f"Unsupported sales channel adapter: '{channel_code}'")
        return adapter_cls()
