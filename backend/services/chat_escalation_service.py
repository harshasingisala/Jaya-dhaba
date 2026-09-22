"""
chat_escalation_service.py — Service for managing customer chat escalations and staff alerts.

Handles:
- Recording escalation incidents triggered by [[STAFF_ALERT]] marker
- Real-time notification dispatch via Socket.IO
- Escalation status lifecycle (pending -> acknowledged -> resolved)
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from sqlalchemy import select, desc, and_

from database import get_db
from models import CustomerEscalation, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID

logger = logging.getLogger(__name__)


def notify_staff(
    session_id: str,
    customer_message: str,
    bot_reply: Optional[str] = None,
    outlet_id: Optional[uuid.UUID] = None,
    tenant_id: Optional[uuid.UUID] = None,
    table_no: Optional[str] = None,
    customer_phone: Optional[str] = None,
    customer_name: Optional[str] = None,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Records an urgent staff escalation and emits real-time notifications to staff."""
    target_tenant_id = tenant_id or DEFAULT_TENANT_ID
    target_outlet_id = outlet_id or DEFAULT_OUTLET_ID
    escalation_reason = reason or "Staff assistance requested via Jaya Chatbot ([[STAFF_ALERT]])"

    try:
        with get_db() as session:
            escalation = CustomerEscalation(
                session_id=session_id,
                table_no=table_no,
                customer_phone=customer_phone,
                customer_name=customer_name,
                reason=escalation_reason,
                customer_message=customer_message,
                bot_reply=bot_reply,
                status="pending",
                tenant_id=target_tenant_id,
                outlet_id=target_outlet_id,
            )
            session.add(escalation)
            session.commit()
            session.refresh(escalation)
            escalation_dict = escalation.to_dict()

        # Emit real-time alert via Socket.IO
        try:
            from realtime import broadcast, _queue_emit
            alert_payload = {
                "id": f"escalation-{escalation_dict['id']}",
                "type": "CHAT_ESCALATION",
                "severity": "critical",
                "title": f"Staff Alert: {table_no or 'Online Customer'}",
                "description": customer_message[:150],
                "session_id": session_id,
                "table_no": table_no,
                "created_at": escalation_dict["created_at"],
                "escalation_id": escalation_dict["id"],
            }
            broadcast("staff_alert", alert_payload)
            if target_outlet_id:
                _queue_emit("staff_alert", alert_payload, room=f"outlet_{target_outlet_id}")
        except Exception as emit_err:
            logger.warning("Failed to emit realtime staff alert: %s", emit_err)

        return escalation_dict

    except Exception as err:
        logger.error("Failed to record customer escalation: %s", err, exc_info=True)
        return {
            "id": None,
            "session_id": session_id,
            "status": "error",
            "error": str(err),
        }


def list_escalations(
    tenant_id: Optional[uuid.UUID] = None,
    outlet_id: Optional[uuid.UUID] = None,
    status_filter: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Lists escalations filtered by tenant, outlet, and status."""
    target_tenant_id = tenant_id or DEFAULT_TENANT_ID

    with get_db() as session:
        query = select(CustomerEscalation).where(CustomerEscalation.tenant_id == target_tenant_id)
        if outlet_id:
            query = query.where(CustomerEscalation.outlet_id == outlet_id)
        if status_filter:
            query = query.where(CustomerEscalation.status == status_filter)

        query = query.order_by(desc(CustomerEscalation.created_at)).limit(limit)
        results = session.execute(query).scalars().all()
        return [esc.to_dict() for esc in results]


def resolve_escalation(
    escalation_id: int,
    user_id: Optional[uuid.UUID] = None,
    notes: Optional[str] = None,
    new_status: str = "resolved",
) -> Optional[Dict[str, Any]]:
    """Marks an escalation as acknowledged or resolved."""
    with get_db() as session:
        escalation = session.get(CustomerEscalation, escalation_id)
        if not escalation:
            return None

        escalation.status = new_status
        escalation.resolution_notes = notes
        if user_id:
            escalation.resolved_by = user_id
        escalation.resolved_at = datetime.now(timezone.utc)

        session.commit()
        session.refresh(escalation)
        return escalation.to_dict()
