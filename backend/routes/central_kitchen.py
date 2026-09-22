"""
Central Kitchen Facilities, Production Batches & Inter-Outlet Transfer API Routes.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from flask import Blueprint, jsonify, request
from sqlalchemy import select, and_
from db import get_db

from models import CentralKitchenFacility, CentralKitchenBatch, InterOutletTransfer
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from services.central_kitchen_service import CentralKitchenService
from services.inter_outlet_transfer_service import InterOutletTransferService

ck_bp = Blueprint("central_kitchen", __name__, url_prefix="/api/v1/central-kitchen")


@ck_bp.route("/facilities", methods=["POST"])
def register_facility():
    """Registers an outlet as a Central Kitchen facility."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    outlet_id = uuid.UUID(body.get("outlet_id", str(DEFAULT_OUTLET_ID)))
    name = body.get("facility_name", "Central Production Hub")
    capacity = Decimal(str(body.get("capacity_kg_per_day", "1000.00")))

    with get_db() as db:
        facility = CentralKitchenService.register_facility(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            facility_name=name,
            capacity_kg_per_day=capacity,
        )
        db.commit()
        return jsonify({"status": "registered", "facility": facility.to_dict()}), 201


@ck_bp.route("/batches", methods=["POST"])
def create_batch():
    """Records a new production batch (sub-recipe/gravy base/marinade)."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    outlet_id = uuid.UUID(body.get("outlet_id", str(DEFAULT_OUTLET_ID)))
    product_name = body.get("product_name", "Makhani Gravy Base")
    qty = Decimal(str(body.get("produced_quantity", "50.000")))
    unit = body.get("unit", "kg")
    unit_cost = Decimal(str(body.get("unit_cost", "120.00")))
    shelf_life_days = int(body.get("shelf_life_days", 3))

    with get_db() as db:
        batch = CentralKitchenService.create_batch(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            product_name=product_name,
            produced_quantity=qty,
            unit=unit,
            unit_cost=unit_cost,
            shelf_life_days=shelf_life_days,
        )
        db.commit()
        return jsonify({"status": "created", "batch": batch.to_dict()}), 201


@ck_bp.route("/batches", methods=["GET"])
def list_batches():
    """Lists active non-expired production batches for an outlet."""
    ctx = get_current_context()
    outlet_id_str = request.args.get("outlet_id")
    outlet_id = uuid.UUID(outlet_id_str) if outlet_id_str else ((ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID)

    with get_db() as db:
        batches = CentralKitchenService.get_active_batches(session=db, outlet_id=outlet_id)
        return jsonify({"batches": [b.to_dict() for b in batches]}), 200


@ck_bp.route("/transfers", methods=["POST"])
def create_transfer_request():
    """Creates a stock transfer indent between outlets."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    source_id = uuid.UUID(body["source_outlet_id"])
    dest_id = uuid.UUID(body["destination_outlet_id"])
    items = body.get("items", [])
    normalized_items = []
    for item in items:
        mat_id = item.get("raw_material_id") or item.get("material_id")
        qty = item.get("requested_qty") if item.get("requested_qty") is not None else item.get("quantity", 1)
        normalized_items.append({
            "raw_material_id": mat_id,
            "requested_qty": qty,
            "unit": item.get("unit", "kg"),
            "unit_cost": item.get("unit_cost", "0.00"),
        })
    notes = body.get("notes", "")

    with get_db() as db:
        transfer = InterOutletTransferService.create_transfer_request(
            session=db,
            tenant_id=tenant_id,
            source_outlet_id=source_id,
            destination_outlet_id=dest_id,
            items_data=normalized_items,
            notes=notes,
        )
        db.commit()
        return jsonify({"status": "requested", "transfer": transfer.to_dict()}), 201


@ck_bp.route("/transfers/<transfer_id>/approve", methods=["POST"])
def approve_transfer(transfer_id):
    """Approves an inter-outlet transfer request."""
    t_id = uuid.UUID(transfer_id)
    with get_db() as db:
        transfer = InterOutletTransferService.approve_transfer(session=db, transfer_id=t_id)
        db.commit()
        return jsonify({"status": "approved", "transfer": transfer.to_dict()}), 200


@ck_bp.route("/transfers/<transfer_id>/dispatch", methods=["POST"])
def dispatch_transfer(transfer_id):
    """Dispatches transfer items, deducting physical stock batches from source outlet."""
    t_id = uuid.UUID(transfer_id)
    body = request.get_json(force=True) or {}
    dispatched_items = body.get("items", [])

    with get_db() as db:
        transfer = InterOutletTransferService.dispatch_transfer(
            session=db,
            transfer_id=t_id,
            dispatched_items=dispatched_items,
        )
        db.commit()
        return jsonify({"status": "dispatched", "transfer": transfer.to_dict()}), 200


@ck_bp.route("/transfers/<transfer_id>/receive", methods=["POST"])
def receive_transfer(transfer_id):
    """Receives transfer items at destination outlet, recording transit discrepancy & inducing stock."""
    t_id = uuid.UUID(transfer_id)
    body = request.get_json(force=True) or {}
    received_items = body.get("items", [])

    with get_db() as db:
        transfer = InterOutletTransferService.receive_transfer(
            session=db,
            transfer_id=t_id,
            received_items=received_items,
        )
        db.commit()
        return jsonify({"status": "received", "transfer": transfer.to_dict()}), 200


@ck_bp.route("/facilities", methods=["GET"])
def list_facilities():
    """Lists Central Kitchen facilities for the tenant."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID

    with get_db() as db:
        facilities = db.execute(
            select(CentralKitchenFacility).where(CentralKitchenFacility.tenant_id == tenant_id)
        ).scalars().all()
        return jsonify({"facilities": [f.to_dict() for f in facilities]}), 200


@ck_bp.route("/transfers", methods=["GET"])
def list_transfers():
    """Lists inter-outlet transfers with optional status and outlet filters."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID

    status = request.args.get("status")
    source_outlet_id = request.args.get("source_outlet_id")
    destination_outlet_id = request.args.get("destination_outlet_id")

    with get_db() as db:
        query = select(InterOutletTransfer).where(InterOutletTransfer.tenant_id == tenant_id)

        if status:
            query = query.where(InterOutletTransfer.status == status.lower())
        if source_outlet_id:
            try:
                query = query.where(InterOutletTransfer.source_outlet_id == uuid.UUID(source_outlet_id))
            except ValueError:
                pass
        if destination_outlet_id:
            try:
                query = query.where(InterOutletTransfer.destination_outlet_id == uuid.UUID(destination_outlet_id))
            except ValueError:
                pass

        transfers = db.execute(
            query.order_by(InterOutletTransfer.requested_at.desc())
        ).scalars().all()

        return jsonify({"transfers": [t.to_dict() for t in transfers]}), 200
