"""
Omnichannel Ingestion Engine — Phase 3D

Normalizes incoming orders from Zomato, Swiggy, WhatsApp, and Direct Web
into Jaya Dhaba's internal order format. Uses idempotency keys to prevent
duplicate processing from webhook retries.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Channel registry — add new aggregator adapters here
# ---------------------------------------------------------------------------

SUPPORTED_CHANNELS = ["zomato", "swiggy", "whatsapp", "web", "direct"]


@dataclass
class NormalizedOrder:
    """Platform-agnostic internal order representation."""
    channel: str
    channel_order_id: str
    idempotency_key: str

    # Guest details
    guest_name: str
    guest_phone: str

    # Line items
    items: list[dict] = field(default_factory=list)  # [{name, qty, unit_price, notes}]

    # Financials (paise / smallest currency unit)
    subtotal: int = 0
    delivery_fee: int = 0
    discount: int = 0
    total: int = 0

    # Metadata
    delivery_address: str = ""
    special_instructions: str = ""
    order_type: str = "delivery"  # delivery | pickup
    raw_payload: dict = field(default_factory=dict)
    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# Adapter base class
# ---------------------------------------------------------------------------

class ChannelAdapter:
    channel_name: str = "unknown"

    def normalize(self, payload: dict) -> NormalizedOrder:
        raise NotImplementedError

    def _make_idempotency_key(self, channel: str, channel_order_id: str) -> str:
        raw = f"{channel}:{channel_order_id}"
        return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Zomato Adapter
# ---------------------------------------------------------------------------

class ZomatoAdapter(ChannelAdapter):
    channel_name = "zomato"

    def normalize(self, payload: dict) -> NormalizedOrder:
        order = payload.get("order", payload)
        channel_order_id = str(order.get("order_id") or order.get("id", ""))
        customer = order.get("customer", {}) or {}
        address = order.get("delivery_address", {}) or {}

        items = []
        for dish in order.get("items", []) or order.get("order_items", []):
            items.append({
                "name": dish.get("name") or dish.get("item_name", ""),
                "qty": int(dish.get("quantity", 1)),
                "unit_price": int(float(dish.get("item_total", 0)) * 100),  # to paise
                "notes": dish.get("special_instructions", ""),
            })

        subtotal = int(float(order.get("item_total", 0)) * 100)
        delivery_fee = int(float(order.get("delivery_charges", 0)) * 100)
        discount = int(float(order.get("restaurant_discount", 0)) * 100)
        total = int(float(order.get("total_amount", 0) or order.get("grand_total", 0)) * 100)

        return NormalizedOrder(
            channel=self.channel_name,
            channel_order_id=channel_order_id,
            idempotency_key=self._make_idempotency_key(self.channel_name, channel_order_id),
            guest_name=customer.get("name", "Zomato Customer"),
            guest_phone=customer.get("phone", ""),
            items=items,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            discount=discount,
            total=total,
            delivery_address=", ".join(filter(None, [
                address.get("flat_no"), address.get("area"), address.get("landmark")
            ])),
            special_instructions=order.get("instructions", ""),
            order_type="delivery",
            raw_payload=payload,
        )


# ---------------------------------------------------------------------------
# Swiggy Adapter
# ---------------------------------------------------------------------------

class SwiggyAdapter(ChannelAdapter):
    channel_name = "swiggy"

    def normalize(self, payload: dict) -> NormalizedOrder:
        order = payload.get("data", payload)
        channel_order_id = str(order.get("order_id", ""))
        delivery_info = order.get("delivery_details", {}) or {}

        items = []
        for dish in order.get("order_items", []):
            items.append({
                "name": dish.get("item_name", ""),
                "qty": int(dish.get("units", 1)),
                "unit_price": int(float(dish.get("total_price", 0)) * 100),
                "notes": dish.get("customizations_info", ""),
            })

        subtotal = int(float(order.get("net_total", 0)) * 100)
        delivery_fee = int(float(order.get("delivery_fee", 0)) * 100)
        discount = int(float(order.get("coupon_discount", 0)) * 100)
        total = int(float(order.get("order_total", 0)) * 100)

        return NormalizedOrder(
            channel=self.channel_name,
            channel_order_id=channel_order_id,
            idempotency_key=self._make_idempotency_key(self.channel_name, channel_order_id),
            guest_name=delivery_info.get("name", "Swiggy Customer"),
            guest_phone=delivery_info.get("phone", ""),
            items=items,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            discount=discount,
            total=total,
            delivery_address=delivery_info.get("address", ""),
            special_instructions=order.get("special_instructions", ""),
            order_type="delivery",
            raw_payload=payload,
        )


# ---------------------------------------------------------------------------
# WhatsApp Adapter (structured JSON sent by WhatsApp Cloud API webhook)
# ---------------------------------------------------------------------------

class WhatsAppAdapter(ChannelAdapter):
    channel_name = "whatsapp"

    def normalize(self, payload: dict) -> NormalizedOrder:
        """
        Expects our own structured order JSON extracted from WhatsApp message:
        {
          "wa_message_id": "wamid.xxx",
          "from": "919876543210",
          "customer_name": "Rahul",
          "items": [{"name": "Butter Chicken", "qty": 2}],
          "order_type": "pickup"
        }
        """
        channel_order_id = payload.get("wa_message_id", "")
        items = [
            {
                "name": i.get("name", ""),
                "qty": int(i.get("qty", 1)),
                "unit_price": 0,  # price resolved against menu catalog
                "notes": i.get("notes", ""),
            }
            for i in payload.get("items", [])
        ]
        return NormalizedOrder(
            channel=self.channel_name,
            channel_order_id=channel_order_id,
            idempotency_key=self._make_idempotency_key(self.channel_name, channel_order_id),
            guest_name=payload.get("customer_name", "WhatsApp Customer"),
            guest_phone=payload.get("from", ""),
            items=items,
            subtotal=0,  # computed after menu price lookup
            total=0,
            order_type=payload.get("order_type", "pickup"),
            special_instructions=payload.get("notes", ""),
            raw_payload=payload,
        )


# ---------------------------------------------------------------------------
# Adapter Registry
# ---------------------------------------------------------------------------

_ADAPTERS: dict[str, ChannelAdapter] = {
    "zomato": ZomatoAdapter(),
    "swiggy": SwiggyAdapter(),
    "whatsapp": WhatsAppAdapter(),
}


def normalize_incoming_order(channel: str, payload: dict) -> NormalizedOrder:
    """Entry point: normalize any incoming channel payload."""
    adapter = _ADAPTERS.get(channel)
    if not adapter:
        raise ValueError(f"Unsupported channel: '{channel}'. Valid: {list(_ADAPTERS)}")
    order = adapter.normalize(payload)
    logger.info(
        "Normalized %s order %s: %d items, total=%d paise",
        channel, order.channel_order_id, len(order.items), order.total,
    )
    return order


def resolve_menu_prices(normalized: NormalizedOrder, menu_items: list[dict]) -> NormalizedOrder:
    """
    For channels (WhatsApp) where prices aren't in the payload,
    resolve unit prices from the internal menu catalog by item name.
    """
    name_to_price = {m["name"].lower(): m["price"] for m in menu_items}
    total = 0
    for item in normalized.items:
        if item["unit_price"] == 0:
            price = name_to_price.get(item["name"].lower(), 0)
            item["unit_price"] = price * 100  # paise
        total += item["unit_price"] * item["qty"]
    normalized.subtotal = total
    normalized.total = total
    return normalized
