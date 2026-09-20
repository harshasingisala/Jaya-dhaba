"""
Multi-Outlet Command Center & Executive Aggregation Service.
Consolidates real-time operational metrics across satellite locations and brands.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, date
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session

from models import (
    Outlet,
    Order,
    OrderItem,
    KitchenStationTicket,
    RawMaterial,
    StockBatch,
)

logger = logging.getLogger(__name__)


class MultiOutletCommandService:
    """Production service powering the multi-outlet executive command center."""

    @staticmethod
    def get_consolidated_dashboard(
        session: Session,
        tenant_id: uuid.UUID,
        target_date: Optional[date] = None,
        group_id: Optional[str] = None,
        brand_id: Optional[str] = None,
        outlet_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Consolidates real-time performance across all outlets for a tenant:
        - Total revenue
        - Total orders
        - Channel mix (dine_in, takeaway, delivery, zomato, swiggy)
        - Outlet benchmark rankings
        - Average preparation time per outlet
        """
        query = select(Outlet).where(
            and_(Outlet.tenant_id == tenant_id, Outlet.status == "active")
        )
        if outlet_id:
            query = query.where(Outlet.id == outlet_id)
        elif brand_id:
            query = query.where(Outlet.brand_id == brand_id)
        elif group_id:
            query = query.where(Outlet.group_id == group_id)

        outlets = session.execute(query).scalars().all()

        query_date_str = (target_date or datetime.now(timezone.utc).date()).isoformat()

        outlet_metrics = []
        consolidated_revenue = Decimal("0.00")
        consolidated_orders_count = 0
        channel_breakdown: Dict[str, int] = {}

        for outlet in outlets:
            orders = session.execute(
                select(Order).where(
                    and_(
                        Order.outlet_id == outlet.id,
                        Order.status.in_(["settled", "paid", "completed", "DELIVERED", "CONFIRMED"]),
                    )
                )
            ).scalars().all()

            # Date filter
            day_orders = [
                o for o in orders
                if o.created_at and o.created_at.date().isoformat() == query_date_str
            ]

            outlet_revenue_paise = sum(getattr(o, "total", 0) or 0 for o in day_orders)
            outlet_revenue = (Decimal(outlet_revenue_paise) / Decimal("100.00")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            outlet_order_count = len(day_orders)

            consolidated_revenue += outlet_revenue
            consolidated_orders_count += outlet_order_count

            # Channels
            for o in day_orders:
                ch = getattr(o, "channel", None) or getattr(o, "source", None) or "dine_in"
                channel_breakdown[ch] = channel_breakdown.get(ch, 0) + 1

            # Average prep SLA
            tickets = session.execute(
                select(KitchenStationTicket).where(
                    and_(
                        KitchenStationTicket.outlet_id == outlet.id,
                        KitchenStationTicket.status == "READY",
                    )
                )
            ).scalars().all()

            durations = [
                (t.bumped_at - t.created_at).total_seconds() / 60.0
                for t in tickets
                if t.bumped_at and t.created_at
            ]
            avg_prep_mins = round(sum(durations) / len(durations), 1) if durations else 15.0

            outlet_metrics.append({
                "outlet_id": str(outlet.id),
                "outlet_name": outlet.name,
                "code": outlet.code,
                "revenue": float(outlet_revenue),
                "orders_count": outlet_order_count,
                "average_prep_time_mins": avg_prep_mins,
            })

        # Rank outlets by revenue descending
        outlet_metrics.sort(key=lambda x: x["revenue"], reverse=True)

        return {
            "tenant_id": str(tenant_id),
            "date": query_date_str,
            "active_outlets_count": len(outlets),
            "consolidated_revenue": float(consolidated_revenue),
            "consolidated_orders_count": consolidated_orders_count,
            "channel_distribution": channel_breakdown,
            "outlet_rankings": outlet_metrics,
        }
