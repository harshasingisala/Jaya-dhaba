"""
Enterprise Command Center, Group P&L, Franchise & Executive Briefing API Routes.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from db import get_db

from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from services.multi_outlet_command_service import MultiOutletCommandService
from services.enterprise_financial_service import EnterpriseFinancialService
from services.franchise_royalty_service import FranchiseRoyaltyService
from services.executive_briefing_engine import ExecutiveBriefingEngine

enterprise_bp = Blueprint("enterprise", __name__, url_prefix="/api/v1/enterprise")


@enterprise_bp.route("/command-center", methods=["GET"])
def get_command_center():
    """Consolidated Multi-Outlet Executive Dashboard."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    group_id = request.args.get("group_id")
    brand_id = request.args.get("brand_id")
    outlet_id = request.args.get("outlet_id")
    
    with get_db() as db:
        data = MultiOutletCommandService.get_consolidated_dashboard(
            session=db, 
            tenant_id=tenant_id,
            group_id=group_id,
            brand_id=brand_id,
            outlet_id=outlet_id
        )
        return jsonify(data), 200


@enterprise_bp.route("/group-pnl", methods=["GET"])
def get_group_pnl():
    """Consolidated Group-Level P&L statement for a specified month (YYYY-MM)."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    month_period = request.args.get("month", datetime.now(timezone.utc).strftime("%Y-%m"))
    group_id = request.args.get("group_id")
    brand_id = request.args.get("brand_id")
    outlet_id = request.args.get("outlet_id")

    with get_db() as db:
        data = EnterpriseFinancialService.generate_group_pnl(
            session=db,
            tenant_id=tenant_id,
            month_period=month_period,
            group_id=group_id,
            brand_id=brand_id,
            outlet_id=outlet_id
        )
        return jsonify(data), 200


@enterprise_bp.route("/franchise/agreements", methods=["POST"])
def create_franchise_agreement():
    """Creates a commercial franchise agreement for an outlet."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    outlet_id = uuid.UUID(body.get("outlet_id", str(DEFAULT_OUTLET_ID)))
    franchisee_name = body.get("franchisee_name", "Franchise Partner")
    franchisee_contact = body.get("franchisee_contact", "")
    royalty_pct = Decimal(str(body.get("royalty_percentage", "5.00")))
    flat_fee = Decimal(str(body.get("flat_monthly_fee", "0.00")))

    with get_db() as db:
        agreement = FranchiseRoyaltyService.create_agreement(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            franchisee_name=franchisee_name,
            franchisee_contact=franchisee_contact,
            royalty_percentage=royalty_pct,
            flat_monthly_fee=flat_fee,
        )
        db.commit()
        return jsonify({"status": "created", "agreement": agreement.to_dict()}), 201


@enterprise_bp.route("/franchise/royalty/calculate", methods=["POST"])
def calculate_franchise_royalty():
    """Calculates monthly royalty due for an outlet."""
    body = request.get_json(force=True) or {}
    outlet_id = uuid.UUID(body.get("outlet_id", str(DEFAULT_OUTLET_ID)))
    billing_period = body.get("billing_period", datetime.now(timezone.utc).strftime("%Y-%m"))

    with get_db() as db:
        ledger = FranchiseRoyaltyService.calculate_monthly_royalty(
            session=db,
            outlet_id=outlet_id,
            billing_period=billing_period,
        )
        db.commit()
        return jsonify({"status": "calculated", "ledger": ledger.to_dict()}), 200


@enterprise_bp.route("/franchise/royalty/pay", methods=["POST"])
def record_royalty_payment():
    """Records a payment against a franchise royalty invoice."""
    body = request.get_json(force=True) or {}
    ledger_id = uuid.UUID(body["ledger_id"])
    amount = Decimal(str(body.get("amount", "0.00")))

    with get_db() as db:
        ledger = FranchiseRoyaltyService.record_royalty_payment(
            session=db,
            ledger_id=ledger_id,
            paid_amount=amount,
        )
        db.commit()
        return jsonify({"status": "updated", "ledger": ledger.to_dict()}), 200


@enterprise_bp.route("/briefing", methods=["GET"])
def get_daily_briefing():
    """Generates the autonomous morning executive briefing for owners."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        briefing = ExecutiveBriefingEngine.generate_daily_briefing(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify(briefing), 200
