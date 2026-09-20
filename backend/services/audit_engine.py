from __future__ import annotations

import logging
import uuid
from typing import Any, Optional
from sqlalchemy.orm import Session

from models import AuditLog
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID, get_current_context

logger = logging.getLogger(__name__)


class AuditEngine:
    """
    Authoritative Audit Engine adhering to Phase 3A.0 specification.
    Produces structured immutable audit logs for all security and business state mutations.
    Preserves transaction boundaries — flushes without committing.
    """

    @staticmethod
    def log(
        session: Session,
        action: str,
        entity_type: str,
        entity_id: str | uuid.UUID,
        payload: Optional[dict[str, Any]] = None,
        actor_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        ctx = get_current_context()
        tenant_id = ctx.tenant_id if ctx else DEFAULT_TENANT_ID
        effective_actor = actor_id or (ctx.user_id if ctx else None)
        effective_ip = ip_address or (ctx.ip_address if ctx else "127.0.0.1")
        effective_ua = user_agent or (ctx.user_agent if ctx else "unknown")

        log_entry = AuditLog(
            tenant_id=tenant_id,
            user_id=effective_actor,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            payload=payload or {},
            ip_address=effective_ip,
            user_agent=effective_ua,
        )
        session.add(log_entry)
        session.flush()
        return log_entry
