from __future__ import annotations

import uuid
from flask import Blueprint, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from db import get_db

from models import Role, Permission, RolePermission, UserOutletAccess, User
from auth import require_role, log_audit
from request_context import get_current_context, DEFAULT_TENANT_ID

bp = Blueprint("roles", __name__, url_prefix="/api/admin/roles")


@bp.get("")
@require_role("owner")
def list_roles():
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID

    with get_db() as session:
        roles = session.execute(
            select(Role)
            .options(joinedload(Role.permissions).joinedload(RolePermission.permission))
            .filter_by(tenant_id=tenant_id)
        ).unique().scalars().all()

        return jsonify({
            "success": True,
            "data": [r.to_dict() for r in roles]
        })


@bp.post("")
@require_role("owner")
def create_role():
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    name = body.get("name")
    if not name:
        return jsonify({"success": False, "message": "Role name is required"}), 400
    
    permission_codes = body.get("permissions", [])

    with get_db() as session:
        new_role = Role(
            tenant_id=tenant_id,
            name=name,
            description=body.get("description", ""),
            is_system=False
        )
        session.add(new_role)
        session.flush()

        if permission_codes:
            perms = session.execute(
                select(Permission).filter(Permission.code.in_(permission_codes))
            ).scalars().all()
            for p in perms:
                session.add(RolePermission(role_id=new_role.id, permission_id=p.id))

        log_audit(session, "role.create", "role", str(new_role.id), {"name": name, "permissions": permission_codes})
        session.commit()

        return jsonify({
            "success": True,
            "message": "Role created successfully",
            "data": new_role.to_dict()
        }), 201


@bp.get("/permissions")
@require_role("owner")
def list_permissions():
    with get_db() as session:
        perms = session.execute(select(Permission)).scalars().all()
        return jsonify({
            "success": True,
            "data": [p.to_dict() for p in perms]
        })


@bp.post("/assign")
@require_role("owner")
def assign_role():
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    body = request.get_json(force=True) or {}

    user_id_raw = body.get("user_id")
    outlet_id_raw = body.get("outlet_id")
    role_id_raw = body.get("role_id")

    if not user_id_raw or not outlet_id_raw or not role_id_raw:
        return jsonify({"success": False, "message": "user_id, outlet_id, and role_id are required"}), 400

    try:
        user_id = uuid.UUID(user_id_raw)
        outlet_id = uuid.UUID(outlet_id_raw)
        role_id = uuid.UUID(role_id_raw)
    except ValueError:
        return jsonify({"success": False, "message": "Invalid UUID format"}), 400

    with get_db() as session:
        user = session.execute(select(User).filter_by(id=user_id, tenant_id=tenant_id)).scalar_one_or_none()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        # Upsert user outlet access
        access = session.execute(
            select(UserOutletAccess)
            .filter_by(user_id=user_id, outlet_id=outlet_id, tenant_id=tenant_id)
        ).scalar_one_or_none()

        if access:
            access.role_id = role_id
        else:
            access = UserOutletAccess(
                tenant_id=tenant_id,
                user_id=user_id,
                outlet_id=outlet_id,
                role_id=role_id
            )
            session.add(access)

        log_audit(session, "role.assign", "user", str(user_id), {"outlet_id": str(outlet_id), "role_id": str(role_id)})
        session.commit()

        return jsonify({"success": True, "message": "Role assigned successfully"})
