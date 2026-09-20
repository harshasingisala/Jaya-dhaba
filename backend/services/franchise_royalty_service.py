"""
Franchise Royalty & Commercial Agreement Service.
Calculates net sales royalty obligations, flat fees, and tracks monthly franchise settlements.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session

from models import (
    FranchiseAgreement,
    FranchiseRoyaltyLedger,
    Order,
    Outlet,
)

logger = logging.getLogger(__name__)


class FranchiseRoyaltyService:
    """Production service managing franchise agreements and automated royalty calculation."""

    @staticmethod
    def create_agreement(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        franchisee_name: str,
        franchisee_contact: str = "",
        royalty_percentage: Decimal = Decimal("5.00"),
        flat_monthly_fee: Decimal = Decimal("0.00"),
        agreement_start_date: Optional[datetime] = None,
        agreement_end_date: Optional[datetime] = None,
    ) -> FranchiseAgreement:
        """Creates a commercial franchise agreement for an outlet."""
        now = datetime.now(timezone.utc)
        start = agreement_start_date or now
        end = agreement_end_date or (now.replace(year=now.year + 3))

        agreement = FranchiseAgreement(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            franchisee_name=franchisee_name,
            franchisee_contact=franchisee_contact,
            royalty_percentage=royalty_percentage,
            flat_monthly_fee=flat_monthly_fee,
            agreement_start_date=start,
            agreement_end_date=end,
            status="active",
        )
        session.add(agreement)
        session.flush()
        return agreement

    @staticmethod
    def calculate_monthly_royalty(
        session: Session,
        outlet_id: uuid.UUID,
        billing_period: str,  # YYYY-MM
    ) -> FranchiseRoyaltyLedger:
        """
        Calculates the royalty ledger entry for an outlet based on settled orders in the billing period.
        Formula:
        Royalty = (Net Sales * Royalty%) + Flat Fee
        """
        agreement = session.execute(
            select(FranchiseAgreement).where(
                and_(
                    FranchiseAgreement.outlet_id == outlet_id,
                    FranchiseAgreement.status == "active",
                )
            )
        ).scalars().first()

        if not agreement:
            raise ValueError(f"No active franchise agreement found for outlet {outlet_id}")

        # Compute total gross and net sales for orders in this month
        # In our models, order.total is stored in paise (integer cents)
        orders = session.execute(
            select(Order).where(
                and_(
                    Order.outlet_id == outlet_id,
                    Order.status.in_(["settled", "paid", "completed", "DELIVERED"]),
                )
            )
        ).scalars().all()

        # Filter by billing_period in created_at
        month_orders = [
            o for o in orders
            if o.created_at and o.created_at.strftime("%Y-%m") == billing_period
        ]

        gross_sales_paise = sum(getattr(o, "subtotal", 0) or 0 for o in month_orders)
        net_sales_paise = sum(getattr(o, "total", 0) or 0 for o in month_orders)

        gross_sales = (Decimal(gross_sales_paise) / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        net_sales = (Decimal(net_sales_paise) / Decimal("100.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        calculated_royalty = (net_sales * (agreement.royalty_percentage / Decimal("100.00"))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total_due = (calculated_royalty + agreement.flat_monthly_fee).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        ledger = session.execute(
            select(FranchiseRoyaltyLedger).where(
                and_(
                    FranchiseRoyaltyLedger.outlet_id == outlet_id,
                    FranchiseRoyaltyLedger.billing_period == billing_period,
                )
            )
        ).scalars().first()

        if not ledger:
            ledger = FranchiseRoyaltyLedger(
                id=uuid.uuid4(),
                tenant_id=agreement.tenant_id,
                outlet_id=outlet_id,
                agreement_id=agreement.id,
                billing_period=billing_period,
                gross_sales=gross_sales,
                net_sales=net_sales,
                calculated_royalty=calculated_royalty,
                flat_fee=agreement.flat_monthly_fee,
                total_due=total_due,
                paid_amount=Decimal("0.00"),
                status="invoiced",
            )
            session.add(ledger)
        else:
            ledger.gross_sales = gross_sales
            ledger.net_sales = net_sales
            ledger.calculated_royalty = calculated_royalty
            ledger.flat_fee = agreement.flat_monthly_fee
            ledger.total_due = total_due
            if ledger.status == "pending":
                ledger.status = "invoiced"

        session.flush()
        return ledger

    @staticmethod
    def record_royalty_payment(
        session: Session,
        ledger_id: uuid.UUID,
        paid_amount: Decimal,
    ) -> FranchiseRoyaltyLedger:
        """Records a franchise royalty settlement payment."""
        ledger = session.execute(
            select(FranchiseRoyaltyLedger).where(FranchiseRoyaltyLedger.id == ledger_id)
        ).scalars().first()
        if not ledger:
            raise ValueError(f"Royalty ledger {ledger_id} not found.")

        ledger.paid_amount += paid_amount
        if ledger.paid_amount >= ledger.total_due:
            ledger.status = "paid"

        session.flush()
        return ledger
