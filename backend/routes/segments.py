from __future__ import annotations
from request_context import get_current_context
import uuid
from flask import Blueprint, g, jsonify, request
from sqlalchemy import select
from auth import require_role
import db
from models import CustomerSegment
from services.segment_engine import evaluate_segment, count_segment

bp = Blueprint("segments", __name__, url_prefix="/api/segments")


@bp.get("")
@require_role("manager")
def list_segments():
    with db.get_db() as session:
        segs = session.execute(
            select(CustomerSegment).where(CustomerSegment.tenant_id == get_current_context().tenant_id)
            .order_by(CustomerSegment.created_at.desc())
        ).scalars().all()
        return jsonify({"success": True, "segments": [
            {"id": str(s.id), "name": s.name, "description": s.description,
             "filter_rules": s.filter_rules,
             "created_at": s.created_at.isoformat() if s.created_at else None}
            for s in segs
        ]}), 200


@bp.post("")
@require_role("manager")
def create():
    data = request.get_json(force=True) or {}
    if not data.get("name"):
        return jsonify({"success": False, "message": "name required"}), 400
    with db.get_db() as session:
        seg = CustomerSegment(
            tenant_id=get_current_context().tenant_id,
            name=data["name"],
            description=data.get("description"),
            filter_rules=data.get("filter_rules") or {},
            created_by=uuid.UUID(g.current_user["id"]) if (hasattr(g, "current_user") and g.current_user and g.current_user.get("id")) else None,
        )
        session.add(seg)
        session.commit()
        session.refresh(seg)
        return jsonify({"success": True, "segment": {
            "id": str(seg.id), "name": seg.name, "filter_rules": seg.filter_rules,
        }}), 201


@bp.post("/preview")
@bp.post("/evaluate")
@require_role("manager")
def preview():
    data = request.get_json(force=True) or {}
    filter_rules = data.get("filter_rules") or data.get("rules") or {}
    with db.get_db() as session:
        count = count_segment(session, tenant_id=get_current_context().tenant_id, filter_rules=filter_rules)
        return jsonify({"success": True, "count": count}), 200


@bp.get("/<segment_id>/customers")
@require_role("manager")
def segment_customers(segment_id):
    page = max(1, int(request.args.get("page", 1)))
    with db.get_db() as session:
        seg = session.execute(
            select(CustomerSegment).where(
                CustomerSegment.id == uuid.UUID(segment_id),
                CustomerSegment.tenant_id == get_current_context().tenant_id,
            )
        ).scalar_one_or_none()
        if not seg:
            return jsonify({"success": False, "message": "Segment not found"}), 404
        customers = evaluate_segment(
            session, tenant_id=get_current_context().tenant_id,
            filter_rules=seg.filter_rules, page=page,
        )
        return jsonify({
            "success": True,
            "customers": [c.to_dict() for c in customers],
            "segment_name": seg.name,
        }), 200
