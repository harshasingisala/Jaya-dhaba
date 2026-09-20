from __future__ import annotations

import logging
import uuid
from typing import Optional, Tuple
from sqlalchemy import select

from models import ChannelPricing, ItemPortion, MenuItem, OutletPricingOverride
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID
from services.portion_pricing import resolve_unit_price as legacy_resolve_unit_price

logger = logging.getLogger(__name__)


class PricingEngine:
    """
    Authoritative Server-Side Pricing Engine with strict precedence hierarchy:
      1. OutletPricingOverride (outlet-specific customization)
      2. ChannelPricing (e.g. Swiggy, Zomato, Dine-In channel tier)
      3. ItemPortion (relational portion price e.g. Single, Half, Full, Family)
      4. Legacy PAPER_MENU_PORTIONS (safe backward-compatibility fallback)
      5. MenuItem.price (base item catalog price)
    """

    @classmethod
    def resolve_price(
        cls,
        session,
        menu_item: MenuItem,
        portion_name: Optional[str] = None,
        portion_id: Optional[uuid.UUID] = None,
        channel: str = "dine_in",
        outlet_id: Optional[uuid.UUID] = None,
        tenant_id: Optional[uuid.UUID] = None,
    ) -> Tuple[int, Optional[uuid.UUID], str, str]:
        """
        Resolves authoritative unit price for a menu item.
        
        Returns:
            (price, portion_id, portion_name, source)
            where source indicates which precedence level resolved the price:
            'outlet_override', 'channel_pricing', 'relational_portion', 'legacy_dictionary', 'base_price'
        """
        t_id = tenant_id or getattr(menu_item, "tenant_id", None) or DEFAULT_TENANT_ID
        o_id = outlet_id or getattr(menu_item, "outlet_id", None) or DEFAULT_OUTLET_ID
        channel_code = str(channel or "dine_in").strip().lower()
        normalized_portion_name = str(portion_name or "").strip().lower()

        # Step A: Resolve ItemPortion record if portion_id or portion_name was provided
        matched_portion: Optional[ItemPortion] = None
        if portion_id:
            matched_portion = session.execute(
                select(ItemPortion).filter_by(id=portion_id, menu_item_id=menu_item.id)
            ).scalar_one_or_none()
        elif normalized_portion_name:
            matched_portion = session.execute(
                select(ItemPortion).filter_by(
                    menu_item_id=menu_item.id, name=normalized_portion_name, active=True
                )
            ).scalars().first()
            if not matched_portion:
                # Try alias mapping: "single" <-> "half"
                alias = "single" if normalized_portion_name == "half" else ("half" if normalized_portion_name == "single" else None)
                if alias:
                    matched_portion = session.execute(
                        select(ItemPortion).filter_by(
                            menu_item_id=menu_item.id, name=alias, active=True
                        )
                    ).scalars().first()

        # If still no portion matched, look for default portion
        if not matched_portion:
            matched_portion = session.execute(
                select(ItemPortion).filter_by(
                    menu_item_id=menu_item.id, is_default=True, active=True
                )
            ).scalars().first()

        resolved_portion_id = matched_portion.id if matched_portion else None
        resolved_portion_name = matched_portion.name if matched_portion else (normalized_portion_name or "full")

        # -------------------------------------------------------------------
        # 1. OUTLET PRICING OVERRIDE (Highest Precedence)
        # -------------------------------------------------------------------
        if o_id:
            # 1a. Outlet + Portion + Channel
            if resolved_portion_id:
                override = session.execute(
                    select(OutletPricingOverride).filter_by(
                        outlet_id=o_id,
                        menu_item_id=menu_item.id,
                        portion_id=resolved_portion_id,
                        channel_code=channel_code,
                        active=True,
                    )
                ).scalars().first()
                if override:
                    return int(override.price), resolved_portion_id, resolved_portion_name, "outlet_override"

                # 1b. Outlet + Portion (Any Channel)
                override = session.execute(
                    select(OutletPricingOverride).filter_by(
                        outlet_id=o_id,
                        menu_item_id=menu_item.id,
                        portion_id=resolved_portion_id,
                        channel_code=None,
                        active=True,
                    )
                ).scalars().first()
                if override:
                    return int(override.price), resolved_portion_id, resolved_portion_name, "outlet_override"

            # 1c. Outlet + Item (Any Portion, Channel Match)
            override = session.execute(
                select(OutletPricingOverride).filter_by(
                    outlet_id=o_id,
                    menu_item_id=menu_item.id,
                    portion_id=None,
                    channel_code=channel_code,
                    active=True,
                )
            ).scalars().first()
            if override:
                return int(override.price), resolved_portion_id, resolved_portion_name, "outlet_override"

            # 1d. Outlet + Item (Any Portion, Any Channel)
            override = session.execute(
                select(OutletPricingOverride).filter_by(
                    outlet_id=o_id,
                    menu_item_id=menu_item.id,
                    portion_id=None,
                    channel_code=None,
                    active=True,
                )
            ).scalars().first()
            if override:
                return int(override.price), resolved_portion_id, resolved_portion_name, "outlet_override"

        # -------------------------------------------------------------------
        # 2. CHANNEL PRICING (Tenant-level Channel Overrides)
        # -------------------------------------------------------------------
        if channel_code and channel_code != "dine_in":
            if resolved_portion_id:
                cp = session.execute(
                    select(ChannelPricing).filter_by(
                        menu_item_id=menu_item.id,
                        portion_id=resolved_portion_id,
                        channel_code=channel_code,
                        active=True,
                    )
                ).scalars().first()
                if cp:
                    return int(cp.price), resolved_portion_id, resolved_portion_name, "channel_pricing"

            cp = session.execute(
                select(ChannelPricing).filter_by(
                    menu_item_id=menu_item.id,
                    portion_id=None,
                    channel_code=channel_code,
                    active=True,
                )
            ).scalars().first()
            if cp:
                return int(cp.price), resolved_portion_id, resolved_portion_name, "channel_pricing"

        # -------------------------------------------------------------------
        # 3. RELATIONAL ITEM PORTION
        # -------------------------------------------------------------------
        if matched_portion:
            return int(matched_portion.price), matched_portion.id, matched_portion.name, "relational_portion"

        # -------------------------------------------------------------------
        # 4. LEGACY PAPER_MENU_PORTIONS FALLBACK
        # -------------------------------------------------------------------
        from services.portion_pricing import portion_options_for_name
        options = portion_options_for_name(getattr(menu_item, "name", ""))
        if options:
            p_key = normalized_portion_name or "full"
            if p_key == "half":
                p_key = "single"
            if p_key in options:
                return int(options[p_key]), None, p_key, "legacy_dictionary"
            if "full" in options:
                return int(options["full"]), None, "full", "legacy_dictionary"


        # -------------------------------------------------------------------
        # 5. BASE CATALOG PRICE
        # -------------------------------------------------------------------
        return int(menu_item.price or 0), None, resolved_portion_name, "base_price"
