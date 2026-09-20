"""
Kitchen SLA Pacing Engine — Phase 3D

Orchestrates multi-station kitchens by computing target_completion_time
for every KOT item so that all items from a single order arrive on the
pass simultaneously, regardless of which station prepared them.

Algorithm:
  1. Find the item with the longest prep_time_seconds in the order (the
     "anchor" or "critical path" item).
  2. For each station, its target_completion_time = anchor_fire_time +
     anchor_prep_time.
  3. Items at faster stations are FIRED LATER so they complete at the same
     wall-clock moment as the slowest station.

Usage:
  from services.sla_engine import SLAEngine

  # Call after KOTs are generated but before session.commit():
  SLAEngine.stamp_completion_times(session, order)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import KOT, KOTItem, MenuItem

logger = logging.getLogger(__name__)

# Default prep time when menu_item.prep_time_seconds is None/0
DEFAULT_PREP_TIME_SECONDS = 600  # 10 min


class SLAEngine:
    """Static utility class for kitchen SLA pacing."""

    @staticmethod
    def stamp_completion_times(session: Session, order_id) -> None:
        """
        Compute and persist target_completion_time for every KOTItem
        belonging to the given order_id.
        """
        now = datetime.now(timezone.utc)

        # Load all KOTs + KOT items for this order
        kots = (
            session.execute(
                select(KOT).where(KOT.order_id == order_id, KOT.status != "CANCELLED")
            )
            .scalars()
            .all()
        )
        if not kots:
            return

        # Gather all menu_item prep times across every station
        all_items: list[KOTItem] = []
        for kot in kots:
            all_items.extend(kot.items)

        if not all_items:
            return

        # Build menu_item_id → prep_time_seconds map
        menu_item_ids = {item.menu_item_id for item in all_items}
        menu_items = (
            session.execute(
                select(MenuItem).where(MenuItem.id.in_(menu_item_ids))
            )
            .scalars()
            .all()
        )
        prep_time_map = {
            mi.id: (mi.prep_time_seconds or DEFAULT_PREP_TIME_SECONDS)
            for mi in menu_items
        }

        # Calculate critical-path (max) prep time for the whole order
        max_prep_seconds = max(
            prep_time_map.get(item.menu_item_id, DEFAULT_PREP_TIME_SECONDS)
            for item in all_items
        )
        target_completion = now + timedelta(seconds=max_prep_seconds)

        # Stamp every KOT item with this target
        for item in all_items:
            item.target_completion_time = target_completion
            item_prep = prep_time_map.get(item.menu_item_id, DEFAULT_PREP_TIME_SECONDS)
            delay_seconds = max_prep_seconds - item_prep
            # fire_at = now + delay_seconds (stored as a tag on the station KOT)
            if delay_seconds > 0 and item.kot:
                # Annotate the KOT's expected_fire_time so pacing scheduler can use it
                if not hasattr(item.kot, "_fire_delay"):
                    item.kot._fire_delay = delay_seconds  # transient; used by scheduler

        logger.info(
            "SLA Engine: order %s — critical path=%ds, target_completion=%s, %d items stamped",
            order_id,
            max_prep_seconds,
            target_completion.isoformat(),
            len(all_items),
        )

    @staticmethod
    def get_sla_status(item: KOTItem) -> str:
        """
        Returns 'on_time', 'at_risk', or 'late' for a single KOT item.
        """
        if not item.target_completion_time:
            return "unknown"
        now = datetime.now(timezone.utc)
        remaining = (item.target_completion_time - now).total_seconds()
        if item.status in ("READY", "SERVED"):
            return "on_time"
        if remaining <= 0:
            return "late"
        if remaining <= 120:  # within 2 min of deadline
            return "at_risk"
        return "on_time"

    @staticmethod
    def get_order_sla_summary(session: Session, order_id) -> dict:
        """
        Returns aggregated SLA health for an order:
        {
          "status": "on_time" | "at_risk" | "late",
          "items_late": 3,
          "items_at_risk": 1,
          "items_on_time": 5,
          "target_completion": "ISO string",
        }
        """
        kots = (
            session.execute(
                select(KOT).where(KOT.order_id == order_id, KOT.status != "CANCELLED")
            )
            .scalars()
            .all()
        )
        counts = {"on_time": 0, "at_risk": 0, "late": 0, "unknown": 0}
        target: Optional[datetime] = None

        for kot in kots:
            for item in kot.items:
                if target is None and item.target_completion_time:
                    target = item.target_completion_time
                status = SLAEngine.get_sla_status(item)
                counts[status] = counts.get(status, 0) + 1

        worst = "on_time"
        if counts["late"] > 0:
            worst = "late"
        elif counts["at_risk"] > 0:
            worst = "at_risk"

        return {
            "status": worst,
            "items_late": counts["late"],
            "items_at_risk": counts["at_risk"],
            "items_on_time": counts["on_time"],
            "target_completion": target.isoformat() if target else None,
        }
