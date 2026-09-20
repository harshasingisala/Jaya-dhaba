"""customer_engine.py -- Phase 3C Customer Identity Engine"""
from __future__ import annotations
import re
import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from models import Customer, CustomerMergeLog, ConsentLog

_NON_DIGIT = re.compile(r'[^\d]')
VALID_CHANNELS = {'whatsapp', 'sms', 'email', 'push'}
VALID_CONSENT_ACTIONS = {'opt_in', 'opt_out'}


def normalize_phone(raw):
    if not raw:
        return None
    raw_str = str(raw).strip()
    stripped = _NON_DIGIT.sub('', raw_str)
    if not stripped:
        return None
    if raw_str.startswith('+'):
        if len(stripped) >= 10:
            return f'+{stripped}'
        return None
    if len(stripped) == 10 and stripped[0] in '6789':
        return f'+91{stripped}'
    if len(stripped) == 11 and stripped[0] == '0' and stripped[1] in '6789':
        return f'+91{stripped[1:]}'
    if len(stripped) == 12 and stripped.startswith('91') and stripped[2] in '6789':
        return f'+{stripped}'
    if len(stripped) >= 10:
        return f'+{stripped}'
    return None


def normalize_email(raw):
    if not raw:
        return None
    clean = str(raw).strip().lower()
    return clean if clean else None


def get_or_create_customer(session, *, tenant_id, phone=None, email=None, name=None, user_id=None, primary_outlet_id=None):
    norm_phone = normalize_phone(phone)
    norm_email = normalize_email(email)
    if not norm_phone and not norm_email and not user_id:
        raise ValueError('At least one of phone, email, or user_id is required')
    existing = _find_existing(session, tenant_id, norm_phone, norm_email, user_id)
    if existing:
        if name and not existing.name:
            existing.name = name
            existing.updated_at = datetime.now(timezone.utc)
        return existing, False
    customer = Customer(
        tenant_id=tenant_id,
        primary_outlet_id=primary_outlet_id,
        user_id=user_id,
        name=name,
        phone=norm_phone,
        email=norm_email,
        status='active',
        loyalty_balance=0,
        loyalty_tier='bronze',
    )
    session.add(customer)
    session.flush()
    return customer, True


def _find_existing(session, tenant_id, phone, email, user_id):
    from sqlalchemy import select, or_
    clauses = []
    if phone:
        clauses.append((Customer.tenant_id == tenant_id) & (Customer.phone == phone))
    if email:
        clauses.append((Customer.tenant_id == tenant_id) & (Customer.email == email))
    if user_id:
        clauses.append((Customer.tenant_id == tenant_id) & (Customer.user_id == user_id))
    if not clauses:
        return None
    query = select(Customer).where(Customer.status.in_(['active', 'archived']) & or_(*clauses))
    return session.execute(query).scalar_one_or_none()


def lookup_customer(session, *, tenant_id, phone=None, email=None):
    norm_phone = normalize_phone(phone)
    norm_email = normalize_email(email)
    return _find_existing(session, tenant_id, norm_phone, norm_email, None)


def get_customer_by_id(session, *, tenant_id, customer_id):
    from sqlalchemy import select
    customer = session.execute(
        select(Customer).where(Customer.id == customer_id, Customer.tenant_id == tenant_id)
    ).scalar_one_or_none()
    if not customer:
        raise ValueError(f'Customer {customer_id} not found in tenant {tenant_id}')
    return customer


def update_consent(session, *, customer, channel, action, source='pos', ip_address=None):
    if channel not in VALID_CHANNELS:
        raise ValueError(f'Unknown consent channel: {channel}')
    if action not in VALID_CONSENT_ACTIONS:
        raise ValueError(f'Unknown consent action: {action}')
    log = ConsentLog(customer_id=customer.id, tenant_id=customer.tenant_id,
                     channel=channel, action=action, source=source, ip_address=ip_address)
    session.add(log)
    flag = action == 'opt_in'
    if channel == 'whatsapp':
        customer.whatsapp_consent = flag
    elif channel == 'sms':
        customer.sms_consent = flag
    elif channel == 'email':
        customer.email_consent = flag
    elif channel == 'push':
        customer.marketing_consent = flag
    customer.updated_at = datetime.now(timezone.utc)
    return log


class MergeConflictError(Exception):
    pass


def merge_customers(session, *, source_id, target_id, tenant_id, actor_id=None, reason=None, idempotency_key):
    from sqlalchemy import select
    existing_log = session.execute(
        select(CustomerMergeLog).where(CustomerMergeLog.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing_log:
        return existing_log
    if source_id == target_id:
        raise MergeConflictError('Cannot merge a customer into themselves')
    try:
        source = get_customer_by_id(session, tenant_id=tenant_id, customer_id=source_id)
        target = get_customer_by_id(session, tenant_id=tenant_id, customer_id=target_id)
    except ValueError as e:
        raise MergeConflictError(str(e))
    if source.status == 'merged':
        raise MergeConflictError(f'Source customer {source_id} is already merged')
    if target.status in ('merged', 'archived'):
        raise MergeConflictError(f'Target customer {target_id} is not active')
    target.total_orders = (target.total_orders or 0) + (source.total_orders or 0)
    target.total_spend_paise = (target.total_spend_paise or 0) + (source.total_spend_paise or 0)
    target.total_refund_paise = (target.total_refund_paise or 0) + (source.total_refund_paise or 0)
    target.loyalty_balance = (target.loyalty_balance or 0) + (source.loyalty_balance or 0)
    source.loyalty_balance = 0
    if source.first_visit_at and (not target.first_visit_at or source.first_visit_at < target.first_visit_at):
        target.first_visit_at = source.first_visit_at
    if source.last_visit_at and (not target.last_visit_at or source.last_visit_at > target.last_visit_at):
        target.last_visit_at = source.last_visit_at
    source.status = 'merged'
    source.merged_into_id = target.id
    source.merged_at = datetime.now(timezone.utc)
    source.updated_at = datetime.now(timezone.utc)
    target.updated_at = datetime.now(timezone.utc)
    merge_log = CustomerMergeLog(
        tenant_id=tenant_id, source_id=source_id, target_id=target_id,
        actor_id=actor_id, reason=reason, idempotency_key=idempotency_key,
    )
    session.add(merge_log)
    session.flush()
    return merge_log


def link_order_to_customer(session, *, tenant_id, guest_phone, order_total_paise, order_created_at=None):
    if not guest_phone:
        return None
    norm_phone = normalize_phone(guest_phone)
    if not norm_phone:
        return None
    customer = lookup_customer(session, tenant_id=tenant_id, phone=norm_phone)
    if not customer:
        return None
    customer.total_orders = (customer.total_orders or 0) + 1
    customer.total_spend_paise = (customer.total_spend_paise or 0) + order_total_paise
    now = order_created_at or datetime.now(timezone.utc)
    if not customer.first_visit_at:
        customer.first_visit_at = now
    if not customer.last_visit_at or now > customer.last_visit_at:
        customer.last_visit_at = now
    customer.updated_at = datetime.now(timezone.utc)
    return customer
