from __future__ import annotations
import uuid, secrets
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, func
from models import Customer, MessageLog


class MessagingError(Exception):
    pass

class ConsentBlockedError(MessagingError):
    pass

class FrequencyCapError(MessagingError):
    pass


def _consent_ok(customer, channel):
    """
    Channel-specific consent is authoritative.
    marketing_consent is an umbrella opt-in and does NOT override channel opt-outs.
    Both marketing_consent AND {channel}_consent must be True.
    """
    if not getattr(customer, "marketing_consent", False):
        return False
    if channel == "whatsapp":
        return bool(getattr(customer, "whatsapp_consent", False))
    elif channel == "sms":
        return bool(getattr(customer, "sms_consent", False))
    elif channel == "email":
        return bool(getattr(customer, "email_consent", False))
    elif channel == "push":
        return True
    return False


def _frequency_cap_ok(session, *, tenant_id, customer_id, channel, cap_days):
    if not cap_days:
        return True
    cutoff = datetime.now(timezone.utc) - timedelta(days=cap_days)
    count = session.execute(
        select(func.count()).select_from(MessageLog).where(
            MessageLog.tenant_id == tenant_id, MessageLog.customer_id == customer_id,
            MessageLog.channel == channel, MessageLog.status.notin_(["failed"]),
            MessageLog.created_at >= cutoff,
        )
    ).scalar() or 0
    return count == 0


def send_message(session, *, customer, channel, template_id, variables,
                 idempotency_key, campaign_id=None, frequency_cap_days=7):
    existing = session.execute(
        select(MessageLog).where(MessageLog.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing:
        return existing

    # Pre-dispatch re-verification: re-query latest customer state from DB to catch later opt-outs
    live_customer = session.execute(
        select(Customer).where(Customer.id == customer.id)
    ).scalar_one_or_none()
    target_cust = live_customer or customer

    if not _consent_ok(target_cust, channel):
        raise ConsentBlockedError(f"Customer {target_cust.id} has not consented to {channel} messages or has opted out")
    if not _frequency_cap_ok(session, tenant_id=target_cust.tenant_id, customer_id=target_cust.id,
                              channel=channel, cap_days=frequency_cap_days):
        raise FrequencyCapError(f"Frequency cap ({frequency_cap_days}d) not yet elapsed")

    log = MessageLog(
        tenant_id=target_cust.tenant_id, customer_id=target_cust.id, campaign_id=campaign_id,
        channel=channel, provider="mock", status="queued", idempotency_key=idempotency_key,
    )
    session.add(log)
    session.flush()

    log.provider = "mock"
    log.provider_msg_id = f"mock_{secrets.token_hex(8)}"
    log.status = "sent"
    log.sent_at = datetime.now(timezone.utc)
    session.flush()
    return log
