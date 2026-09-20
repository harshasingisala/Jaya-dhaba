"""
Delivery Operations API Routes:
Provides endpoints for delivery quotes (distance, fees, ETA), rider assignments,
status updates, and delivery zone configuration.
"""
from __future__ import annotations
import uuid
from decimal import Decimal
from flask import Blueprint, request, jsonify
from sqlalchemy import select

import db
from models import DeliveryZone, RiderAssignment, Order
from services.delivery_engine import DeliveryEngine
from auth import require_auth
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context

delivery_bp = Blueprint("delivery", __name__, url_prefix="/api/v1/delivery")


@delivery_bp.route("/quote", methods=["POST"])
def get_delivery_quote():
    data = request.get_json() or {}
    lat = data.get("latitude")
    lng = data.get("longitude")
    subtotal_raw = data.get("subtotal", "0.00")

    if lat is None or lng is None:
        return jsonify({"error": "latitude and longitude are required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        quote = DeliveryEngine.calculate_delivery_quote(
            session=session,
            customer_lat=float(lat),
            customer_lng=float(lng),
            order_subtotal=Decimal(str(subtotal_raw)),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify(quote), 200


@delivery_bp.route("/riders/assign", methods=["POST"])
@require_auth
def assign_rider():
    data = request.get_json() or {}
    order_id_str = data.get("order_id")
    rider_name = data.get("rider_name")
    rider_phone = data.get("rider_phone")

    if not order_id_str or not rider_name or not rider_phone:
        return jsonify({"error": "order_id, rider_name, and rider_phone are required"}), 400

    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        try:
            o_id = uuid.UUID(order_id_str)
            assignment = DeliveryEngine.assign_rider(
                session=session,
                order_id=o_id,
                rider_name=rider_name,
                rider_phone=rider_phone,
                provider=data.get("provider", "IN_HOUSE"),
                external_rider_id=data.get("external_rider_id"),
                notes=data.get("notes"),
                tenant_id=tenant_id,
                outlet_id=outlet_id,
            )
            session.commit()
            return jsonify({
                "message": "Rider assigned successfully",
                "assignment_id": str(assignment.id),
                "order_id": str(assignment.order_id),
                "rider_name": assignment.rider_name,
                "status": assignment.status,
            }), 201
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@delivery_bp.route("/riders/<assignment_id>/status", methods=["PATCH"])
@require_auth
def update_rider_status(assignment_id: str):
    data = request.get_json() or {}
    new_status = data.get("status")
    if not new_status:
        return jsonify({"error": "status is required"}), 400

    with db.get_db() as session:
        try:
            a_id = uuid.UUID(assignment_id)
            assignment = DeliveryEngine.update_rider_status(session, a_id, new_status)
            session.commit()
            return jsonify({
                "message": f"Rider status updated to {assignment.status}",
                "assignment_id": str(assignment.id),
                "status": assignment.status,
            }), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@delivery_bp.route("/zones", methods=["GET"])
def list_zones():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        zones = session.execute(
            select(DeliveryZone).filter_by(tenant_id=tenant_id, outlet_id=outlet_id)
        ).scalars().all()

        return jsonify({
            "zones": [
                {
                    "id": str(z.id),
                    "name": z.name,
                    "max_radius_km": float(z.max_radius_km),
                    "min_order_amount": float(z.min_order_amount),
                    "base_delivery_fee": float(z.base_delivery_fee),
                    "per_km_fee": float(z.per_km_fee),
                    "free_delivery_threshold": float(z.free_delivery_threshold) if z.free_delivery_threshold else None,
                    "estimated_minutes": z.estimated_minutes,
                    "is_active": z.is_active,
                }
                for z in zones
            ]
        }), 200
