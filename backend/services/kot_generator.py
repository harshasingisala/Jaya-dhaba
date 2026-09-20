from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timezone
import uuid
from typing import List, Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from models import KitchenStation, MenuItem, Order, OrderItem, KOT, KOTItem

logger = logging.getLogger(__name__)


def allocate_kot_number(session: Session) -> int:
    """
    Allocates a sequential, concurrency-safe KOT number using the order_number_counter table.
    """
    row = session.execute(
        text(
            """
            UPDATE order_number_counter
            SET next_value = next_value + 1
            WHERE name = 'kots'
            RETURNING next_value - 1 AS kot_number
            """
        )
    ).mappings().one_or_none()

    if row is None:
        # Counter was not initialized; seed it starting at 1001
        session.execute(
            text("INSERT INTO order_number_counter (name, next_value) VALUES ('kots', 1002)")
        )
        return 1001

    return int(row["kot_number"])


def resolve_station_for_item(session: Session, menu_item: Optional[MenuItem]) -> KitchenStation:
    """
    Resolves the target kitchen station for an item.
    Priority:
    1. Item-level station_id override on MenuItem
    2. Category-level station_id on MenuCategory
    3. Default to 'Main Kitchen'
    """
    if menu_item and menu_item.station_id:
        st = session.get(KitchenStation, menu_item.station_id)
        if st and st.active:
            return st

    if menu_item and menu_item.category and menu_item.category.station_id:
        st = session.get(KitchenStation, menu_item.category.station_id)
        if st and st.active:
            return st

    # Fallback to Main Kitchen or first active station
    default_st = session.execute(
        select(KitchenStation).where(KitchenStation.name == "Main Kitchen", KitchenStation.active == True)
    ).scalars().first()

    if not default_st:
        default_st = session.execute(
            select(KitchenStation).where(KitchenStation.active == True).order_by(KitchenStation.display_order)
        ).scalars().first()

    if not default_st:
        # Create default station if none exists
        default_st = KitchenStation(name="Main Kitchen", code="MAIN", display_order=10)
        session.add(default_st)
        session.flush()

    return default_st


def generate_kots_for_order(
    session: Session,
    order: Order,
    order_items: Optional[List[OrderItem]] = None,
    kot_type: str = "REGULAR",
    priority: str = "NORMAL",
    waiter_id: Optional[uuid.UUID] = None,
    waiter_name: str = "",
) -> List[KOT]:
    """
    Generates station-specific KOT tickets for the given order and items.
    Items destined for different stations receive distinct KOT numbers.
    """
    target_items = order_items if order_items is not None else order.items
    if not target_items:
        return []

    # Filter only items with positive quantity
    valid_items = [item for item in target_items if (item.qty or 0) > 0]
    if not valid_items:
        return []

    # Group items by kitchen station
    station_groups: dict[uuid.UUID, list[tuple[KitchenStation, OrderItem]]] = defaultdict(list)
    for oi in valid_items:
        station = resolve_station_for_item(session, oi.menu_item)
        station_groups[station.id].append((station, oi))

    created_kots: List[KOT] = []
    now = datetime.now(timezone.utc)
    effective_waiter_name = waiter_name or order.waiter_name or ""

    for station_id, pairs in station_groups.items():
        station = pairs[0][0]
        kot_num = allocate_kot_number(session)

        kot = KOT(
            kot_number=kot_num,
            order_id=order.id,
            station_id=station.id,
            table_id=order.table_id,
            waiter_id=waiter_id or getattr(order, 'waiter_id', None) or order.user_id,
            waiter_name=effective_waiter_name,
            kot_type=kot_type,
            status="PENDING",
            priority=priority,
            created_at=now,
        )
        session.add(kot)
        session.flush()

        for st, oi in pairs:
            kot_item = KOTItem(
                kot_id=kot.id,
                order_item_id=oi.id,
                menu_item_id=oi.menu_item_id,
                quantity=oi.qty,
                notes=oi.special_note or "",
                status="PENDING",
                created_at=now,
            )
            session.add(kot_item)
            oi.status = "pending"

        created_kots.append(kot)

    session.flush()
    return created_kots


# Alias for backwards compatibility
generate_kot_for_order = generate_kots_for_order
