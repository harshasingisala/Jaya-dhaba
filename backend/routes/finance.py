"""
Financial Command Center API Routes.
Exposes End-of-Day (EOD) closures, Z-Reports, multi-tender payment reconciliation,
cash drawer balancing, and audited P&L statement generation.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, date, timezone
from flask import Blueprint, jsonify, request
from db import get_db

from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from services.financial_command_service import FinancialCommandService
from services.enterprise_financial_service import EnterpriseFinancialService

logger = logging.getLogger(__name__)

finance_bp = Blueprint("finance", __name__, url_prefix="/api/v1/finance")


def _parse_date(date_str: str | None) -> date | None:
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None


@finance_bp.route("/eod/summary", methods=["GET"])
def get_eod_summary():
    """
    Pre-close EOD audit.
    Inspects active open orders, cashier shifts, tender totals, and drawer cash.
    """
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    query_date = _parse_date(request.args.get("date"))

    with get_db() as db:
        data = FinancialCommandService.get_eod_summary(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            query_date=query_date,
        )
        return jsonify(data), 200


@finance_bp.route("/eod/close", methods=["POST"])
def execute_eod_close():
    """
    Executes guided End-of-Day close, balances drawer cash, and produces Z-Report.
    """
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    user_id = ctx.user_id if ctx else None

    body = request.get_json(force=True) or {}
    declared_cash = float(body.get("closing_cash_declared_rupees", 0.0))
    notes = str(body.get("notes", "")).strip()
    force = bool(body.get("force", False))

    with get_db() as db:
        try:
            result = FinancialCommandService.execute_eod_close(
                session=db,
                tenant_id=tenant_id,
                outlet_id=outlet_id,
                user_id=user_id,
                closing_cash_declared_rupees=declared_cash,
                notes=notes,
                force=force,
            )
            db.commit()
            return jsonify(result), 201
        except ValueError as err:
            db.rollback()
            return jsonify({"error": str(err)}), 400
        except Exception as exc:
            db.rollback()
            logger.exception("EOD closure failed")
            return jsonify({"error": f"Internal error executing EOD close: {str(exc)}"}), 500


@finance_bp.route("/reconciliation/cash", methods=["GET"])
def get_cash_reconciliation():
    """
    Returns drawer movement ledger, shifts, safe drops, payouts, and net variance.
    """
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    query_date = _parse_date(request.args.get("date"))

    with get_db() as db:
        data = FinancialCommandService.get_cash_reconciliation(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            query_date=query_date,
        )
        return jsonify(data), 200


@finance_bp.route("/reconciliation/payments", methods=["GET"])
def get_payment_reconciliation():
    """
    Multi-tender payment audit comparing POS recorded amounts with gateway settlements.
    """
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    query_date = _parse_date(request.args.get("date"))

    with get_db() as db:
        data = FinancialCommandService.get_payment_reconciliation(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            query_date=query_date,
        )
        return jsonify(data), 200


@finance_bp.route("/pnl", methods=["GET"])
def get_pnl():
    """
    Consolidated P&L statement with strict provenance annotation (never labels estimated data as exact).
    """
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    month_period = request.args.get("month", datetime.now(timezone.utc).strftime("%Y-%m"))

    with get_db() as db:
        data = EnterpriseFinancialService.generate_group_pnl(
            session=db,
            tenant_id=tenant_id,
            month_period=month_period,
            outlet_id=str(outlet_id),
        )
        return jsonify(data), 200
