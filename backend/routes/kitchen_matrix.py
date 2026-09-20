"""
Kitchen Matrix & Expediter API Routes:
Provides multi-station KDS queues, sub-ticket bumping, dynamic pacing indicators,
expediter consolidation views, and bag-tag thermal print endpoints.
"""
from __future__ import annotations
import uuid
from flask import Blueprint, request, jsonify
from sqlalchemy import select

import db
from models import KitchenStationTicket, KitchenStation
from services.kitchen_matrix_orchestrator import KitchenMatrixOrchestrator
from services.expediter_engine import ExpediterEngine
from auth import require_auth
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context

kitchen_matrix_bp = Blueprint("kitchen_matrix", __name__, url_prefix="/api/v1/kitchen-matrix")


@kitchen_matrix_bp.route("/queue", methods=["GET"])
@require_auth
def get_station_queue():
    station_code = request.args.get("station")
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        queue = KitchenMatrixOrchestrator.get_station_queue(
            session=session,
            station_code=station_code,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify({
            "station": station_code or "ALL",
            "active_tickets_count": len(queue),
            "tickets": queue,
        }), 200


@kitchen_matrix_bp.route("/bump/<ticket_id>", methods=["POST"])
@require_auth
def bump_ticket(ticket_id: str):
    data = request.get_json() or {}
    new_status = data.get("status", "READY")
    ctx = get_current_context()
    actor_id = getattr(ctx, "actor_id", None) if ctx else None

    with db.get_db() as session:
        try:
            t_id = uuid.UUID(ticket_id)
            ticket, all_ready = KitchenMatrixOrchestrator.bump_station_ticket(
                session=session,
                ticket_id=t_id,
                new_status=new_status,
                actor_id=actor_id,
            )
            session.commit()

            return jsonify({
                "message": f"Ticket {ticket.ticket_number} bumped to {ticket.status}",
                "ticket_id": str(ticket.id),
                "status": ticket.status,
                "all_stations_ready": all_ready,
            }), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@kitchen_matrix_bp.route("/expediter", methods=["GET"])
@require_auth
def get_expediter_view():
    ctx = get_current_context()
    tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
    outlet_id = ctx.outlet_id if ctx else DEFAULT_OUTLET_ID

    with db.get_db() as session:
        matrix = ExpediterEngine.get_expediter_matrix(
            session=session,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
        )
        return jsonify({
            "active_orders_count": len(matrix),
            "orders": matrix,
        }), 200


@kitchen_matrix_bp.route("/bag-tag/<order_id>", methods=["GET"])
@require_auth
def get_bag_tag(order_id: str):
    with db.get_db() as session:
        try:
            o_id = uuid.UUID(order_id)
            tag = ExpediterEngine.generate_bag_tag(session, o_id)
            raw_esc_pos = ExpediterEngine.generate_esc_pos_ticket(tag)
            return jsonify({
                "bag_tag": tag,
                "esc_pos_payload": raw_esc_pos,
            }), 200
        except Exception as ex:
            return jsonify({"error": str(ex)}), 400


@kitchen_matrix_bp.route("/bump-bar-config", methods=["GET"])
def get_bump_bar_config():
    keymap = ExpediterEngine.get_bump_bar_keymap()
    return jsonify({
        "keymap": keymap,
        "instructions": "Use Space to bump ticket, Enter to bump order, Ctrl+Z to recall.",
    }), 200
