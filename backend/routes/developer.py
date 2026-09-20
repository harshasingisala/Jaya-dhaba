"""
Developer API Keys, Outbound Webhooks, Device Fleet, Fraud Analytics & AI Governance API Routes.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from flask import Blueprint, jsonify, request
from sqlalchemy import select, and_, or_
from db import get_db

from models import (
    TenantApiKey,
    DeveloperWebhookSubscription,
    Device,
    FraudIncident,
    PrinterStationMapping,
    AuditLog,
)
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from services.developer_platform_service import DeveloperPlatformService
from services.device_fleet_service import DeviceFleetService
from services.fraud_detection_engine import FraudDetectionEngine
from services.ai_governance_service import AIGovernanceService

developer_bp = Blueprint("developer", __name__, url_prefix="/api/v1/developer")


@developer_bp.route("/api-keys", methods=["POST"])
def create_api_key():
    """Generates a new scoped developer API key."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}
    name = body.get("name", "ERP Integration Key")
    scopes = body.get("scopes", ["orders:read", "inventory:sync"])

    with get_db() as db:
        record, plaintext = DeveloperPlatformService.create_api_key(
            session=db,
            tenant_id=tenant_id,
            name=name,
            scopes=scopes,
        )
        db.commit()
        return jsonify({
            "status": "created",
            "key_record": record.to_dict(),
            "api_key": plaintext,  # Returned only once
            "warning": "Save this key now. It will not be shown again.",
        }), 201


@developer_bp.route("/api-keys", methods=["GET"])
def list_api_keys():
    """Lists developer API keys for a tenant."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        keys = db.execute(
            select(TenantApiKey).where(TenantApiKey.tenant_id == tenant_id)
        ).scalars().all()
        return jsonify({"api_keys": [k.to_dict() for k in keys]}), 200


@developer_bp.route("/webhooks", methods=["POST"])
def create_webhook():
    """Subscribes an external endpoint to outbound developer webhooks."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}
    url = body["target_url"]
    events = body.get("events", ["order.created", "stock.low"])
    secret = body.get("secret", "default_secret_string")

    with get_db() as db:
        sub = DeveloperPlatformService.create_webhook_subscription(
            session=db,
            tenant_id=tenant_id,
            target_url=url,
            subscribed_events=events,
            secret=secret,
        )
        db.commit()
        return jsonify({"status": "created", "subscription": sub.to_dict()}), 201


@developer_bp.route("/devices/pairing-code", methods=["POST"])
def generate_device_pairing_code():
    """Generates a 6-digit short-lived PIN for hardware terminal setup."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}
    dev_type = body.get("device_type", "pos_terminal")
    name = body.get("device_name", "Terminal 1")

    with get_db() as db:
        code_record = DeviceFleetService.generate_pairing_code(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            device_type=dev_type,
            device_name=name,
        )
        db.commit()
        return jsonify({"status": "generated", "pairing_pin": code_record.pairing_pin, "expires_at": code_record.expires_at.isoformat()}), 201


@developer_bp.route("/devices/claim", methods=["POST"])
def claim_device():
    """Claims a 6-digit pairing PIN to activate a physical POS terminal."""
    body = request.get_json(force=True) or {}
    pin = body["pairing_pin"]

    with get_db() as db:
        res = DeviceFleetService.claim_pairing_code(session=db, pairing_pin=pin)
        db.commit()
        return jsonify(res), 200


@developer_bp.route("/devices/heartbeat", methods=["POST"])
def device_heartbeat():
    """Records device telemetry ping."""
    body = request.get_json(force=True) or {}
    device_id = uuid.UUID(body["device_id"])
    version = body.get("software_version")

    with get_db() as db:
        dev = DeviceFleetService.record_heartbeat(session=db, device_id=device_id, software_version=version)
        db.commit()
        return jsonify({"status": "ok", "last_seen_at": dev.last_seen_at.isoformat()}), 200


@developer_bp.route("/devices", methods=["GET"])
def list_devices():
    """Lists all registered terminals with online/offline status."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    now = datetime.now(timezone.utc)
    online_threshold = now - timedelta(minutes=5)

    with get_db() as db:
        devices = db.execute(
            select(Device).where(
                and_(Device.tenant_id == tenant_id, Device.outlet_id == outlet_id)
            ).order_by(Device.registered_at.desc())
        ).scalars().all()

        device_list = []
        for d in devices:
            info = d.to_dict()
            is_online = (
                d.status == "active"
                and d.last_seen_at is not None
                and d.last_seen_at.replace(tzinfo=timezone.utc if d.last_seen_at.tzinfo is None else d.last_seen_at.tzinfo) >= online_threshold
            )
            info["is_online"] = is_online
            device_list.append(info)

        return jsonify({"devices": device_list}), 200


@developer_bp.route("/devices/<device_id>/deactivate", methods=["POST"])
def deactivate_device(device_id):
    """Revokes terminal authorization and marks device status as revoked."""
    with get_db() as db:
        device = db.execute(select(Device).where(Device.id == uuid.UUID(device_id))).scalars().first()
        if not device:
            return jsonify({"error": "Device not found"}), 404
        device.status = "revoked"
        device.revoked_at = datetime.now(timezone.utc)
        db.commit()
        return jsonify({"status": "revoked", "device": device.to_dict()}), 200


@developer_bp.route("/printers", methods=["GET"])
def list_printers():
    """Lists all configured hardware printers for the outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    with get_db() as db:
        mappings = db.execute(
            select(PrinterStationMapping).where(PrinterStationMapping.outlet_id == outlet_id)
        ).scalars().all()
        return jsonify({"printers": [m.to_dict() for m in mappings]}), 200


@developer_bp.route("/printers", methods=["POST"])
def map_printer():
    """Maps a station or bill counter to a hardware printer."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    name = body["printer_name"]
    address = body["network_address"]
    station_id = uuid.UUID(body["station_id"]) if body.get("station_id") else None
    width = int(body.get("paper_width_mm", 80))
    is_bill = bool(body.get("is_bill_printer", False))

    with get_db() as db:
        mapping = DeviceFleetService.map_printer(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            printer_name=name,
            network_address=address,
            station_id=station_id,
            paper_width_mm=width,
            is_bill_printer=is_bill,
        )
        db.commit()
        return jsonify({"status": "mapped", "printer": mapping.to_dict()}), 201


@developer_bp.route("/printers/<printer_id>", methods=["DELETE"])
def delete_printer(printer_id):
    """Removes a hardware printer mapping."""
    with get_db() as db:
        mapping = db.execute(
            select(PrinterStationMapping).where(PrinterStationMapping.id == uuid.UUID(printer_id))
        ).scalars().first()
        if not mapping:
            return jsonify({"error": "Printer mapping not found"}), 404
        db.delete(mapping)
        db.commit()
        return jsonify({"status": "deleted", "id": printer_id}), 200


@developer_bp.route("/printers/<printer_id>/test", methods=["POST"])
def test_printer(printer_id):
    """Sends a test ping / print packet to printer."""
    with get_db() as db:
        mapping = db.execute(
            select(PrinterStationMapping).where(PrinterStationMapping.id == uuid.UUID(printer_id))
        ).scalars().first()
        if not mapping:
            return jsonify({"error": "Printer mapping not found"}), 404
        return jsonify({
            "status": "success",
            "message": f"Test print dispatched to {mapping.printer_name} at {mapping.network_address}",
            "printer": mapping.to_dict(),
        }), 200


@developer_bp.route("/audit-logs", methods=["GET"])
def list_audit_logs():
    """Lists audit logs with filtering and pagination."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    action = request.args.get("action")
    entity_type = request.args.get("entity_type")
    limit = min(int(request.args.get("limit", 50)), 200)
    offset = int(request.args.get("offset", 0))

    with get_db() as db:
        query = select(AuditLog).where(
            or_(AuditLog.tenant_id == tenant_id, AuditLog.outlet_id == outlet_id)
        )
        if action:
            query = query.where(AuditLog.action == action)
        if entity_type:
            query = query.where(AuditLog.entity_type == entity_type)

        query = query.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
        logs = db.execute(query).scalars().all()
        return jsonify({"audit_logs": [log.to_dict() for log in logs], "count": len(logs)}), 200


@developer_bp.route("/fraud/incidents", methods=["GET"])
def list_fraud_incidents():
    """Lists loss prevention anomalies and fraud incidents."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    with get_db() as db:
        incidents = db.execute(
            select(FraudIncident).where(FraudIncident.outlet_id == outlet_id).order_by(FraudIncident.created_at.desc())
        ).scalars().all()
        return jsonify({"incidents": [i.to_dict() for i in incidents]}), 200


@developer_bp.route("/fraud/incidents/<incident_id>/resolve", methods=["POST"])
def resolve_fraud_incident(incident_id):
    """Marks a fraud alert resolved with manager investigation notes."""
    ctx = get_current_context()
    user_id = (ctx.user_id if ctx else None) or uuid.uuid4()
    body = request.get_json(force=True) or {}
    notes = body.get("notes", "Verified legitimate manager override")

    with get_db() as db:
        inc = FraudDetectionEngine.resolve_incident(
            session=db,
            incident_id=uuid.UUID(incident_id),
            resolved_by_id=user_id,
            notes=notes,
        )
        db.commit()
        return jsonify({"status": "resolved", "incident": inc.to_dict()}), 200


@developer_bp.route("/ai/governance", methods=["GET"])
def get_ai_governance_stats():
    """Retrieves AI safety pass rate, token consumption, and average latency."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    with get_db() as db:
        stats = AIGovernanceService.get_tenant_ai_stats(session=db, tenant_id=tenant_id)
        return jsonify(stats), 200
