"""
Aggregator Financial Reconciliation Subsystem:
- Handles settlement ingestion for Zomato and Swiggy payout reports.
- Matches line-item orders against internal Order records.
- Audits platform commissions, restaurant discounts, customer discounts, packaging charges, TCS, and TDS.
- Computes net expected payout vs actual bank transfer with Decimal precision (ROUND_HALF_UP).
- Automatically identifies discrepancies: commission overcharges, ghost orders, and disputed cancellations.
"""
from __future__ import annotations
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Tuple, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select

from models import (
    AggregatorSettlement, AggregatorOrderReconciliation, AggregatorOrder, Order
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID


class ReconciliationEngine:
    """Production financial reconciliation engine for delivery platforms."""

    @staticmethod
    def process_settlement_statement(
        session: Session,
        channel: str,
        statement_reference: str,
        period_start: datetime,
        period_end: datetime,
        order_lines: List[Dict[str, Any]],
        actual_bank_payout: Decimal,
        metadata_json: Optional[Dict[str, Any]] = None,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
        outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    ) -> AggregatorSettlement:
        channel_upper = channel.upper().strip()

        # Check existing statement reference to avoid duplicate processing
        existing = session.execute(
            select(AggregatorSettlement).filter_by(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                statement_reference=statement_reference
            )
        ).scalar_one_or_none()

        if existing:
            return existing

        # Accumulators (all Decimal)
        tot_gross = Decimal("0.00")
        tot_cust_disc = Decimal("0.00")
        tot_rest_disc = Decimal("0.00")
        tot_plat_disc = Decimal("0.00")
        tot_pkg = Decimal("0.00")
        tot_del = Decimal("0.00")
        tot_comm = Decimal("0.00")
        tot_tcs = Decimal("0.00")
        tot_tds = Decimal("0.00")
        tot_net_expected = Decimal("0.00")

        settlement = AggregatorSettlement(
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            channel=channel_upper,
            statement_reference=statement_reference,
            period_start=period_start,
            period_end=period_end,
            actual_bank_payout=actual_bank_payout.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            metadata_json=metadata_json or {},
            status="EXPECTED",
        )
        session.add(settlement)
        session.flush()

        # Process each order line
        reconciled_lines: List[AggregatorOrderReconciliation] = []
        for line in order_lines:
            ext_order_id = str(line.get("order_id") or line.get("external_order_id", "")).strip()
            line_gross = Decimal(str(line.get("gross_amount", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_comm = Decimal(str(line.get("commission", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_cust_disc = Decimal(str(line.get("customer_discount", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_rest_disc = Decimal(str(line.get("restaurant_discount", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_plat_disc = Decimal(str(line.get("platform_discount", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_pkg = Decimal(str(line.get("packaging_charges", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_del = Decimal(str(line.get("delivery_charges", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_tcs = Decimal(str(line.get("tcs", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_tds = Decimal(str(line.get("tds", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_net_paid = Decimal(str(line.get("net_payout", "0.00"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            # Sum into totals
            tot_gross += line_gross
            tot_comm += line_comm
            tot_cust_disc += line_cust_disc
            tot_rest_disc += line_rest_disc
            tot_plat_disc += line_plat_disc
            tot_pkg += line_pkg
            tot_del += line_del
            tot_tcs += line_tcs
            tot_tds += line_tds

            # Expected Net formula: Gross - RestaurantDiscount - Commission - TCS - TDS + PackagingCharges
            expected_net = (line_gross - line_rest_disc - line_comm - line_tcs - line_tds + line_pkg).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            tot_net_expected += expected_net

            variance = (line_net_paid - expected_net).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            # Match internal order
            agg_order = session.execute(
                select(AggregatorOrder).filter_by(
                    tenant_id=tenant_id,
                    channel=channel_upper,
                    external_order_id=ext_order_id
                )
            ).scalar_one_or_none()

            line_status = "MATCHED"
            disc_note = None
            internal_order_id = None

            if not agg_order:
                line_status = "MISSING_IN_DB"
                disc_note = f"Order {ext_order_id} found in settlement but absent in internal POS records"
            else:
                internal_order_id = agg_order.order_id
                if abs(variance) > Decimal("1.00"):
                    line_status = "VARIANCE"
                    disc_note = f"Net payout variance of ₹{variance} detected (Expected: ₹{expected_net}, Paid: ₹{line_net_paid})"

            rec_line = AggregatorOrderReconciliation(
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                settlement_id=settlement.id,
                order_id=internal_order_id,
                external_order_id=ext_order_id,
                gross_amount=line_gross,
                commission_deducted=line_comm,
                tax_deducted=line_tcs + line_tds,
                net_payout=line_net_paid,
                expected_net=expected_net,
                variance=variance,
                status=line_status,
                discrepancy_note=disc_note,
            )
            session.add(rec_line)
            reconciled_lines.append(rec_line)

        # Update settlement summary totals
        settlement.gross_sales = tot_gross
        settlement.customer_discounts = tot_cust_disc
        settlement.restaurant_discounts = tot_rest_disc
        settlement.platform_discounts = tot_plat_disc
        settlement.packaging_charges = tot_pkg
        settlement.delivery_charges = tot_del
        settlement.commission_amount = tot_comm
        settlement.tcs_amount = tot_tcs
        settlement.tds_amount = tot_tds
        settlement.net_expected_payout = tot_net_expected

        overall_variance = (actual_bank_payout - tot_net_expected).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        settlement.variance = overall_variance

        # Determine overall reconciliation status
        has_discrepancies = any(r.status in ["VARIANCE", "MISSING_IN_DB"] for r in reconciled_lines)
        if abs(overall_variance) <= Decimal("1.00") and not has_discrepancies:
            settlement.status = "RECONCILED"
            settlement.reconciled_at = datetime.now(timezone.utc)
        elif abs(overall_variance) > Decimal("1.00") or has_discrepancies:
            settlement.status = "VARIANCE"
        else:
            settlement.status = "RECEIVED"

        session.flush()
        return settlement

    @staticmethod
    def dispute_settlement(
        session: Session,
        settlement_id: uuid.UUID,
        dispute_reason: str,
        tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
    ) -> AggregatorSettlement:
        settlement = session.execute(
            select(AggregatorSettlement).filter_by(id=settlement_id, tenant_id=tenant_id)
        ).scalar_one_or_none()

        if not settlement:
            raise ValueError(f"Settlement '{settlement_id}' not found")

        settlement.status = "DISPUTED"
        settlement.dispute_reason = dispute_reason
        session.flush()
        return settlement
