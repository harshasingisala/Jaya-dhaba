"""
Enterprise Consolidated Financials & Group P&L Service.
Consolidates Multi-Outlet Gross Revenue, Recipe COGS, Labor Costs, Overheads, and Net Operating Margins.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    Outlet,
    Order,
    OrderCogsSnapshot,
    PayrollRun,
    FranchiseRoyaltyLedger,
    AggregatorOrderReconciliation,
)

logger = logging.getLogger(__name__)


class EnterpriseFinancialService:
    """Production service generating consolidated P&L statements across enterprise restaurant groups."""

    @staticmethod
    def generate_group_pnl(
        session: Session,
        tenant_id: uuid.UUID,
        month_period: str,  # YYYY-MM
        group_id: Optional[str] = None,
        brand_id: Optional[str] = None,
        outlet_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Calculates the complete Group-level P&L statement for a specified month:
        1. Net Sales (Gross Sales - Discounts)
        2. COGS (Direct material cost from dish recipes)
        3. Gross Profit = Net Sales - COGS
        4. Labor Cost (Total Payroll Runs in month)
        5. Prime Cost = COGS + Labor Cost
        6. Operating Overheads (Platform commissions, delivery charges, royalties)
        7. Net Operating Profit = Gross Profit - Labor Cost - Overheads
        """
        query = select(Outlet).where(
            and_(Outlet.tenant_id == tenant_id, Outlet.status == "active")
        )
        if outlet_id:
            oid = uuid.UUID(str(outlet_id)) if isinstance(outlet_id, str) else outlet_id
            query = query.where(Outlet.id == oid)
        elif brand_id:
            bid = uuid.UUID(str(brand_id)) if isinstance(brand_id, str) else brand_id
            query = query.where(Outlet.brand_id == bid)
        elif group_id:
            gid = uuid.UUID(str(group_id)) if isinstance(group_id, str) else group_id
            query = query.where(Outlet.group_id == gid)

        outlets = session.execute(query).scalars().all()
        outlet_ids = [o.id for o in outlets]

        # 1. Orders & Sales
        orders = session.execute(
            select(Order).where(
                and_(
                    Order.outlet_id.in_(outlet_ids),
                    Order.status.in_(["settled", "paid", "completed", "DELIVERED"]),
                )
            )
        ).scalars().all()

        month_orders = [
            o for o in orders
            if o.created_at and o.created_at.strftime("%Y-%m") == month_period
        ]

        gross_sales_paise = sum(getattr(o, "subtotal", 0) or 0 for o in month_orders)
        discount_paise = sum(getattr(o, "discount_amount", 0) or 0 for o in month_orders)
        net_sales_paise = sum(getattr(o, "total", 0) or 0 for o in month_orders)

        gross_sales = (Decimal(gross_sales_paise) / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        discounts = (Decimal(discount_paise) / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        net_sales = (Decimal(net_sales_paise) / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # 2. COGS
        month_order_ids = [o.id for o in month_orders]
        cogs_snapshots = session.execute(
            select(OrderCogsSnapshot).where(OrderCogsSnapshot.order_id.in_(month_order_ids))
        ).scalars().all() if month_order_ids else []

        if cogs_snapshots:
            total_cogs = sum((s.total_cogs for s in cogs_snapshots), Decimal("0.00")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            is_cogs_estimated = False
            cogs_provenance = "EXACT_RECIPE_AUDITED"
            cogs_confidence = "100%"
            provenance_notes = "COGS calculated from exact ingredient recipe batch depletion snapshots."
        elif net_sales > Decimal("0.00"):
            # Fallback benchmark estimation: 32% standard food cost
            total_cogs = (net_sales * Decimal("0.32")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            is_cogs_estimated = True
            cogs_provenance = "ESTIMATED_BENCHMARK_32_PCT"
            cogs_confidence = "ESTIMATED"
            provenance_notes = "Estimated benchmark food cost (32%) applied due to absence of recipe COGS snapshots for this period."
        else:
            total_cogs = Decimal("0.00")
            is_cogs_estimated = False
            cogs_provenance = "ZERO_SALES"
            cogs_confidence = "EXACT"
            provenance_notes = "Zero net sales in selected period."

        gross_profit = (net_sales - total_cogs).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        gross_margin_pct = (
            round(float(gross_profit / net_sales * 100), 2)
            if net_sales > Decimal("0.00")
            else 0.0
        )

        # 3. Labor Cost
        payroll_runs = session.execute(
            select(PayrollRun).where(
                and_(
                    PayrollRun.outlet_id.in_(outlet_ids),
                    PayrollRun.payroll_month == month_period,
                    PayrollRun.status.in_(["approved", "disbursed", "draft"]),
                )
            )
        ).scalars().all()

        total_labor_cost = sum((p.total_gross for p in payroll_runs), Decimal("0.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        prime_cost = (total_cogs + total_labor_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        prime_cost_pct = (
            round(float(prime_cost / net_sales * 100), 2)
            if net_sales > Decimal("0.00")
            else 0.0
        )

        # 4. Operating Overheads (Aggregator commissions + Franchise royalties)
        reconciliations = session.execute(
            select(AggregatorOrderReconciliation).where(
                and_(
                    AggregatorOrderReconciliation.outlet_id.in_(outlet_ids),
                    AggregatorOrderReconciliation.order_id.in_(month_order_ids),
                )
            )
        ).scalars().all() if month_order_ids else []

        platform_commissions = sum(
            ((r.commission_deducted or Decimal("0.00")) for r in reconciliations), Decimal("0.00")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        franchise_ledgers = session.execute(
            select(FranchiseRoyaltyLedger).where(
                and_(
                    FranchiseRoyaltyLedger.outlet_id.in_(outlet_ids),
                    FranchiseRoyaltyLedger.billing_period == month_period,
                )
            )
        ).scalars().all()
        franchise_royalties = sum(
            (fl.total_due for fl in franchise_ledgers), Decimal("0.00")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total_overheads = (platform_commissions + franchise_royalties).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # 5. Net Operating Profit (EBITDA Estimate)
        net_operating_profit = (gross_profit - total_labor_cost - total_overheads).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        net_margin_pct = (
            round(float(net_operating_profit / net_sales * 100), 2)
            if net_sales > Decimal("0.00")
            else 0.0
        )

        return {
            "tenant_id": str(tenant_id),
            "period": month_period,
            "financial_summary": {
                "gross_sales": float(gross_sales),
                "discounts": float(discounts),
                "net_sales": float(net_sales),
                "cost_of_goods_sold": float(total_cogs),
                "gross_profit": float(gross_profit),
                "gross_margin_pct": gross_margin_pct,
                "labor_cost": float(total_labor_cost),
                "prime_cost": float(prime_cost),
                "prime_cost_pct": prime_cost_pct,
                "operating_overheads": {
                    "platform_commissions": float(platform_commissions),
                    "franchise_royalties": float(franchise_royalties),
                    "total_overheads": float(total_overheads),
                },
                "net_operating_profit": float(net_operating_profit),
                "net_margin_pct": net_margin_pct,
                "provenance": {
                    "cogs_method": cogs_provenance,
                    "is_cogs_estimated": is_cogs_estimated,
                    "cogs_confidence": cogs_confidence,
                    "provenance_notes": provenance_notes,
                    "order_count": len(month_orders),
                    "recipe_snapshot_count": len(cogs_snapshots),
                },
            },
        }
