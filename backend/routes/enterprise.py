"""
Enterprise Command Center, Group P&L, Franchise & Executive Briefing API Routes.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from flask import Blueprint, jsonify, request
from sqlalchemy import select, and_
from db import get_db

from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from models import (
    Tenant,
    Outlet,
    WhiteLabelConfig,
    FraudIncident,
    Device,
    ShiftHandover,
    InventoryItem,
    RawMaterial,
    FranchiseAgreement,
    FranchiseRoyaltyLedger,
)
from services.multi_outlet_command_service import MultiOutletCommandService
from services.enterprise_financial_service import EnterpriseFinancialService
from services.franchise_royalty_service import FranchiseRoyaltyService
from services.executive_briefing_engine import ExecutiveBriefingEngine
from services.branding_service import BrandingService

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


@enterprise_bp.route("/franchise/agreements", methods=["GET"])
def list_franchise_agreements():
    """Lists commercial franchise agreements for the enterprise/outlet."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = request.args.get("outlet_id")

    with get_db() as db:
        query = select(FranchiseAgreement).where(FranchiseAgreement.tenant_id == tenant_id)
        if outlet_id:
            try:
                query = query.where(FranchiseAgreement.outlet_id == uuid.UUID(outlet_id))
            except ValueError:
                pass
        agreements = db.execute(query.order_by(FranchiseAgreement.created_at.desc())).scalars().all()
        return jsonify({"agreements": [a.to_dict() for a in agreements]}), 200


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


@enterprise_bp.route("/franchise/royalty/ledgers", methods=["GET"])
def list_franchise_royalty_ledgers():
    """Lists franchise royalty billing ledgers."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = request.args.get("outlet_id")
    billing_period = request.args.get("billing_period")

    with get_db() as db:
        query = select(FranchiseRoyaltyLedger).where(FranchiseRoyaltyLedger.tenant_id == tenant_id)
        if outlet_id:
            try:
                query = query.where(FranchiseRoyaltyLedger.outlet_id == uuid.UUID(outlet_id))
            except ValueError:
                pass
        if billing_period:
            query = query.where(FranchiseRoyaltyLedger.billing_period == billing_period)
        ledgers = db.execute(query.order_by(FranchiseRoyaltyLedger.billing_period.desc(), FranchiseRoyaltyLedger.created_at.desc())).scalars().all()
        return jsonify({"ledgers": [l.to_dict() for l in ledgers]}), 200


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


@enterprise_bp.route("/alerts", methods=["GET"])
def get_operational_alerts():
    """Aggregates active high, medium, and low operational alerts."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    now = datetime.now(timezone.utc)
    offline_threshold = now - timedelta(minutes=15)

    alerts = []

    with get_db() as db:
        # 1. Unresolved Fraud Alerts (HIGH)
        fraud_incidents = db.execute(
            select(FraudIncident).where(
                and_(FraudIncident.outlet_id == outlet_id, FraudIncident.is_resolved == False)
            ).order_by(FraudIncident.created_at.desc())
        ).scalars().all()
        for f in fraud_incidents:
            alerts.append({
                "id": f"fraud-{f.id}",
                "type": "FRAUD_INCIDENT",
                "severity": "critical" if f.risk_score >= 80 else "high",
                "title": f"Suspicious Activity: {f.incident_type.replace('_', ' ').title()}",
                "description": f.details.get("reason", "Anomalous transaction flagged by Loss Prevention Engine."),
                "created_at": f.created_at.isoformat() if f.created_at else None,
                "entity_id": str(f.id),
            })

        # 2. Critical Low Stock (MEDIUM/HIGH)
        low_stock_items = db.execute(
            select(RawMaterial).where(
                and_(
                    RawMaterial.outlet_id == outlet_id,
                    RawMaterial.current_stock <= RawMaterial.reorder_level,
                    RawMaterial.active == True,
                )
            )
        ).scalars().all()
        for item in low_stock_items:
            stock_val = float(item.current_stock)
            reorder_val = float(item.reorder_level)
            alerts.append({
                "id": f"stock-{item.id}",
                "type": "LOW_STOCK",
                "severity": "high" if stock_val <= 0 else "medium",
                "title": f"Low Stock: {item.name}",
                "description": f"Current: {stock_val} {item.base_unit} (Reorder threshold: {reorder_val} {item.base_unit}).",
                "created_at": now.isoformat(),
                "entity_id": str(item.id),
            })

        # 3. Offline Terminals (MEDIUM)
        offline_devices = db.execute(
            select(Device).where(
                and_(
                    Device.outlet_id == outlet_id,
                    Device.status == "active",
                    Device.last_seen_at < offline_threshold,
                )
            )
        ).scalars().all()
        for dev in offline_devices:
            alerts.append({
                "id": f"device-{dev.id}",
                "type": "OFFLINE_DEVICE",
                "severity": "medium",
                "title": f"Terminal Inactive: {dev.name}",
                "description": f"No heartbeat received since {dev.last_seen_at.strftime('%H:%M:%S UTC') if dev.last_seen_at else 'pairing'}.",
                "created_at": dev.last_seen_at.isoformat() if dev.last_seen_at else now.isoformat(),
                "entity_id": str(dev.id),
            })

        # 4. Pending Shift Handovers (LOW)
        pending_handovers = db.execute(
            select(ShiftHandover).where(
                and_(ShiftHandover.outlet_id == outlet_id, ShiftHandover.status == "pending")
            )
        ).scalars().all()
        for h in pending_handovers:
            alerts.append({
                "id": f"handover-{h.id}",
                "type": "SHIFT_HANDOVER_PENDING",
                "severity": "low",
                "title": f"Unverified Handover: {h.outgoing_staff_name} -> {h.incoming_staff_name}",
                "description": f"Shift handover requires manager verification and cash sign-off.",
                "created_at": h.created_at.isoformat() if h.created_at else None,
                "entity_id": str(h.id),
            })

        return jsonify({
            "alerts": alerts,
            "count": len(alerts),
            "summary": {
                "critical": sum(1 for a in alerts if a["severity"] == "critical"),
                "high": sum(1 for a in alerts if a["severity"] == "high"),
                "medium": sum(1 for a in alerts if a["severity"] == "medium"),
                "low": sum(1 for a in alerts if a["severity"] == "low"),
            },
        }), 200


@enterprise_bp.route("/organization", methods=["GET"])
def get_organization_settings():
    """Retrieves organizational hierarchy, outlet metadata, and branding assets."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        tenant = db.execute(select(Tenant).where(Tenant.id == tenant_id)).scalars().first()
        outlet = db.execute(select(Outlet).where(Outlet.id == outlet_id)).scalars().first()
        config = BrandingService.get_or_create_config(session=db, tenant_id=tenant_id)

        return jsonify({
            "tenant": tenant.to_dict() if tenant else None,
            "outlet": outlet.to_dict() if outlet else None,
            "branding": config.to_dict() if hasattr(config, "to_dict") else {
                "id": str(config.id),
                "tenant_id": str(config.tenant_id),
                "app_title": config.app_title,
                "primary_color": config.primary_color,
                "secondary_color": config.secondary_color,
                "receipt_header": config.receipt_header,
                "receipt_footer": config.receipt_footer,
            },
        }), 200


@enterprise_bp.route("/organization", methods=["PUT"])
def update_organization_settings():
    """Updates outlet operational details and white-label branding assets."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    with get_db() as db:
        outlet = db.execute(select(Outlet).where(Outlet.id == outlet_id)).scalars().first()
        if outlet:
            if "name" in body: outlet.name = str(body["name"]).strip()
            if "address" in body: outlet.address = str(body["address"]).strip()
            if "gstin" in body: outlet.gstin = str(body["gstin"]).strip()
            if "fssai_lic" in body: outlet.fssai_lic = str(body["fssai_lic"]).strip()
            if "phone" in body: outlet.phone = str(body["phone"]).strip()

        branding_updates = {}
        for k in ["app_title", "primary_color", "secondary_color", "receipt_header", "receipt_footer"]:
            if k in body:
                branding_updates[k] = body[k]

        if branding_updates:
            BrandingService.update_config(session=db, tenant_id=tenant_id, updates=branding_updates)

        db.commit()
        return jsonify({"status": "updated", "message": "Organization settings saved successfully."}), 200
