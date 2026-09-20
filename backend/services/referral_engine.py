from __future__ import annotations
import uuid, secrets
from datetime import datetime, timezone
from sqlalchemy import select
from models import Referral


class ReferralError(Exception):
    pass


def generate_referral_code():
    return secrets.token_urlsafe(6).upper()[:8]


def get_or_create_referral(session, *, tenant_id, referrer_user_id):
    existing = session.execute(
        select(Referral).where(
            Referral.tenant_id == tenant_id,
            Referral.referrer_user_id == referrer_user_id
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    code = generate_referral_code()
    referral = Referral(
        tenant_id=tenant_id, referrer_user_id=referrer_user_id,
        referral_code=code, idempotency_key=str(uuid.uuid4()),
    )
    session.add(referral)
    session.flush()
    return referral


def qualify_referral(session, *, tenant_id, referral_code, referred_customer_id,
                     referred_phone=None, referrer_phone=None, idempotency_key):
    from services.customer_engine import normalize_phone
    from models import Customer
    from services.loyalty_engine import bonus_points

    existing = session.execute(
        select(Referral).where(Referral.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing and existing.qualified_at:
        return existing

    referral = session.execute(
        select(Referral).where(Referral.referral_code == referral_code,
                               Referral.tenant_id == tenant_id)
    ).scalar_one_or_none()
    if not referral:
        raise ReferralError(f"Referral code {referral_code!r} not found")

    if referral.qualified_at:
        raise ReferralError("Referral already qualified: code or customer already registered")

    if referred_phone and referrer_phone:
        nr = normalize_phone(referred_phone)
        nrr = normalize_phone(referrer_phone)
        if nr and nrr and nr == nrr:
            raise ReferralError("Self-referral is not permitted")

    # Check if referred customer was already qualified in any referral
    already_referred = session.execute(
        select(Referral).where(
            Referral.tenant_id == tenant_id,
            Referral.referred_customer_id == referred_customer_id,
            Referral.qualified_at != None,
        )
    ).scalar_one_or_none()
    if already_referred:
        raise ReferralError("Customer is already registered via a referral")

    # Cycle detection: did this referred customer previously refer this referrer?
    ref_cust = session.execute(
        select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.user_id == referral.referrer_user_id,
        )
    ).scalar_one_or_none()
    if ref_cust:
        cycle = session.execute(
            select(Referral).where(
                Referral.tenant_id == tenant_id,
                Referral.referred_customer_id == ref_cust.id,
                Referral.qualified_at != None,
            )
        ).scalar_one_or_none()
        if cycle:
            referred_cust = session.execute(
                select(Customer).where(
                    Customer.tenant_id == tenant_id,
                    Customer.id == referred_customer_id,
                )
            ).scalar_one_or_none()
            if referred_cust and cycle.referrer_user_id == referred_cust.user_id:
                raise ReferralError("Customer is already registered via a referral: cycle referral blocked")

    referral.referred_customer_id = referred_customer_id
    referral.qualified_at = datetime.now(timezone.utc)
    referral.idempotency_key = idempotency_key

    # Award 100 bonus loyalty points to referrer customer
    if ref_cust:
        bonus_points(
            session,
            tenant_id=tenant_id,
            customer_id=ref_cust.id,
            points=100,
            reason="referral_reward",
            idempotency_key=f"ref_reward:{referral.id}:{referred_customer_id}",
        )

    session.flush()
    return referral
