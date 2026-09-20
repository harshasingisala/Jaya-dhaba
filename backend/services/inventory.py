from __future__ import annotations

import uuid
from typing import Optional
from sqlalchemy import select
from models import InventoryItem, Order, OrderItem, StockTransaction


def deduct_stock_for_order(session, order_id: uuid.UUID, actor_id: Optional[uuid.UUID] = None) -> bool:
    """
    Authoritative Exactly-Once Inventory Deduction.
    Participates in the caller's active database transaction (DOES NOT COMMIT).
    Enforces idempotency via:
      1. order.inventory_deducted flag check
      2. Unique reference_key per item (order:{order_id}:item:{item_id})
      3. Row-level transaction coordination
    """
    order = session.execute(
        select(Order).filter_by(id=order_id)
    ).scalar_one_or_none()

    if not order:
        return False

    # Application-level idempotency guard
    if getattr(order, "inventory_deducted", False):
        return False

    # 1. Phase 3B Authoritative BOM & FIFO/FEFO Depletion & COGS Snapshot
    try:
        from services.cogs_engine import process_order_cogs_and_depletion
        process_order_cogs_and_depletion(session, order.id, actor_id=actor_id)
    except Exception as e:
        from services.fifo_fefo_engine import InsufficientStockError
        if isinstance(e, InsufficientStockError):
            raise e

    order_items = session.execute(
        select(OrderItem).filter_by(order_id=order_id)
    ).scalars().all()

    deducted_any = False
    for item in order_items:
        inventory = session.execute(
            select(InventoryItem).filter_by(menu_item_id=item.menu_item_id)
        ).scalar_one_or_none()

        if not inventory:
            continue

        ref_key = f"order:{order_id}:item:{item.id}"
        existing_tx = session.execute(
            select(StockTransaction).filter_by(reference_key=ref_key)
        ).scalar_one_or_none()

        if existing_tx:
            continue

        delta = -float(item.qty)
        inventory.quantity += delta

        tx = StockTransaction(
            inventory_item_id=inventory.id,
            order_id=order.id,
            reference_key=ref_key,
            delta=delta,
            type="deduction",
            reason=f"Order #{order.order_number}",
            created_by=actor_id,
        )
        session.add(tx)
        deducted_any = True

    order.inventory_deducted = True
    # Deliberately DO NOT commit here. The caller's transaction boundary controls commit / rollback.
    return deducted_any
