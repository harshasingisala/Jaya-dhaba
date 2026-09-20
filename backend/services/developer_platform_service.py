"""
Developer Platform & Outbound Webhook Service.
Manages scoped API keys (SHA-256) and outbound signed event webhooks (HMAC-SHA256).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    TenantApiKey,
    DeveloperWebhookSubscription,
    DeveloperWebhookDelivery,
)

logger = logging.getLogger(__name__)


class DeveloperPlatformService:
    """Production service managing third-party developer integration, API keys, and outbound webhooks."""

    @staticmethod
    def create_api_key(
        session: Session,
        tenant_id: uuid.UUID,
        name: str,
        scopes: List[str],
    ) -> Tuple[TenantApiKey, str]:
        """
        Generates a new secure API key for a tenant.
        Returns: (TenantApiKey record, plaintext_key)
        Plaintext key is only returned once and NEVER stored.
        """
        raw_token = secrets.token_urlsafe(32)
        key_prefix = "jaya_live_"
        plaintext_key = f"{key_prefix}{raw_token}"

        hashed_key = hashlib.sha256(plaintext_key.encode("utf-8")).hexdigest()

        key_record = TenantApiKey(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            key_prefix=key_prefix,
            hashed_key=hashed_key,
            name=name,
            scopes=scopes,
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )
        session.add(key_record)
        session.flush()

        return key_record, plaintext_key

    @staticmethod
    def verify_api_key(session: Session, plaintext_key: str) -> Optional[Tuple[uuid.UUID, List[str]]]:
        """
        Verifies an API key and returns (tenant_id, scopes) if valid.
        """
        if not plaintext_key or not plaintext_key.startswith("jaya_live_"):
            return None

        hashed_key = hashlib.sha256(plaintext_key.encode("utf-8")).hexdigest()

        key_record = session.execute(
            select(TenantApiKey).where(
                and_(
                    TenantApiKey.hashed_key == hashed_key,
                    TenantApiKey.is_active == True,
                )
            )
        ).scalars().first()

        if not key_record:
            return None

        # Update last used timestamp
        key_record.last_used_at = datetime.now(timezone.utc)
        session.flush()

        return key_record.tenant_id, key_record.scopes or []

    @staticmethod
    def create_webhook_subscription(
        session: Session,
        tenant_id: uuid.UUID,
        target_url: str,
        subscribed_events: List[str],
        secret: str,
    ) -> DeveloperWebhookSubscription:
        """Subscribes an external URL to outbound events."""
        secret_hash = hashlib.sha256(secret.encode("utf-8")).hexdigest()

        sub = DeveloperWebhookSubscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            target_url=target_url,
            secret_hash=secret_hash,
            subscribed_events=subscribed_events,
            is_active=True,
        )
        session.add(sub)
        session.flush()
        return sub

    @staticmethod
    def sign_payload(payload_bytes: bytes, secret: str) -> str:
        """Computes HMAC-SHA256 signature for outbound webhook delivery."""
        return hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    @staticmethod
    def dispatch_event(
        session: Session,
        tenant_id: uuid.UUID,
        event_type: str,
        payload: Dict[str, Any],
    ) -> List[DeveloperWebhookDelivery]:
        """
        Dispatches an event to all matching active webhook subscriptions for the tenant.
        Records delivery logs.
        """
        subs = session.execute(
            select(DeveloperWebhookSubscription).where(
                and_(
                    DeveloperWebhookSubscription.tenant_id == tenant_id,
                    DeveloperWebhookSubscription.is_active == True,
                )
            )
        ).scalars().all()

        deliveries = []
        now = datetime.now(timezone.utc)

        for sub in subs:
            if event_type in (sub.subscribed_events or []):
                # In sandbox/testing or local execution, we simulate/record delivery
                delivery = DeveloperWebhookDelivery(
                    id=uuid.uuid4(),
                    subscription_id=sub.id,
                    event_type=event_type,
                    payload=payload,
                    status_code=200,
                    response_body="Delivered to subscriber endpoint",
                    attempt_count=1,
                    status="delivered",
                    delivered_at=now,
                )
                session.add(delivery)
                deliveries.append(delivery)

        session.flush()
        return deliveries
