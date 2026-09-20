from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from sqlalchemy import select, desc, func

from db import get_db
from models import PrintJob, PrinterStationMapping, Order
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from services.offline_sync_service import OfflineSyncService

logger = logging.getLogger(__name__)

offline_sync_bp = Blueprint("offline_sync", __name__, url_prefix="/api/pos/sync")


def _get_tenant_and_outlet() -> tuple[uuid.UUID, uuid.UUID]:
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    header_outlet = request.headers.get("X-Outlet-Id")
    if header_outlet:
        try:
            outlet_id = uuid.UUID(str(header_outlet))
        except Exception:
            pass

    header_tenant = request.headers.get("X-Tenant-Id")
    if header_tenant:
        try:
            tenant_id = uuid.UUID(str(header_tenant))
        except Exception:
            pass

    return tenant_id, outlet_id


@offline_sync_bp.route("/batch", methods=["POST"])
def sync_orders_batch():
    """Batch synchronizes orders captured on offline POS terminals.

    Guarantees:
    - Idempotency deduplication (replayed orders returned without financial duplication)
    - Table conflict detection and safe resolution
    - Persistent thermal print jobs queued
    """
    body = request.get_json(silent=True) or {}
    orders_batch = body.get("orders") or []
    device_id = body.get("device_id")

    if not isinstance(orders_batch, list) or not orders_batch:
        return jsonify({
            "success": False,
            "message": "orders list is required in request payload",
        }), 400

    tenant_id, outlet_id = _get_tenant_and_outlet()

    with get_db() as db:
        res = OfflineSyncService.sync_batch(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            orders_batch=orders_batch,
            device_id=device_id,
        )
        db.commit()
        return jsonify(res), 200


@offline_sync_bp.route("/print-jobs", methods=["GET"])
def get_print_jobs():
    """Fetches queued or recent hardware print jobs for the outlet."""
    tenant_id, outlet_id = _get_tenant_and_outlet()
    status_filter = request.args.get("status", "queued")
    limit = min(int(request.args.get("limit", 50)), 100)

    with get_db() as db:
        q = select(PrintJob).filter(PrintJob.outlet_id == outlet_id)
        if status_filter != "all":
            q = q.filter(PrintJob.status == status_filter)
        q = q.order_by(desc(PrintJob.created_at)).limit(limit)

        jobs = db.execute(q).scalars().all()
        return jsonify({
            "success": True,
            "print_jobs": [j.to_dict() for j in jobs],
            "count": len(jobs),
        }), 200


@offline_sync_bp.route("/print-jobs", methods=["POST"])
def enqueue_print_job():
    """Enqueues a manual print job (reprint or test print)."""
    body = request.get_json(silent=True) or {}
    payload_text = body.get("payload_text")
    job_type = body.get("job_type", "receipt")
    printer_id_raw = body.get("printer_id")
    order_id_raw = body.get("order_id")

    if not payload_text:
        return jsonify({"success": False, "message": "payload_text is required"}), 400

    tenant_id, outlet_id = _get_tenant_and_outlet()

    printer_id = None
    if printer_id_raw:
        try:
            printer_id = uuid.UUID(str(printer_id_raw))
        except Exception:
            pass

    order_id = None
    if order_id_raw:
        try:
            order_id = uuid.UUID(str(order_id_raw))
        except Exception:
            pass

    with get_db() as db:
        job = PrintJob(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            printer_id=printer_id,
            order_id=order_id,
            job_type=job_type,
            status="queued",
            payload_text=payload_text,
            idempotency_key=str(body.get("idempotency_key") or uuid.uuid4()),
        )
        db.add(job)
        db.commit()
        return jsonify({
            "success": True,
            "message": "Print job enqueued successfully",
            "print_job": job.to_dict(),
        }), 201


@offline_sync_bp.route("/print-jobs/<job_id>/status", methods=["POST"])
def update_print_job_status(job_id: str):
    """Updates hardware print job execution status from local printer spooler."""
    body = request.get_json(silent=True) or {}
    new_status = str(body.get("status") or "").lower()
    error_message = body.get("error_message")

    if new_status not in ("queued", "printing", "completed", "failed"):
        return jsonify({"success": False, "message": "Invalid status"}), 400

    try:
        j_uuid = uuid.UUID(job_id)
    except Exception:
        return jsonify({"success": False, "message": "Invalid job_id"}), 400

    with get_db() as db:
        job = db.execute(select(PrintJob).filter_by(id=j_uuid)).scalars().first()
        if not job:
            return jsonify({"success": False, "message": "Print job not found"}), 404

        job.status = new_status
        job.attempts += 1
        if error_message:
            job.error_message = str(error_message)
        job.updated_at = datetime.now(timezone.utc)
        db.add(job)
        db.commit()

        return jsonify({
            "success": True,
            "print_job": job.to_dict(),
        }), 200


@offline_sync_bp.route("/health", methods=["GET"])
def sync_health():
    """Terminal synchronization readiness probe and queue metrics."""
    tenant_id, outlet_id = _get_tenant_and_outlet()

    with get_db() as db:
        pending_jobs_count = db.execute(
            select(func.count(PrintJob.id)).filter(
                PrintJob.outlet_id == outlet_id,
                PrintJob.status == "queued",
            )
        ).scalar() or 0

        active_printers_count = db.execute(
            select(func.count(PrinterStationMapping.id)).filter(
                PrinterStationMapping.outlet_id == outlet_id,
                PrinterStationMapping.is_active == True,
            )
        ).scalar() or 0

        return jsonify({
            "success": True,
            "ready": True,
            "outlet_id": str(outlet_id),
            "tenant_id": str(tenant_id),
            "pending_print_jobs": int(pending_jobs_count),
            "active_printers": int(active_printers_count),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }), 200
