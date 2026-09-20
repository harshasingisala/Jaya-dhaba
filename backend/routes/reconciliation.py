"""
Aggregator Financial Reconciliation API Routes:
Provides endpoints for settlement ingestion, line-item audits, variance analysis, and dispute filing.
"""
from __future__ import annotations
import uuid
from decimal import Decimal
from datetime import datetime
from flask import Blueprint, request, jsonify
from sqlalchemy import select

import db
from models import AggregatorSettlement, AggregatorOrderReconciliation
from services.reconciliation_engine import ReconciliationEngine
from auth import require_auth
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context

reconciliation_bp = Blueprint("reconciliation", __name__, url_prefix="/api/v1/reconciliation")


@reconciliation_bp.route("/settlements", methods=["POST"])
@require_auth
def import_settlement():
    data = request.get_json() or {}
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    channel = data.get("channel")
    stmt_ref = data.get("statement_reference")
    p_start_raw = data.get("period_start")
    p_end_raw = data.get("period_end")
    bank_payout_raw = data.get("actual_bank_payout", "0.00")
    order_lines = data.get("order_lines", [])

    if not channel or not stmt_ref or not p_start_raw or not p_end_raw:
        return jsonify({"error": "channel, statement_reference, period_start, period_end are required"}), 400

    try:
        p_start = datetime.fromisoformat(p_start_raw.replace("Z", "+00:00"))
        p_end = datetime.fromisoformat(p_end_raw.replace("Z", "+00:00"))
        bank_payout = Decimal(str(bank_payout_raw))

        with db.get_db() as session:
            settlement = ReconciliationEngine.process_settlement_statement(
                session=session,
                channel=channel,
                statement_reference=stmt_ref,
                period_start=p_start,
                period_end=p_end,
                order_lines=order_lines,
                actual_bank_payout=bank_payout,
                metadata_json=data.get("metadata", {}),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            session.commit()

            return jsonify({
                "message": "Settlement processed successfully",
                "settlement_id": str(settlement.id),
                "statement_reference": settlement.statement_reference,
                "gross_sales": float(settlement.gross_sales),
                "commission_amount": float(settlement.commission_amount),
                "net_expected_payout": float(settlement.net_expected_payout),
                "actual_bank_payout": float(settlement.actual_bank_payout),
                "variance": float(settlement.variance),
                "status": settlement.status,
            }), 201

    except Exception as ex:
        return jsonify({"error": str(ex)}), 400


@reconciliation_bp.route("/settlements", methods=["GET"])
@require_auth
def list_settlements():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        settlements = session.execute(
            select(AggregatorSettlement).filter_by(tenant_id=tenant_id, outlet_id=outlet_id).order_by(AggregatorSettlement.created_at.desc())
        ).scalars().all()

        return jsonify({
            "settlements": [
                {
                    "id": str(s.id),
                    "channel": s.channel,
                    "statement_reference": s.statement_reference,
                    "period_start": s.period_start.isoformat(),
                    "period_end": s.period_end.isoformat(),
                    "gross_sales": float(s.gross_sales),
                    "commission_amount": float(s.commission_amount),
                    "net_expected_payout": float(s.net_expected_payout),
                    "actual_bank_payout": float(s.actual_bank_payout),
                    "variance": float(s.variance),
                    "status": s.status,
                    "reconciled_at": s.reconciled_at.isoformat() if s.reconciled_at else None,
                }
                for s in settlements
            ]
        }), 200


@reconciliation_bp.route("/settlements/<settlement_id>", methods=["GET"])
@require_auth
def get_settlement_detail(settlement_id: str):
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        try:
            s_id = uuid.UUID(settlement_id)
        except Exception:
            return jsonify({"error": "Invalid settlement ID"}), 400

        settlement = session.execute(
            select(AggregatorSettlement).filter_by(id=s_id, tenant_id=tenant_id)
        ).scalar_one_or_none()

        if not settlement:
            return jsonify({"error": "Settlement not found"}), 404

        lines = session.execute(
            select(AggregatorOrderReconciliation).filter_by(settlement_id=s_id)
        ).scalars().all()

        return jsonify({
            "settlement": {
                "id": str(settlement.id),
                "channel": settlement.channel,
                "statement_reference": settlement.statement_reference,
                "period_start": settlement.period_start.isoformat(),
                "period_end": settlement.period_end.isoformat(),
                "gross_sales": float(settlement.gross_sales),
                "commission_amount": float(settlement.commission_amount),
                "tcs_amount": float(settlement.tcs_amount),
                "tds_amount": float(settlement.tds_amount),
                "net_expected_payout": float(settlement.net_expected_payout),
                "actual_bank_payout": float(settlement.actual_bank_payout),
                "variance": float(settlement.variance),
                "status": settlement.status,
                "dispute_reason": settlement.dispute_reason,
            },
            "line_items": [
                {
                    "external_order_id": l.external_order_id,
                    "order_id": str(l.order_id) if l.order_id else None,
                    "gross_amount": float(l.gross_amount),
                    "commission_deducted": float(l.commission_deducted),
                    "tax_deducted": float(l.tax_deducted),
                    "net_payout": float(l.net_payout),
                    "expected_net": float(l.expected_net),
                    "variance": float(l.variance),
                    "status": l.status,
                    "discrepancy_note": l.discrepancy_note,
                }
                for l in lines
            ]
        }), 200


@reconciliation_bp.route("/settlements/<settlement_id>/dispute", methods=["POST"])
@require_auth
def dispute_settlement(settlement_id: str):
    data = request.get_json() or {}
    reason = data.get("dispute_reason")
    if not reason:
        return jsonify({"error": "dispute_reason is required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID

    with db.get_db() as session:
        try:
            s_id = uuid.UUID(settlement_id)
            settlement = ReconciliationEngine.dispute_settlement(session, s_id, reason, tenant_id)
            session.commit()
            return jsonify({
                "message": "Settlement marked as DISPUTED",
                "settlement_id": str(settlement.id),
                "status": settlement.status,
                "dispute_reason": settlement.dispute_reason,
            }), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400
