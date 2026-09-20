from __future__ import annotations
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from models import MarketingCampaign, CampaignAudienceSnapshot


class CampaignError(Exception):
    pass


VALID_TRANSITIONS = {
    "draft": {"scheduled", "cancelled", "running"},
    "scheduled": {"running", "cancelled"},
    "running": {"paused", "completed", "cancelled"},
    "paused": {"running", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


def create_campaign(session, *, tenant_id, name, objective, channel, audience_filter,
                    offer_type="none", offer_payload=None, message_template=None,
                    frequency_cap_days=7, start_at=None, end_at=None,
                    budget_paise=None, created_by=None):
    campaign = MarketingCampaign(
        tenant_id=tenant_id, name=name, objective=objective, channel=channel,
        audience_filter=audience_filter or {}, offer_type=offer_type,
        offer_payload=offer_payload or {}, message_template=message_template,
        frequency_cap_days=frequency_cap_days, start_at=start_at, end_at=end_at,
        budget_paise=budget_paise, created_by=created_by, status="draft",
    )
    session.add(campaign)
    session.flush()
    return campaign


def transition_status(session, *, campaign_id, tenant_id, new_status, actor_id=None):
    campaign = session.execute(
        select(MarketingCampaign).where(
            MarketingCampaign.id == campaign_id, MarketingCampaign.tenant_id == tenant_id)
    ).scalar_one_or_none()
    if not campaign:
        raise CampaignError(f"Campaign {campaign_id} not found")
    allowed = VALID_TRANSITIONS.get(campaign.status, set())
    if new_status not in allowed:
        raise CampaignError(f"Cannot transition from {campaign.status!r} to {new_status!r}")
    campaign.status = new_status
    campaign.updated_at = datetime.now(timezone.utc)
    if new_status == "running":
        campaign.executed_at = datetime.now(timezone.utc)
    if new_status == "cancelled":
        campaign.cancelled_at = datetime.now(timezone.utc)
        campaign.cancelled_by = actor_id
    return campaign


def preview_audience(session, *, campaign):
    from services.segment_engine import count_segment
    return count_segment(session, tenant_id=campaign.tenant_id,
                         filter_rules=campaign.audience_filter or {})


def execute_campaign(session, *, campaign_id, tenant_id, actor_id=None):
    from services.segment_engine import evaluate_segment
    from services.messaging_service import send_message, ConsentBlockedError, FrequencyCapError
    campaign = session.execute(
        select(MarketingCampaign).where(
            MarketingCampaign.id == campaign_id, MarketingCampaign.tenant_id == tenant_id
        ).with_for_update()
    ).scalar_one_or_none()
    if not campaign:
        raise CampaignError(f"Campaign {campaign_id} not found")
    if campaign.status not in ("scheduled", "draft"):
        raise CampaignError(f"Campaign must be scheduled or draft to execute (current: {campaign.status})")
    campaign.status = "running"
    campaign.executed_at = datetime.now(timezone.utc)
    campaign.updated_at = datetime.now(timezone.utc)
    customers = evaluate_segment(session, tenant_id=tenant_id,
                                 filter_rules=campaign.audience_filter or {}, per_page=1000)
    queued, skipped = 0, 0
    for customer in customers:
        ikey = f"{campaign_id}:{customer.id}"
        existing_snap = session.execute(
            select(CampaignAudienceSnapshot).where(
                CampaignAudienceSnapshot.marketing_campaign_id == campaign_id,
                CampaignAudienceSnapshot.customer_id == customer.id,
            )
        ).scalar_one_or_none()
        if existing_snap:
            skipped += 1
            continue
        snap = CampaignAudienceSnapshot(
            marketing_campaign_id=campaign_id, customer_id=customer.id,
            status="queued", idempotency_key=ikey,
        )
        session.add(snap)
        try:
            send_message(
                session, customer=customer, channel=campaign.channel,
                template_id=campaign.objective,
                variables={"name": customer.name or "Valued Customer"},
                idempotency_key=f"msg:{ikey}", campaign_id=campaign_id,
                frequency_cap_days=campaign.frequency_cap_days,
            )
            snap.status = "sent"
            snap.sent_at = datetime.now(timezone.utc)
            queued += 1
        except (ConsentBlockedError, FrequencyCapError):
            snap.status = "cancelled"
            skipped += 1
    if customers:
        campaign.status = "completed"
        campaign.updated_at = datetime.now(timezone.utc)
    return queued, skipped


def record_attribution(session, *, tenant_id, order_id, campaign_id, customer_id=None, amount_paise=0):
    from models import CampaignAttribution
    existing = session.execute(
        select(CampaignAttribution).where(
            CampaignAttribution.tenant_id == tenant_id,
            CampaignAttribution.order_id == order_id,
        )
    ).scalar_one_or_none()
    if existing:
        existing.marketing_campaign_id = campaign_id
        existing.attributed_revenue_paise = amount_paise
        return existing
    attr = CampaignAttribution(
        tenant_id=tenant_id,
        marketing_campaign_id=campaign_id,
        order_id=order_id,
        customer_id=customer_id or uuid.uuid4(),
        attributed_revenue_paise=amount_paise,
    )
    session.add(attr)
    session.flush()
    return attr


def reverse_attribution(session, *, tenant_id, order_id):
    from models import CampaignAttribution
    existing = session.execute(
        select(CampaignAttribution).where(
            CampaignAttribution.tenant_id == tenant_id,
            CampaignAttribution.order_id == order_id,
        )
    ).scalar_one_or_none()
    if existing:
        existing.attributed_revenue_paise = 0
        return existing
    return None


def get_eligible_audience(session, *, tenant_id, channel, filter_rules=None):
    from models import Customer
    q = select(Customer).where(
        Customer.tenant_id == tenant_id,
        Customer.status == "active",
        Customer.marketing_consent == True,
    )
    if channel == "whatsapp":
        q = q.where(Customer.whatsapp_consent == True)
    elif channel == "sms":
        q = q.where(Customer.sms_consent == True)
    elif channel == "email":
        q = q.where(Customer.email_consent == True)
    return session.execute(q).scalars().all()


