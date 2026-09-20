from __future__ import annotations
from request_context import get_current_context
import uuid
from flask import Blueprint, g, jsonify, request
from sqlalchemy import select
from auth import require_role
import db
from models import MarketingCampaign
from services.campaign_engine import (
    create_campaign, transition_status, preview_audience,
    execute_campaign, CampaignError
)

bp = Blueprint("campaigns", __name__, url_prefix="/api/campaigns")


@bp.get("")
@require_role("manager")
def list_campaigns():
    with db.get_db() as session:
        campaigns = session.execute(
            select(MarketingCampaign)
            .where(MarketingCampaign.tenant_id == get_current_context().tenant_id)
            .order_by(MarketingCampaign.created_at.desc())
            .limit(100)
        ).scalars().all()
        return jsonify({"success": True, "campaigns": [c.to_dict() for c in campaigns]}), 200


@bp.post("")
@require_role("manager")
def create():
    data = request.get_json(force=True) or {}
    required = ("name", "objective", "channel", "audience_filter")
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"success": False, "message": f"Missing: {missing}"}), 400
    with db.get_db() as session:
        campaign = create_campaign(
            session,
            tenant_id=get_current_context().tenant_id,
            name=data["name"],
            objective=data["objective"],
            channel=data["channel"],
            audience_filter=data["audience_filter"],
            offer_type=data.get("offer_type", "none"),
            offer_payload=data.get("offer_payload") or {},
            message_template=data.get("message_template"),
            frequency_cap_days=int(data.get("frequency_cap_days", 7)),
            start_at=data.get("start_at"),
            end_at=data.get("end_at"),
            budget_paise=data.get("budget_paise"),
            created_by=uuid.UUID(g.current_user["id"]) if (hasattr(g, "current_user") and g.current_user and g.current_user.get("id")) else None,
        )
        session.commit()
        session.refresh(campaign)
        return jsonify({"success": True, "campaign": campaign.to_dict()}), 201


@bp.get("/<campaign_id>")
@require_role("manager")
def get(campaign_id):
    with db.get_db() as session:
        campaign = session.execute(
            select(MarketingCampaign).where(
                MarketingCampaign.id == uuid.UUID(campaign_id),
                MarketingCampaign.tenant_id == get_current_context().tenant_id,
            )
        ).scalar_one_or_none()
        if not campaign:
            return jsonify({"success": False, "message": "Campaign not found"}), 404
        audience_count = preview_audience(session, campaign=campaign)
        result = campaign.to_dict()
        result["audience_count"] = audience_count
        return jsonify({"success": True, "campaign": result}), 200


@bp.post("/<campaign_id>/transition")
@require_role("manager")
def transition(campaign_id):
    data = request.get_json(force=True) or {}
    new_status = data.get("status")
    if not new_status:
        return jsonify({"success": False, "message": "status required"}), 400
    with db.get_db() as session:
        try:
            campaign = transition_status(
                session, campaign_id=uuid.UUID(campaign_id),
                tenant_id=get_current_context().tenant_id, new_status=new_status,
                actor_id=g.current_user["id"] if g.current_user else None,
            )
            session.commit()
            return jsonify({"success": True, "campaign": campaign.to_dict()}), 200
        except CampaignError as e:
            return jsonify({"success": False, "message": str(e)}), 409


@bp.post("/<campaign_id>/execute")
@require_role("manager")
def execute(campaign_id):
    with db.get_db() as session:
        try:
            queued, skipped = execute_campaign(
                session, campaign_id=uuid.UUID(campaign_id),
                tenant_id=get_current_context().tenant_id, actor_id=g.current_user["id"] if g.current_user else None,
            )
            session.commit()
            return jsonify({
                "success": True,
                "queued": queued,
                "skipped": skipped,
            }), 200
        except CampaignError as e:
            return jsonify({"success": False, "message": str(e)}), 409
