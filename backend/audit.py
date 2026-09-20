from __future__ import annotations

import logging
import uuid

from flask import g, request

import db
from request_context import get_real_ip


def client_ip() -> str:
    return get_real_ip()


from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.engine import Connection


def audit(conn=None, action: str = None, entity_type: str = None, entity_id = None, payload: dict | None = None, user_id: int | None = None, **kwargs) -> None:
    if conn is None:
        conn = kwargs.get("session")
    if action is None:
        action = kwargs.get("event_type", "unknown")
    if entity_type is None:
        entity_type = kwargs.get("entity_name", "unknown")
    if user_id is None:
        user_id = kwargs.get("actor_id")
    payload_data = dict(payload) if isinstance(payload, dict) else (payload or {})
    if request:
        payload_data.setdefault("ip", client_ip())
        payload_data.setdefault("user_agent", request.headers.get("User-Agent", ""))

    from request_context import get_current_context, DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID
    ctx = get_current_context()
    tenant_id = kwargs.get("tenant_id") or getattr(ctx, "tenant_id", None) or DEFAULT_TENANT_ID
    outlet_id = kwargs.get("outlet_id") or getattr(ctx, "outlet_id", None) or DEFAULT_OUTLET_ID
    actor = user_id
    if actor is None:
        current = getattr(g, "current_user", None)
        actor = current.get("id") if isinstance(current, dict) else None
    if isinstance(actor, uuid.UUID):
        actor = str(actor)

    ip_addr = payload_data.get("ip", "127.0.0.1")
    ua = payload_data.get("user_agent", "")

    if isinstance(conn, (Session, Connection)):
        conn.execute(
            text(
                """
                INSERT INTO audit_log (tenant_id, outlet_id, user_id, action, entity_type, entity_id, payload, ip_address, user_agent, created_at)
                VALUES (:tid, :oid, :u, :a, :et, :ei, :p, :ip, :ua, :ca)
                """
            ),
            {
                "tid": str(tenant_id),
                "oid": str(outlet_id),
                "u": actor,
                "a": action,
                "et": entity_type,
                "ei": str(entity_id),
                "p": db.encode_json(payload_data),
                "ip": ip_addr,
                "ua": ua,
                "ca": db.utc_now(),
            },
        )
    else:
        conn.execute(
            """
            INSERT INTO audit_log (tenant_id, outlet_id, user_id, action, entity_type, entity_id, payload, ip_address, user_agent, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (str(tenant_id), str(outlet_id), actor, action, entity_type, str(entity_id), db.encode_json(payload_data), ip_addr, ua, db.utc_now()),
        )


def audit_out_of_band(database_url: str, action: str, entity_type: str, entity_id, payload: dict | None = None, user_id: int | None = None) -> None:
    try:
        with db.transaction(database_url) as conn:
            audit(conn, action, entity_type, entity_id, payload, user_id)
    except Exception:
        logging.getLogger(__name__).exception("audit_out_of_band_failed", extra={"action": action, "entity_type": entity_type, "entity_id": str(entity_id)})
        raise
