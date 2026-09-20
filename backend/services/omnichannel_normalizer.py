"""
Omnichannel Payload Normalizer:
Standardizes heterogeneous aggregator payloads into unified internal Order & OrderItem representations.
Enforces server-authoritative canonical pricing with channel-specific markups (protects against price spoofing).
All monetary values calculated via Decimal with ROUND_HALF_UP.
"""
from __future__ import annotations
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import MenuItem, ChannelMenuOverride, OmnichannelChannel
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


@dataclass
class NormalizedOrderItem:
    menu_item_id: uuid.UUID
    name: str
    quantity: int
    unit_price: Decimal
    total_price: Decimal
    portion: Optional[str] = None
    notes: Optional[str] = None
    modifiers: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class NormalizedOrder:
    external_order_id: str
    channel: str
    customer_name: str
    customer_phone: str
    delivery_address: str
    items: List[NormalizedOrderItem]
    item_subtotal: Decimal
    tax_amount: Decimal
    packaging_charges: Decimal
    delivery_charges: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    special_instructions: Optional[str] = None
    prep_time_minutes: int = 25
    rider_info: Dict[str, Any] = field(default_factory=dict)
    price_discrepancy_flag: bool = False


class OmnichannelNormalizer:
    """Server-authoritative normalizer and validator for omnichannel orders."""

    @staticmethod
    def normalize_and_validate(
        session: Session,
        channel: OmnichannelChannel,
        raw_data: Dict[str, Any],
    ) -> NormalizedOrder:
        tenant_id = channel.tenant_id or DEFAULT_TENANT_ID
        outlet_id = channel.outlet_id or DEFAULT_OUTLET_ID
        markup_pct = channel.markup_percent or Decimal("0.00")

        # Extract basic order metadata
        ext_id = str(raw_data.get("order_id", raw_data.get("external_order_id", raw_data.get("checkout_id", ""))))
        customer = raw_data.get("customer", {})
        cust_name = customer.get("name") or raw_data.get("customer_name") or "Omnichannel Customer"
        cust_phone = customer.get("phone") or raw_data.get("customer_phone") or "+919999999999"
        
        delivery = raw_data.get("delivery_address", {})
        if isinstance(delivery, dict):
            address_str = delivery.get("full_address") or delivery.get("address_line") or "Delivery Address Provided"
        else:
            address_str = str(delivery or "Delivery Address Provided")

        raw_items = raw_data.get("items") or raw_data.get("cart", {}).get("items") or []
        if not raw_items:
            raise ValueError(f"Omnichannel order '{ext_id}' contains no item line records")

        normalized_items: List[NormalizedOrderItem] = []
        calc_subtotal = Decimal("0.00")
        has_price_discrepancy = False

        for raw_item in raw_items:
            item_name = raw_item.get("name", "").strip()
            item_id_str = raw_item.get("id") or raw_item.get("menu_item_id")
            qty = int(raw_item.get("quantity", 1))
            if qty <= 0:
                continue

            # Lookup canonical menu item
            menu_item = None
            if item_id_str:
                try:
                    menu_item = session.get(MenuItem, uuid.UUID(str(item_id_str)))
                except Exception:
                    pass
            if not menu_item and item_name:
                menu_item = session.execute(
                    select(MenuItem).filter(
                        MenuItem.name.ilike(item_name),
                        MenuItem.deleted_at.is_(None)
                    )
                ).scalar_one_or_none()

            if not menu_item:
                raise ValueError(f"Menu item '{item_name}' (ID: {item_id_str}) not found in active catalog")

            # Check channel override
            override = session.execute(
                select(ChannelMenuOverride).filter_by(
                    tenant_id=tenant_id,
                    outlet_id=outlet_id,
                    channel_code=channel.channel_code,
                    menu_item_id=menu_item.id
                )
            ).scalar_one_or_none()

            if override and (not override.is_available or override.is_86ed):
                raise ValueError(f"Item '{menu_item.name}' is currently 86ed/unavailable on channel {channel.channel_code}")

            # Compute authoritative price
            if override and override.channel_price is not None:
                authoritative_price = Decimal(str(override.channel_price))
            else:
                base_price = Decimal(str(menu_item.price))
                item_markup = override.channel_markup_percent if (override and override.channel_markup_percent is not None) else markup_pct
                markup_factor = Decimal("1.00") + (item_markup / Decimal("100.00"))
                authoritative_price = (base_price * markup_factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            # Detect price tampering / spoofing in inbound payload
            inbound_price_raw = raw_item.get("price") or raw_item.get("unit_price")
            if inbound_price_raw is not None:
                inbound_price = Decimal(str(inbound_price_raw)).quantize(Decimal("0.01"))
                if abs(inbound_price - authoritative_price) > Decimal("1.00"):
                    has_price_discrepancy = True

            line_total = (authoritative_price * Decimal(qty)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            calc_subtotal += line_total

            normalized_items.append(
                NormalizedOrderItem(
                    menu_item_id=menu_item.id,
                    name=menu_item.name,
                    quantity=qty,
                    unit_price=authoritative_price,
                    total_price=line_total,
                    portion=raw_item.get("portion"),
                    notes=raw_item.get("notes"),
                    modifiers=raw_item.get("modifiers", []),
                )
            )

        # Authoritative Tax Calculation (5% GST: 2.5% CGST + 2.5% SGST)
        tax_rate = Decimal("0.05")
        calc_tax = (calc_subtotal * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        pkg_charges = Decimal(str(raw_data.get("packaging_charges", "20.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        del_charges = Decimal(str(raw_data.get("delivery_charges", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        discount = Decimal(str(raw_data.get("discount_amount", raw_data.get("discount", "0.00")))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total_computed = (calc_subtotal + calc_tax + pkg_charges + del_charges - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if total_computed < Decimal("0.00"):
            total_computed = Decimal("0.00")

        rider = raw_data.get("rider", raw_data.get("delivery_partner", {}))

        return NormalizedOrder(
            external_order_id=ext_id,
            channel=channel.channel_code,
            customer_name=cust_name,
            customer_phone=cust_phone,
            delivery_address=address_str,
            items=normalized_items,
            item_subtotal=calc_subtotal,
            tax_amount=calc_tax,
            packaging_charges=pkg_charges,
            delivery_charges=del_charges,
            discount_amount=discount,
            total_amount=total_computed,
            special_instructions=raw_data.get("special_instructions") or raw_data.get("notes"),
            prep_time_minutes=int(raw_data.get("prep_time_minutes", 25)),
            rider_info=rider if isinstance(rider, dict) else {},
            price_discrepancy_flag=has_price_discrepancy,
        )
