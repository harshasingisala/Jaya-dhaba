"""
Automated Fraud & Loss Prevention Analytics Engine.
Identifies, scores, and alerts on cashier theft, post-bill voids, excessive discounts, and cash discrepancies.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    FraudIncident,
    Order,
    Shift,
    User,
    Outlet,
)

logger = logging.getLogger(__name__)


class FraudDetectionEngine:
    """Production engine scoring cashier and operational anomalies for loss prevention."""

    @staticmethod
    def evaluate_post_bill_void(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        order_id: uuid.UUID,
        cashier_id: Optional[uuid.UUID],
        voided_amount: Decimal,
    ) -> Optional[FraudIncident]:
        """
        Flags when an order is voided or items deleted AFTER the final bill was printed.
        Risk score scaled by voided amount.
        """
        if voided_amount <= Decimal("0.00"):
            return None

        # Base risk calculation
        risk_score = min(100, int(50 + (float(voided_amount) / 20.0)))
        severity = "critical" if risk_score >= 80 else ("high" if risk_score >= 60 else "medium")

        incident = FraudIncident(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            incident_type="post_bill_void",
            severity=severity,
            risk_score=risk_score,
            details={
                "order_id": str(order_id),
                "voided_amount": float(voided_amount),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            cashier_user_id=cashier_id,
            is_resolved=False,
            notes=f"Order voided after print with value of INR {voided_amount:.2f}",
        )
        session.add(incident)
        session.flush()
        return incident

    @staticmethod
    def evaluate_excessive_discount(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        order_id: uuid.UUID,
        cashier_id: Optional[uuid.UUID],
        discount_amount: Decimal,
        subtotal: Decimal,
    ) -> Optional[FraudIncident]:
        """
        Flags when a discount exceeds 30% without proper authorization.
        """
        if subtotal <= Decimal("0.00") or discount_amount <= Decimal("0.00"):
            return None

        discount_pct = (discount_amount / subtotal) * Decimal("100.00")
        if discount_pct < Decimal("30.00"):
            return None  # Normal discount

        risk_score = min(100, int(discount_pct * Decimal("1.2")))
        severity = "high" if discount_pct >= Decimal("50.00") else "medium"

        incident = FraudIncident(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            incident_type="excessive_discount",
            severity=severity,
            risk_score=risk_score,
            details={
                "order_id": str(order_id),
                "discount_amount": float(discount_amount),
                "subtotal": float(subtotal),
                "discount_percentage": float(discount_pct),
            },
            cashier_user_id=cashier_id,
            is_resolved=False,
            notes=f"High discount of {discount_pct:.1f}% applied on order.",
        )
        session.add(incident)
        session.flush()
        return incident

    @staticmethod
    def evaluate_shift_cash_shortage(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        shift_id: uuid.UUID,
        cashier_id: Optional[uuid.UUID],
        expected_cash: Decimal,
        declared_cash: Decimal,
    ) -> Optional[FraudIncident]:
        """
        Flags substantial shortage between expected register cash and declared drawer count.
        """
        variance = declared_cash - expected_cash
        if variance >= Decimal("-100.00"):
            return None  # Minor or positive variance within acceptable tolerance

        shortage = abs(variance)
        risk_score = min(100, int(40 + (float(shortage) / 10.0)))
        severity = "critical" if shortage >= Decimal("1000.00") else "high"

        incident = FraudIncident(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            incident_type="cash_variance",
            severity=severity,
            risk_score=risk_score,
            details={
                "shift_id": str(shift_id),
                "expected_cash": float(expected_cash),
                "declared_cash": float(declared_cash),
                "shortage": float(shortage),
            },
            cashier_user_id=cashier_id,
            is_resolved=False,
            notes=f"Cash register closed with shortage of INR {shortage:.2f}",
        )
        session.add(incident)
        session.flush()
        return incident

    @staticmethod
    def resolve_incident(
        session: Session,
        incident_id: uuid.UUID,
        resolved_by_id: uuid.UUID,
        notes: str = "",
    ) -> FraudIncident:
        """Resolves an open fraud alert after manager investigation."""
        incident = session.execute(
            select(FraudIncident).where(FraudIncident.id == incident_id)
        ).scalars().first()
        if not incident:
            raise ValueError(f"Incident {incident_id} not found.")

        incident.is_resolved = True
        incident.resolved_at = datetime.now(timezone.utc)
        incident.resolved_by_id = resolved_by_id
        if notes:
            incident.notes = f"{incident.notes} | Resolution: {notes}"

        session.flush()
        return incident
