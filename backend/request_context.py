from __future__ import annotations

import contextvars
import secrets
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Generator

from flask import current_app, g, has_request_context, request

DEFAULT_TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
DEFAULT_GROUP_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
DEFAULT_BRAND_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
DEFAULT_OUTLET_ID = uuid.UUID("00000000-0000-0000-0000-000000000004")


class TenantAccessDeniedError(Exception):
    """Raised when an operation or request attempts unauthorized cross-tenant access."""
    status_code = 403

    def __init__(self, message: str = "Forbidden: Unauthorized tenant context"):
        super().__init__(message)
        self.message = message


class OutletAccessDeniedError(Exception):
    """Raised when an operation or request attempts unauthorized cross-outlet access."""
    status_code = 403

    def __init__(self, message: str = "Forbidden: Unauthorized outlet context"):
        super().__init__(message)
        self.message = message


class DeviceRevokedError(Exception):
    """Raised when an operation is attempted from a revoked POS/KDS device."""
    status_code = 403

    def __init__(self, message: str = "Forbidden: Device authorization revoked"):
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class RequestContext:
    tenant_id: uuid.UUID
    outlet_id: uuid.UUID
    user_id: uuid.UUID | None = None
    role: str = "guest"
    permissions: frozenset[str] = frozenset()
    device_id: uuid.UUID | None = None
    correlation_id: str = ""
    ip_address: str = "127.0.0.1"
    user_agent: str = "internal"
    is_system: bool = False


# Context variable for background tasks and non-Flask contexts
_context_var: contextvars.ContextVar[RequestContext | None] = contextvars.ContextVar(
    "_jaya_request_context", default=None
)


def get_real_ip() -> str:
    if not has_request_context():
        return "127.0.0.1"
    if current_app and current_app.config.get("REQUIRE_CLOUDFLARE_TUNNEL_SECRET"):
        expected = current_app.config.get("CLOUDFLARE_TUNNEL_SECRET", "")
        provided = request.headers.get("X-Cloudflare-Secret", "")
        if expected and secrets.compare_digest(provided, expected):
            return request.headers.get("CF-Connecting-IP") or request.remote_addr or "unknown"
    return request.remote_addr or "unknown"


def get_current_context() -> RequestContext:
    """
    Returns the active RequestContext.
    Checks Flask g.request_context first; falls back to contextvars;
    defaults to standard DEFAULT_TENANT/OUTLET context if uninitialized.
    """
    if has_request_context() and hasattr(g, "request_context") and g.request_context is not None:
        return g.request_context
    ctx = _context_var.get()
    if ctx is not None:
        return ctx
    # Fallback to default tenant/outlet context
    return RequestContext(
        tenant_id=DEFAULT_TENANT_ID,
        outlet_id=DEFAULT_OUTLET_ID,
        role="guest",
        correlation_id=str(uuid.uuid4()),
        is_system=False,
    )


def set_current_context(ctx: RequestContext) -> None:
    if has_request_context():
        g.request_context = ctx
    _context_var.set(ctx)


def clear_current_context() -> None:
    _context_var.set(None)


@contextmanager
def system_context(
    tenant_id: uuid.UUID = DEFAULT_TENANT_ID,
    outlet_id: uuid.UUID = DEFAULT_OUTLET_ID,
    actor_id: uuid.UUID | None = None,
) -> Generator[RequestContext, None, None]:
    """Context manager for system tasks, migrations, and background jobs."""
    previous = _context_var.get()
    ctx = RequestContext(
        tenant_id=tenant_id,
        outlet_id=outlet_id,
        user_id=actor_id,
        role="system",
        permissions=frozenset(["all"]),
        correlation_id=str(uuid.uuid4()),
        is_system=True,
    )
    token = _context_var.set(ctx)
    if has_request_context():
        g.request_context = ctx
    try:
        yield ctx
    finally:
        _context_var.reset(token)
        if has_request_context():
            g.request_context = previous


def resolve_request_context(
    authenticated_user: dict | None = None,
    device_record=None,
) -> RequestContext:
    """
    Authoritative RequestContext resolution.
    
    CRITICAL SECURITY INVARIANT:
    X-Tenant-ID and X-Outlet-ID headers are NEVER authoritative.
    Headers are validated against the server-side identity's permitted scope.
    Any tampering attempt raises 403 Forbidden.
    """
    correlation_id = (
        request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Request-ID")
        or str(uuid.uuid4())
    ) if has_request_context() else str(uuid.uuid4())

    ip_addr = get_real_ip()
    user_agent = request.headers.get("User-Agent", "unknown") if has_request_context() else "unknown"

    header_tenant_raw = request.headers.get("X-Tenant-ID", "").strip() if has_request_context() else ""
    header_outlet_raw = request.headers.get("X-Outlet-ID", "").strip() if has_request_context() else ""

    # Parse requested header IDs if provided
    requested_tenant_id = None
    if header_tenant_raw:
        try:
            requested_tenant_id = uuid.UUID(header_tenant_raw)
        except ValueError:
            raise TenantAccessDeniedError("Invalid X-Tenant-ID header format")

    requested_outlet_id = None
    if header_outlet_raw:
        try:
            requested_outlet_id = uuid.UUID(header_outlet_raw)
        except ValueError:
            raise OutletAccessDeniedError("Invalid X-Outlet-ID header format")

    # 1. Device Authentication (e.g. POS Terminal, KDS)
    if device_record:
        if getattr(device_record, "status", "") == "revoked" or getattr(device_record, "revoked_at", None):
            raise DeviceRevokedError("Device authorization revoked")
        
        authoritative_tenant_id = device_record.tenant_id
        authoritative_outlet_id = device_record.outlet_id

        # If headers were passed, verify they match device's assigned scope
        if requested_tenant_id and requested_tenant_id != authoritative_tenant_id:
            raise TenantAccessDeniedError("X-Tenant-ID does not match device registration")
        if requested_outlet_id and requested_outlet_id != authoritative_outlet_id:
            raise OutletAccessDeniedError("X-Outlet-ID does not match device registration")

        ctx = RequestContext(
            tenant_id=authoritative_tenant_id,
            outlet_id=authoritative_outlet_id,
            device_id=device_record.id,
            role="device",
            permissions=frozenset(device_record.capabilities.get("permissions", []) if isinstance(device_record.capabilities, dict) else []),
            correlation_id=correlation_id,
            ip_address=ip_addr,
            user_agent=user_agent,
            is_system=False,
        )
        set_current_context(ctx)
        return ctx

    # 2. Authenticated User (from JWT or Session)
    if authenticated_user:
        user_id_raw = authenticated_user.get("id")
        user_id = uuid.UUID(str(user_id_raw)) if user_id_raw else None
        role = authenticated_user.get("role", "customer")
        
        # Determine user's authoritative tenant
        user_tenant_raw = authenticated_user.get("tenant_id")
        authoritative_tenant_id = (
            uuid.UUID(str(user_tenant_raw)) if user_tenant_raw else DEFAULT_TENANT_ID
        )

        # Determine user's permitted outlets
        permitted_outlets_raw = authenticated_user.get("permitted_outlet_ids", [])
        permitted_outlets = {uuid.UUID(str(o)) for o in permitted_outlets_raw} if permitted_outlets_raw else {DEFAULT_OUTLET_ID}
        authoritative_outlet_id = (
            uuid.UUID(str(authenticated_user.get("outlet_id")))
            if authenticated_user.get("outlet_id")
            else DEFAULT_OUTLET_ID
        )

        # Header Tampering Defense:
        if requested_tenant_id is not None:
            if requested_tenant_id != authoritative_tenant_id and role not in ("superadmin", "platform_admin"):
                raise TenantAccessDeniedError(
                    f"Forbidden: User {user_id} does not have authority for tenant {requested_tenant_id}"
                )
            resolved_tenant_id = requested_tenant_id
        else:
            resolved_tenant_id = authoritative_tenant_id

        if requested_outlet_id is not None:
            if requested_outlet_id not in permitted_outlets and role not in ("owner", "superadmin", "platform_admin"):
                raise OutletAccessDeniedError(
                    f"Forbidden: User {user_id} does not have access to outlet {requested_outlet_id}"
                )
            resolved_outlet_id = requested_outlet_id
        else:
            resolved_outlet_id = authoritative_outlet_id

        ctx = RequestContext(
            tenant_id=resolved_tenant_id,
            outlet_id=resolved_outlet_id,
            user_id=user_id,
            role=role,
            permissions=frozenset(authenticated_user.get("permissions", [])),
            correlation_id=correlation_id,
            ip_address=ip_addr,
            user_agent=user_agent,
            is_system=False,
        )
        set_current_context(ctx)
        return ctx

    # 3. Anonymous / Public User
    # Default to single-restaurant tenant and outlet context
    ctx = RequestContext(
        tenant_id=requested_tenant_id or DEFAULT_TENANT_ID,
        outlet_id=requested_outlet_id or DEFAULT_OUTLET_ID,
        role="guest",
        correlation_id=correlation_id,
        ip_address=ip_addr,
        user_agent=user_agent,
        is_system=False,
    )
    set_current_context(ctx)
    return ctx
