"""
Executive Daily Morning Briefing Synthesizer.
Automatically generates grounded executive intelligence briefings for restaurant owners.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta, date
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session

from models import (
    Order,
    OrderItem,
    MenuItem,
    RawMaterial,
    StockBatch,
    DailyClosure,
    AggregatorOrderReconciliation,
    Outlet,
)

logger = logging.getLogger(__name__)


class ExecutiveBriefingEngine:
    """Production service synthesizing autonomous daily morning briefings for owners."""

    @staticmethod
    def generate_daily_briefing(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        target_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Synthesizes operational, financial, and inventory data into an executive morning briefing:
        1. Yesterday's Revenue & Volume vs Target
        2. Top 3 Revenue Driving Dishes
        3. Inventory Stockout / Low-Stock Alerts
        4. Aggregator Reconciliation Status & Variances
        5. Actionable Owner Directives
        """
        briefing_date = target_date or (datetime.now(timezone.utc).date() - timedelta(days=1))
        date_str = briefing_date.isoformat()

        outlet = session.execute(
            select(Outlet).where(Outlet.id == outlet_id)
        ).scalars().first()
        outlet_name = outlet.name if outlet else "Restaurant"

        # 1. Orders & Sales
        orders = session.execute(
            select(Order).where(
                and_(
                    Order.outlet_id == outlet_id,
                    Order.status.in_(["settled", "paid", "completed", "DELIVERED"]),
                )
            )
        ).scalars().all()

        day_orders = [
            o for o in orders
            if o.created_at and o.created_at.date().isoformat() == date_str
        ]

        revenue_paise = sum(getattr(o, "total", 0) or 0 for o in day_orders)
        net_revenue = revenue_paise / 100.0
        orders_count = len(day_orders)
        avg_check = round(net_revenue / orders_count, 2) if orders_count else 0.0

        # 2. Top Selling Dishes
        item_counts: Dict[str, int] = {}
        for o in day_orders:
            for it in o.items:
                name = it.menu_item.name if it.menu_item else "Item"
                item_counts[name] = item_counts.get(name, 0) + it.qty

        top_dishes = sorted(item_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        top_dishes_formatted = [{"name": name, "quantity_sold": qty} for name, qty in top_dishes]

        # 3. Critical Low Stock Alerts
        raw_materials = session.execute(
            select(RawMaterial).where(RawMaterial.outlet_id == outlet_id)
        ).scalars().all()

        critical_stock = []
        for rm in raw_materials:
            # sum remaining quantity across active batches
            batches = session.execute(
                select(StockBatch).where(
                    and_(
                        StockBatch.raw_material_id == rm.id,
                        StockBatch.remaining_quantity > 0,
                    )
                )
            ).scalars().all()
            curr_stock = sum((b.remaining_quantity for b in batches), Decimal("0.000"))
            if curr_stock <= (rm.reorder_level or Decimal("5.000")):
                critical_stock.append({
                    "material_name": rm.name,
                    "current_stock": float(curr_stock),
                    "reorder_threshold": float(rm.reorder_level or 5.0),
                    "unit": rm.unit or "kg",
                })

        # 4. Aggregator Payout Reconciliation Variances
        reconciliations = session.execute(
            select(AggregatorOrderReconciliation).where(
                AggregatorOrderReconciliation.outlet_id == outlet_id
            )
        ).scalars().all()
        day_recons = [
            r for r in reconciliations
            if r.created_at and r.created_at.date().isoformat() == date_str
        ]
        disputed_recons = [r for r in day_recons if r.reconciliation_status in ["DISPUTED", "VARIANCE"]]
        variance_total = sum((r.variance for r in disputed_recons), Decimal("0.00"))

        # 5. Autonomous Actionable Recommendations
        recommendations = []
        if critical_stock:
            materials = ", ".join([c["material_name"] for c in critical_stock[:2]])
            recommendations.append(f"Reorder low stock raw materials urgently: {materials}")
        if disputed_recons:
            recommendations.append(f"Review {len(disputed_recons)} aggregator orders with payout variance of INR {float(variance_total):.2f}")
        if orders_count > 0 and avg_check < 400.0:
            recommendations.append("Train floor staff on table upselling to increase average ticket size")
        if not recommendations:
            recommendations.append("Operations running smoothly within target performance benchmarks.")

        return {
            "outlet_name": outlet_name,
            "briefing_date": date_str,
            "headline": f"Daily Executive Briefing for {briefing_date.strftime('%A, %b %d, %Y')}",
            "kpi_summary": {
                "net_revenue": float(net_revenue),
                "orders_count": orders_count,
                "average_check_size": avg_check,
            },
            "top_selling_dishes": top_dishes_formatted,
            "critical_stock_alerts": critical_stock,
            "aggregator_variance_count": len(disputed_recons),
            "aggregator_variance_amount": float(variance_total),
            "owner_recommendations": recommendations,
        }
