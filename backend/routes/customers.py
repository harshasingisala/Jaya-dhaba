from __future__ import annotations
from request_context import get_current_context
import uuid
from flask import Blueprint, g, jsonify, request
from sqlalchemy import select, func
from auth import require_role
import db
from models import Customer, LoyaltyLedger, ConsentLog, Feedback, CustomerSegment
from services import customer_engine, loyalty_engine, segment_engine
from services.tier_engine import maybe_upgrade_tier
from services.rfm_engine import compute_rfm

bp = Blueprint("customers", __name__, url_prefix="/api/customers")


def _should_mask_pii():
    """
    Customer PII masking happens server-side at API serialization level.
    Only manager+ can view unmasked customer phone, email, and DOB.
    """
    role = getattr(g, "current_user", {}).get("role") if hasattr(g, "current_user") and g.current_user else None
    return role not in ("manager", "admin", "owner", "superadmin", "platform_admin")


@bp.get("")
@require_role("staff")
def list_customers():
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(int(request.args.get("per_page", 50)), 200)
    q = request.args.get("q", "").strip()
    tier = request.args.get("tier")
    mask = _should_mask_pii()

    with db.get_db() as session:
        base = select(Customer).where(
            Customer.tenant_id == get_current_context().tenant_id,
            Customer.status == "active",
        )
        if q:
            base = base.where(
                Customer.name.ilike(f"%{q}%")
                | Customer.phone.ilike(f"%{q}%")
                | Customer.email.ilike(f"%{q}%")
            )
        if tier:
            base = base.where(Customer.loyalty_tier == tier)

        total = session.execute(
            select(func.count()).select_from(base.subquery())
        ).scalar() or 0

        customers = session.execute(
            base.order_by(Customer.last_visit_at.desc().nullslast())
            .limit(per_page).offset((page - 1) * per_page)
        ).scalars().all()

        return jsonify({
            "success": True,
            "customers": [c.to_dict(mask_pii=mask) for c in customers],
            "total": total,
            "page": page,
            "per_page": per_page,
        }), 200


@bp.post("")
@require_role("staff")
def create_customer():
    data = request.get_json(force=True) or {}
    phone = data.get("phone")
    email = data.get("email")
    name = data.get("name")
    if not phone and not email:
        return jsonify({"success": False, "message": "phone or email required"}), 400

    mask = _should_mask_pii()
    with db.get_db() as session:
        try:
            customer, created = customer_engine.get_or_create_customer(
                session, tenant_id=get_current_context().tenant_id,
                phone=phone, email=email, name=name,
            )
            session.commit()
            return jsonify({
                "success": True,
                "customer": customer.to_dict(mask_pii=mask),
                "created": created,
            }), 201 if created else 200
        except ValueError as e:
            return jsonify({"success": False, "message": str(e)}), 400


@bp.post("/lookup")
@require_role("staff")
def lookup_customer():
    data = request.get_json(force=True) or {}
    phone = data.get("phone")
    email = data.get("email")
    mask = _should_mask_pii()

    with db.get_db() as session:
        customer = customer_engine.lookup_customer(
            session, tenant_id=get_current_context().tenant_id, phone=phone, email=email
        )
        if not customer:
            return jsonify({"success": False, "message": "Customer not found"}), 404

        return jsonify({
            "success": True,
            "customer": customer.to_dict(mask_pii=mask),
        }), 200


@bp.get("/<customer_id>")
@require_role("staff")
def get_customer(customer_id):
    mask = _should_mask_pii()
    with db.get_db() as session:
        try:
            customer = customer_engine.get_customer_by_id(
                session, tenant_id=get_current_context().tenant_id, customer_id=uuid.UUID(customer_id)
            )
        except (ValueError, Exception):
            return jsonify({"success": False, "message": "Customer not found"}), 404

        rfm = compute_rfm(session, tenant_id=get_current_context().tenant_id, customer_id=customer.id)
        ledger = session.execute(
            select(LoyaltyLedger)
            .where(LoyaltyLedger.customer_id == customer.id)
            .order_by(LoyaltyLedger.created_at.desc()).limit(20)
        ).scalars().all()

        return jsonify({
            "success": True,
            "customer": customer.to_dict(mask_pii=mask),
            "rfm": rfm,
            "loyalty_ledger": [
                {
                    "id": e.id, "delta": e.delta, "balance_after": e.balance_after,
                    "event_type": e.event_type, "reason": e.reason,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in ledger
            ],
        }), 200


@bp.patch("/<customer_id>")
@require_role("staff")
def update_customer(customer_id):
    data = request.get_json(force=True) or {}
    mask = _should_mask_pii()
    with db.get_db() as session:
        try:
            customer = customer_engine.get_customer_by_id(
                session, tenant_id=get_current_context().tenant_id, customer_id=uuid.UUID(customer_id)
            )
        except Exception:
            return jsonify({"success": False, "message": "Customer not found"}), 404

        # Data minimization: gender explicitly excluded
        allowed = {"name", "email", "date_of_birth", "preferred_language"}
        for field in allowed:
            if field in data:
                setattr(customer, field, data[field])
        if "phone" in data:
            normed = customer_engine.normalize_phone(data["phone"])
            if normed:
                customer.phone = normed
        if "email" in data:
            normed = customer_engine.normalize_email(data["email"])
            if normed:
                customer.email = normed

        session.commit()
        session.refresh(customer)
        return jsonify({"success": True, "customer": customer.to_dict(mask_pii=mask)}), 200


@bp.post("/<customer_id>/consent")
@require_role("staff")
def update_consent(customer_id):
    data = request.get_json(force=True) or {}
    channel = data.get("channel")
    action = data.get("action")
    if not channel or not action:
        return jsonify({"success": False, "message": "channel and action required"}), 400

    with db.get_db() as session:
        try:
            customer = customer_engine.get_customer_by_id(
                session, tenant_id=get_current_context().tenant_id, customer_id=uuid.UUID(customer_id)
            )
            customer_engine.update_consent(
                session, customer=customer, channel=channel, action=action,
                source=data.get("source", "pos"),
            )
            session.commit()
            return jsonify({"success": True, "message": f"Consent {action} for {channel} recorded"}), 200
        except ValueError as e:
            return jsonify({"success": False, "message": str(e)}), 400


@bp.post("/merge")
@require_role("manager")
def merge():
    data = request.get_json(force=True) or {}
    source_id = data.get("source_id")
    target_id = data.get("target_id")
    if not source_id or not target_id:
        return jsonify({"success": False, "message": "source_id and target_id required"}), 400

    ikey = data.get("idempotency_key") or str(uuid.uuid4())
    with db.get_db() as session:
        try:
            actor = g.current_user["id"] if hasattr(g, "current_user") and g.current_user else None
            log = customer_engine.merge_customers(
                session, source_id=uuid.UUID(source_id), target_id=uuid.UUID(target_id),
                tenant_id=get_current_context().tenant_id, actor_id=uuid.UUID(actor) if actor else None,
                reason=data.get("reason"), idempotency_key=ikey,
            )
            session.commit()
            return jsonify({
                "success": True,
                "merge_log_id": str(log.id),
                "source_id": str(source_id),
                "target_id": str(target_id),
            }), 200
        except customer_engine.MergeConflictError as e:
            return jsonify({"success": False, "message": str(e)}), 409
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400


@bp.post("/feedback")
def submit_feedback():
    """Submits order feedback rating and review comment."""
    data = request.get_json(force=True) or {}
    order_id = data.get("order_id")
    rating = data.get("rating")
    comment = data.get("comment", "").strip()

    if not order_id or not rating or not (1 <= int(rating) <= 5):
        return jsonify({"success": False, "message": "order_id and rating (1-5) required"}), 400

    ctx = get_current_context()
    with db.get_db() as session:
        fb = Feedback(
            tenant_id=ctx.tenant_id,
            outlet_id=ctx.outlet_id,
            order_id=int(order_id),
            rating=int(rating),
            comment=comment,
        )
        session.add(fb)
        session.commit()
        return jsonify({
            "success": True,
            "feedback": {
                "id": fb.id,
                "order_id": fb.order_id,
                "rating": fb.rating,
                "comment": fb.comment,
                "created_at": fb.created_at.isoformat() if fb.created_at else None,
            },
            "alert_triggered": int(rating) <= 2,
        }), 201


@bp.get("/feedback")
@require_role("staff")
def list_feedback():
    """Lists feedback entries and computes Net Promoter / satisfaction score."""
    ctx = get_current_context()
    limit = min(int(request.args.get("limit", 50)), 200)

    with db.get_db() as session:
        feedbacks = session.execute(
            select(Feedback)
            .where(Feedback.tenant_id == ctx.tenant_id)
            .order_by(Feedback.created_at.desc())
            .limit(limit)
        ).scalars().all()

        total = len(feedbacks)
        avg_rating = round(sum(f.rating for f in feedbacks) / max(1, total), 2) if total else 5.0
        promoters = sum(1 for f in feedbacks if f.rating in (4, 5))
        detractors = sum(1 for f in feedbacks if f.rating in (1, 2))
        nps = round(((promoters - detractors) / max(1, total)) * 100, 1) if total else 100.0

        return jsonify({
            "success": True,
            "summary": {
                "total_responses": total,
                "average_rating": avg_rating,
                "promoters_count": promoters,
                "detractors_count": detractors,
                "nps_score": nps,
            },
            "feedback": [
                {
                    "id": f.id,
                    "order_id": f.order_id,
                    "rating": f.rating,
                    "comment": f.comment,
                    "created_at": f.created_at.isoformat() if f.created_at else None,
                }
                for f in feedbacks
            ],
        }), 200


@bp.get("/segments/summary")
@require_role("staff")
def get_segments_summary():
    """Computes real-time cohort counts across standard customer segments."""
    ctx = get_current_context()
    with db.get_db() as session:
        churn_count = segment_engine.count_segment(
            session, tenant_id=ctx.tenant_id, filter_rules={"no_order_in_days": 30}
        )
        high_spenders = segment_engine.count_segment(
            session, tenant_id=ctx.tenant_id, filter_rules={"min_spend_paise": 200000}
        )
        regulars = segment_engine.count_segment(
            session, tenant_id=ctx.tenant_id, filter_rules={"min_orders": 3}
        )
        total_active = segment_engine.count_segment(
            session, tenant_id=ctx.tenant_id, filter_rules={}
        )

        return jsonify({
            "success": True,
            "segments": [
                {"key": "total_active", "label": "All Registered Guests", "count": total_active, "color": "indigo"},
                {"key": "high_spenders", "label": "High Spenders (>₹2,000)", "count": high_spenders, "color": "emerald"},
                {"key": "regulars", "label": "Frequent Regulars (3+ Orders)", "count": regulars, "color": "amber"},
                {"key": "churn_risk", "label": "At Churn Risk (No visits 30d)", "count": churn_count, "color": "rose"},
            ]
        }), 200
