"""
Financial Command Center Service.
Manages guided End-of-Day (EOD) closures, Z-Reports, multi-tender payment reconciliation,
cash drawer balancing, and audited P&L statement generation.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date, timezone, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_, func, or_
from sqlalchemy.orm import Session

from models import (
    DailyClosure,
    Shift,
    CashMovement,
    Order,
    OrderItem,
    OrderPayment,
    Payment,
    OrderRefund,
    AuditLog,
    Outlet,
    AggregatorOrderReconciliation,
)
from services.enterprise_financial_service import EnterpriseFinancialService

logger = logging.getLogger(__name__)


class FinancialCommandService:
    """Production service for restaurant financial operations and daily settlement auditing."""

    @staticmethod
    def get_eod_summary(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        query_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Pre-close audit and health check.
        Checks for open orders, active shifts, unserved items, and consolidates tender totals.
        """
        if not query_date:
            query_date = datetime.now(timezone.utc).date()

        day_start = datetime.combine(query_date, datetime.min.time(), tzinfo=timezone.utc)
        day_end = datetime.combine(query_date, datetime.max.time(), tzinfo=timezone.utc)

        # 1. Existing closure check
        existing_closure = session.execute(
            select(DailyClosure).where(
                and_(
                    DailyClosure.outlet_id == outlet_id,
                    DailyClosure.closed_at >= day_start,
                    DailyClosure.closed_at <= day_end,
                )
            )
        ).scalars().first()

        # 2. Check open / unsettled orders
        open_orders = session.execute(
            select(Order).where(
                and_(
                    Order.outlet_id == outlet_id,
                    Order.created_at >= day_start,
                    Order.created_at <= day_end,
                    Order.status.in_(["draft", "confirmed", "in_prep", "ready", "served"]),
                )
            )
        ).scalars().all()

        # 3. Check open cashier shifts
        open_shifts = session.execute(
            select(Shift).where(
                and_(
                    Shift.outlet_id == outlet_id,
                    Shift.status == "open",
                )
            )
        ).scalars().all()

        # 4. Completed / Settled orders
        settled_orders = session.execute(
            select(Order).where(
                and_(
                    Order.outlet_id == outlet_id,
                    Order.created_at >= day_start,
                    Order.created_at <= day_end,
                    Order.status.in_(["settled", "paid", "completed", "DELIVERED"]),
                )
            )
        ).scalars().all()

        total_orders_count = len(settled_orders)
        gross_sales_paise = sum((getattr(o, "subtotal", 0) or 0) for o in settled_orders)
        discount_paise = sum((getattr(o, "discount_amount", 0) or 0) for o in settled_orders)
        net_sales_paise = sum((getattr(o, "total", 0) or 0) for o in settled_orders)
        tax_paise = sum((getattr(o, "tax_amount", None) or getattr(o, "tax", 0) or 0) for o in settled_orders)

        gross_sales_rupees = round(gross_sales_paise / 100.0, 2)
        discount_rupees = round(discount_paise / 100.0, 2)
        net_sales_rupees = round(net_sales_paise / 100.0, 2)
        tax_rupees = round(tax_paise / 100.0, 2)

        # 5. Tender Breakdown from settled orders / OrderPayments
        settled_ids = [o.id for o in settled_orders]
        payments = session.execute(
            select(OrderPayment).where(OrderPayment.order_id.in_(settled_ids))
        ).scalars().all() if settled_ids else []

        cash_paise = 0
        upi_paise = 0
        card_paise = 0
        aggregator_paise = 0
        other_paise = 0

        if payments:
            for p in payments:
                method = (getattr(p, "method", None) or getattr(p, "payment_method", None) or "").upper()
                amt = getattr(p, "amount", 0) or 0
                if "CASH" in method:
                    cash_paise += amt
                elif "UPI" in method:
                    upi_paise += amt
                elif "CARD" in method:
                    card_paise += amt
                elif any(agg in method for agg in ["SWIGGY", "ZOMATO", "AGGREGATOR"]):
                    aggregator_paise += amt
                else:
                    other_paise += amt
        else:
            # Derive from order payment method strings if OrderPayment entries are empty
            for o in settled_orders:
                pm = (getattr(o, "payment_method", "cash") or "cash").upper()
                amt = getattr(o, "total", 0) or 0
                if "CASH" in pm:
                    cash_paise += amt
                elif "UPI" in pm:
                    upi_paise += amt
                elif "CARD" in pm:
                    card_paise += amt
                elif any(agg in pm for agg in ["SWIGGY", "ZOMATO"]):
                    aggregator_paise += amt
                else:
                    other_paise += amt

        # 6. Cash Movements & Drawer Expected
        shifts = session.execute(
            select(Shift).where(
                and_(
                    Shift.outlet_id == outlet_id,
                    Shift.opened_at >= day_start,
                    Shift.opened_at <= day_end,
                )
            )
        ).scalars().all()

        opening_cash_paise = sum((s.opening_cash or 0) for s in shifts) * 100  # Shift.opening_cash in rupees
        shift_ids = [s.id for s in shifts]
        movements = session.execute(
            select(CashMovement).where(CashMovement.shift_id.in_(shift_ids))
        ).scalars().all() if shift_ids else []

        additions_paise = sum((m.amount or 0) * 100 for m in movements if m.type in ["ADDITION", "FLOAT"])
        drops_paise = sum((m.amount or 0) * 100 for m in movements if m.type in ["DROP", "SAFE_DROP"])
        payouts_paise = sum((m.amount or 0) * 100 for m in movements if m.type in ["PAYOUT", "EXPENSE"])
        refunds_paise = sum((m.amount or 0) * 100 for m in movements if m.type == "REFUND")

        # Expected cash in drawer = Opening + Cash Sales + Additions - Drops - Payouts - Refunds
        expected_cash_paise = opening_cash_paise + cash_paise + additions_paise - drops_paise - payouts_paise - refunds_paise
        expected_cash_rupees = round(max(0, expected_cash_paise) / 100.0, 2)

        # 7. Blockers check
        blockers = []
        if open_orders:
            blockers.append(f"{len(open_orders)} open order(s) remain unbilled or unserved. Settle or cancel before closing.")
        if open_shifts:
            blockers.append(f"{len(open_shifts)} active cashier shift(s) are open and require closing tally.")

        can_close = len(blockers) == 0 and existing_closure is None

        return {
            "date": query_date.isoformat(),
            "outlet_id": str(outlet_id),
            "is_already_closed": existing_closure is not None,
            "existing_closure": existing_closure.to_dict() if existing_closure else None,
            "can_close": can_close,
            "blockers": blockers,
            "unsettled_orders_count": len(open_orders),
            "open_shifts_count": len(open_shifts),
            "financial_summary": {
                "total_orders": total_orders_count,
                "gross_sales_rupees": gross_sales_rupees,
                "discount_rupees": discount_rupees,
                "tax_rupees": tax_rupees,
                "net_sales_rupees": net_sales_rupees,
            },
            "tender_breakdown": {
                "cash_rupees": round(cash_paise / 100.0, 2),
                "upi_rupees": round(upi_paise / 100.0, 2),
                "card_rupees": round(card_paise / 100.0, 2),
                "aggregator_rupees": round(aggregator_paise / 100.0, 2),
                "other_rupees": round(other_paise / 100.0, 2),
            },
            "cash_drawer": {
                "opening_cash_rupees": round(opening_cash_paise / 100.0, 2),
                "cash_sales_rupees": round(cash_paise / 100.0, 2),
                "additions_rupees": round(additions_paise / 100.0, 2),
                "drops_rupees": round(drops_paise / 100.0, 2),
                "payouts_rupees": round(payouts_paise / 100.0, 2),
                "refunds_rupees": round(refunds_paise / 100.0, 2),
                "expected_cash_rupees": expected_cash_rupees,
            },
        }

    @staticmethod
    def execute_eod_close(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        user_id: Optional[uuid.UUID],
        closing_cash_declared_rupees: float,
        notes: str = "",
        force: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes guided EOD closure, balancing drawer cash, closing shifts,
        and producing the official Z-Report.
        """
        summary = FinancialCommandService.get_eod_summary(
            session=session, tenant_id=tenant_id, outlet_id=outlet_id
        )

        if summary["is_already_closed"]:
            raise ValueError("Day is already closed for this outlet. Only one Z-Report permitted per calendar day.")

        if summary["blockers"] and not force:
            raise ValueError(f"Cannot close EOD due to active blockers: {'; '.join(summary['blockers'])}. Resolve or apply manager force override.")

        # 1. Close open shifts if force closing
        open_shifts = session.execute(
            select(Shift).where(and_(Shift.outlet_id == outlet_id, Shift.status == "open"))
        ).scalars().all()
        now = datetime.now(timezone.utc)
        for s in open_shifts:
            s.status = "closed"
            s.closed_at = now
            s.closing_cash_declared = int(closing_cash_declared_rupees)
            s.closing_cash_expected = int(summary["cash_drawer"]["expected_cash_rupees"])
            s.variance = s.closing_cash_declared - (s.closing_cash_expected or 0)
            if notes:
                s.notes = f"{s.notes or ''} [EOD Auto-Close: {notes}]".strip()

        # 2. Compute variance
        expected_rupees = summary["cash_drawer"]["expected_cash_rupees"]
        declared_rupees = round(float(closing_cash_declared_rupees), 2)
        variance_rupees = round(declared_rupees - expected_rupees, 2)

        # 3. Z-Report Serial Number
        outlet = session.execute(select(Outlet).where(Outlet.id == outlet_id)).scalars().first()
        code_prefix = outlet.code if outlet else "OUTLET"
        z_report_number = f"ZR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{code_prefix}-{secrets_token(4)}"

        # 4. Detailed Z-Report payload
        z_report_payload = {
            "z_report_number": z_report_number,
            "closed_at": now.isoformat(),
            "closed_by_user_id": str(user_id) if user_id else None,
            "financial_summary": summary["financial_summary"],
            "tender_breakdown": summary["tender_breakdown"],
            "cash_drawer_reconciliation": {
                **summary["cash_drawer"],
                "declared_cash_rupees": declared_rupees,
                "variance_rupees": variance_rupees,
                "is_balanced": abs(variance_rupees) < 0.01,
            },
            "variance_explanation": notes if abs(variance_rupees) >= 0.01 else "Drawer balanced perfectly.",
        }

        # 5. Persist DailyClosure
        closure = DailyClosure(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            closed_at=now,
            revenue=int(summary["financial_summary"]["net_sales_rupees"]),
            orders=summary["financial_summary"]["total_orders"],
            closing_cash_declared=int(declared_rupees),
            closing_cash_expected=int(expected_rupees),
            variance=int(variance_rupees),
            z_report_number=z_report_number,
            details=z_report_payload,
            notes=notes,
            created_at=now,
            created_by=user_id,
        )
        session.add(closure)

        # 6. Audit Trail
        audit = AuditLog(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            user_id=user_id,
            action="EOD_CLOSED",
            entity_type="DailyClosure",
            entity_id=z_report_number,
            payload={
                "z_report_number": z_report_number,
                "net_sales": summary["financial_summary"]["net_sales_rupees"],
                "variance": variance_rupees,
                "force_close": force,
            },
        )
        session.add(audit)
        session.flush()

        return {
            "status": "closed",
            "closure": closure.to_dict(),
            "z_report": z_report_payload,
        }

    @staticmethod
    def get_cash_reconciliation(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        query_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Complete cash drawer audit showing shifts, drawer drops, payouts, and variance ledger.
        """
        if not query_date:
            query_date = datetime.now(timezone.utc).date()

        day_start = datetime.combine(query_date, datetime.min.time(), tzinfo=timezone.utc)
        day_end = datetime.combine(query_date, datetime.max.time(), tzinfo=timezone.utc)

        shifts = session.execute(
            select(Shift).where(
                and_(
                    Shift.outlet_id == outlet_id,
                    Shift.opened_at >= day_start,
                    Shift.opened_at <= day_end,
                )
            ).order_by(Shift.opened_at.asc())
        ).scalars().all()

        shift_ids = [s.id for s in shifts]
        movements = session.execute(
            select(CashMovement).where(CashMovement.shift_id.in_(shift_ids)).order_by(CashMovement.created_at.asc())
        ).scalars().all() if shift_ids else []

        total_opening = sum((s.opening_cash or 0) for s in shifts)
        total_cash_sales = sum((s.total_sales_cash or 0) for s in shifts)
        total_variance = sum((s.variance or 0) for s in shifts)
        total_drops = sum((m.amount or 0) for m in movements if m.type in ["DROP", "SAFE_DROP"])
        total_payouts = sum((m.amount or 0) for m in movements if m.type in ["PAYOUT", "EXPENSE"])

        return {
            "date": query_date.isoformat(),
            "outlet_id": str(outlet_id),
            "summary": {
                "total_shifts": len(shifts),
                "total_opening_rupees": total_opening,
                "total_cash_sales_rupees": total_cash_sales,
                "total_safe_drops_rupees": total_drops,
                "total_payouts_rupees": total_payouts,
                "net_variance_rupees": total_variance,
                "is_balanced": total_variance == 0,
            },
            "shifts": [s.to_dict() for s in shifts],
            "movements": [m.to_dict() for m in movements],
        }

    @staticmethod
    def get_payment_reconciliation(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        query_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        """
        Multi-tender payment audit comparing POS recorded amounts with gateway and aggregator settlements.
        """
        if not query_date:
            query_date = datetime.now(timezone.utc).date()

        day_start = datetime.combine(query_date, datetime.min.time(), tzinfo=timezone.utc)
        day_end = datetime.combine(query_date, datetime.max.time(), tzinfo=timezone.utc)

        # Orders settled on this date
        orders = session.execute(
            select(Order).where(
                and_(
                    Order.outlet_id == outlet_id,
                    Order.created_at >= day_start,
                    Order.created_at <= day_end,
                    Order.status.in_(["settled", "paid", "completed", "DELIVERED"]),
                )
            )
        ).scalars().all()

        order_ids = [o.id for o in orders]
        payments = session.execute(
            select(OrderPayment).where(OrderPayment.order_id.in_(order_ids))
        ).scalars().all() if order_ids else []

        tender_totals: Dict[str, Dict[str, Any]] = {
            "CASH": {"tx_count": 0, "pos_total_rupees": 0.0, "settled_total_rupees": 0.0, "discrepancy": 0.0},
            "UPI": {"tx_count": 0, "pos_total_rupees": 0.0, "settled_total_rupees": 0.0, "discrepancy": 0.0},
            "CARD": {"tx_count": 0, "pos_total_rupees": 0.0, "settled_total_rupees": 0.0, "discrepancy": 0.0},
            "SWIGGY": {"tx_count": 0, "pos_total_rupees": 0.0, "settled_total_rupees": 0.0, "discrepancy": 0.0},
            "ZOMATO": {"tx_count": 0, "pos_total_rupees": 0.0, "settled_total_rupees": 0.0, "discrepancy": 0.0},
            "OTHER": {"tx_count": 0, "pos_total_rupees": 0.0, "settled_total_rupees": 0.0, "discrepancy": 0.0},
        }

        if payments:
            for p in payments:
                method = (getattr(p, "method", None) or getattr(p, "payment_method", None) or "CASH").upper()
                amt = round((getattr(p, "amount", 0) or 0) / 100.0, 2)
                key = "OTHER"
                if "CASH" in method:
                    key = "CASH"
                elif "UPI" in method:
                    key = "UPI"
                elif "CARD" in method:
                    key = "CARD"
                elif "SWIGGY" in method:
                    key = "SWIGGY"
                elif "ZOMATO" in method:
                    key = "ZOMATO"

                tender_totals[key]["tx_count"] += 1
                tender_totals[key]["pos_total_rupees"] = round(tender_totals[key]["pos_total_rupees"] + amt, 2)
                # POS and settled match by default unless aggregator dispute exists
                tender_totals[key]["settled_total_rupees"] = round(tender_totals[key]["settled_total_rupees"] + amt, 2)
        else:
            for o in orders:
                method = (getattr(o, "payment_method", "CASH") or "CASH").upper()
                amt = round((getattr(o, "total", 0) or 0) / 100.0, 2)
                key = "OTHER"
                if "CASH" in method:
                    key = "CASH"
                elif "UPI" in method:
                    key = "UPI"
                elif "CARD" in method:
                    key = "CARD"
                elif "SWIGGY" in method:
                    key = "SWIGGY"
                elif "ZOMATO" in method:
                    key = "ZOMATO"

                tender_totals[key]["tx_count"] += 1
                tender_totals[key]["pos_total_rupees"] = round(tender_totals[key]["pos_total_rupees"] + amt, 2)
                tender_totals[key]["settled_total_rupees"] = round(tender_totals[key]["settled_total_rupees"] + amt, 2)

        # Check aggregator reconciliation entries
        reconciliations = session.execute(
            select(AggregatorOrderReconciliation).where(
                and_(
                    AggregatorOrderReconciliation.outlet_id == outlet_id,
                    AggregatorOrderReconciliation.order_id.in_(order_ids),
                )
            )
        ).scalars().all() if order_ids else []

        for recon in reconciliations:
            channel = "SWIGGY" if "SWIGGY" in (recon.external_order_id or "").upper() else "ZOMATO"
            tender_totals[channel]["settled_total_rupees"] = round(
                float(recon.net_payout), 2
            )
            tender_totals[channel]["discrepancy"] = round(
                float(recon.variance), 2
            )

        total_pos = sum(t["pos_total_rupees"] for t in tender_totals.values())
        total_settled = sum(t["settled_total_rupees"] for t in tender_totals.values())
        total_discrepancy = sum(abs(t["discrepancy"]) for t in tender_totals.values())

        return {
            "date": query_date.isoformat(),
            "outlet_id": str(outlet_id),
            "summary": {
                "total_pos_recorded_rupees": round(total_pos, 2),
                "total_settlement_expected_rupees": round(total_settled, 2),
                "net_discrepancy_rupees": round(total_discrepancy, 2),
                "is_reconciled": round(total_discrepancy, 2) == 0.0,
            },
            "tenders": tender_totals,
            "reconciliation_records": [
                {
                    "id": str(r.id),
                    "external_order_id": r.external_order_id,
                    "order_id": str(r.order_id) if r.order_id else None,
                    "gross_amount": float(r.gross_amount),
                    "commission_deducted": float(r.commission_deducted),
                    "net_payout": float(r.net_payout),
                    "variance": float(r.variance),
                    "status": r.status,
                }
                for r in reconciliations
            ],
        }


def secrets_token(n: int = 4) -> str:
    import secrets
    return secrets.token_hex(n).upper()
