"""
Omnichannel Menu & Price Synchronization Service:
- Manages channel-specific pricing markups and fixed price overrides.
- Ensures canonical server prices are NEVER overwritten by aggregators.
- Controls item 86ing per channel.
- Automatically triggers 86ing when raw inventory reaches zero.
- Maintains retry queues and audit logs for external menu push operations.
"""
from __future__ import annotations
import uuid
import logging
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import MenuItem, MenuCategory, OmnichannelChannel, ChannelMenuOverride, MenuSyncLog
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

logger = logging.getLogger("ChannelMenuSync")


class ChannelMenuSyncService:
    """Service managing multi-channel menu state, markups, and availability."""

    @staticmethod
    def get_channel_catalog(
        session: Session,
        channel_code: str,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> Dict[str, Any]:
        """
        Returns full menu catalog calculated for the specific channel.
        Applies channel markup and individual item overrides.
        """
        code = channel_code.upper().strip()
        channel = session.execute(
            select(OmnichannelChannel).filter_by(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                channel_code=code
            )
        ).scalar_one_or_none()

        default_markup = channel.markup_percent if channel else Decimal("0.00")

        # Fetch all active items
        items = session.execute(
            select(MenuItem).filter(MenuItem.deleted_at.is_(None)).order_by(MenuItem.name)
        ).scalars().all()

        # Fetch active overrides for this channel
        overrides = session.execute(
            select(ChannelMenuOverride).filter_by(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                channel_code=code
            )
        ).scalars().all()
        override_map = {ov.menu_item_id: ov for ov in overrides}

        catalog = []
        for it in items:
            ov = override_map.get(it.id)
            is_avail = ov.is_available if ov else True
            is_86 = ov.is_86ed if ov else False

            base_price = Decimal(str(it.price))
            if ov and ov.channel_price is not None:
                effective_price = Decimal(str(ov.channel_price))
            else:
                markup_to_use = ov.channel_markup_percent if (ov and ov.channel_markup_percent is not None) else default_markup
                effective_price = (base_price * (Decimal("1.00") + markup_to_use / Decimal("100.00"))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

            catalog.append({
                "menu_item_id": str(it.id),
                "name": it.name,
                "category_id": str(it.category_id) if it.category_id else None,
                "canonical_price": float(base_price),
                "base_price": float(base_price),
                "channel_price": float(effective_price),
                "markup_applied_percent": float(default_markup if not (ov and ov.channel_markup_percent is not None) else ov.channel_markup_percent),
                "is_available": is_avail and not is_86,
                "is_86ed": is_86,
                "reason": ov.reason if ov else None,
            })

        return {
            "channel_code": code,
            "channel_display_name": channel.display_name if channel else code,
            "default_markup_percent": float(default_markup),
            "item_count": len(catalog),
            "items": catalog,
        }

    @staticmethod
    def set_item_override(
        session: Session,
        channel_code: str,
        menu_item_id: uuid.UUID,
        is_available: Optional[bool] = None,
        is_86ed: Optional[bool] = None,
        channel_price: Optional[Decimal] = None,
        channel_markup_percent: Optional[Decimal] = None,
        reason: Optional[str] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> ChannelMenuOverride:
        code = channel_code.upper().strip()
        ov = session.execute(
            select(ChannelMenuOverride).filter_by(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                channel_code=code,
                menu_item_id=menu_item_id
            )
        ).scalar_one_or_none()

        if not ov:
            ov = ChannelMenuOverride(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                channel_code=code,
                menu_item_id=menu_item_id,
            )
            session.add(ov)

        if is_available is not None:
            ov.is_available = is_available
        if is_86ed is not None:
            ov.is_86ed = is_86ed
        if channel_price is not None:
            ov.channel_price = channel_price
        if channel_markup_percent is not None:
            ov.channel_markup_percent = channel_markup_percent
        if reason is not None:
            ov.reason = reason

        session.flush()

        # Log menu sync event
        sync_log = MenuSyncLog(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            channel_code=code,
            action="STOCK_86" if is_86ed else "PRICE_UPDATE",
            status="SUCCESS",
            payload={
                "menu_item_id": str(menu_item_id),
                "is_86ed": ov.is_86ed,
                "channel_price": float(ov.channel_price) if ov.channel_price is not None else None,
                "reason": reason,
            },
            synced_at=datetime.now(timezone.utc),
        )
        session.add(sync_log)
        session.flush()

        return ov

    @staticmethod
    def auto_86_on_inventory_depletion(
        session: Session,
        menu_item_id: uuid.UUID,
        reason: str = "Automated 86: Raw ingredient inventory depleted",
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> List[ChannelMenuOverride]:
        """Automatically marks an item as 86ed across all delivery channels when inventory reaches 0."""
        channels = session.execute(
            select(OmnichannelChannel).filter_by(tenant_id=tenant_id, outlet_id=outlet_id, is_enabled=True)
        ).scalars().all()

        updated = []
        for ch in channels:
            ov = ChannelMenuSyncService.set_item_override(
                session=session,
                channel_code=ch.channel_code,
                menu_item_id=menu_item_id,
                is_86ed=True,
                reason=reason,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            updated.append(ov)

        logger.info(f"Auto-86ed menu_item {menu_item_id} across {len(updated)} channels")
        return updated
