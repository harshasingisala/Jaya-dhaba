import pytest
import uuid
from flask import json, request
from db import get_db
from models import User, Role, Permission, RolePermission, UserOutletAccess, Outlet, Tenant, RestaurantGroup, Brand
from sqlalchemy.exc import IntegrityError
from flask_jwt_extended import create_access_token

def get_auth_headers(user_id, app):
    with app.app_context():
        access_token = create_access_token(identity=str(user_id))
        return {"Authorization": f"Bearer {access_token}"}

@pytest.fixture
def auth_test_app(app):
    # Setup dummy routes for testing permissions
    with app.app_context():
        from auth import require_permission, require_min_role
        
        @app.route('/api/test_mgr', methods=['GET'])
        @require_permission("MGR.TEST")
        def test_mgr():
            return {"success": True}

        @app.route('/api/test_cashier', methods=['GET'])
        @require_permission("CASHIER.TEST")
        def test_cashier():
            return {"success": True}
            
        @app.route('/api/test_legacy', methods=['GET'])
        @require_min_role("manager")
        def test_legacy():
            return {"success": True}

    return app

def _setup_test_data(session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", subdomain=f"test-{uuid.uuid4()}")
    session.add(tenant)
    session.flush()

    group = RestaurantGroup(id=uuid.uuid4(), tenant_id=tenant.id, name="Test Group")
    brand = Brand(id=uuid.uuid4(), tenant_id=tenant.id, group_id=group.id, name="Test Brand")
    outlet1 = Outlet(id=uuid.uuid4(), tenant_id=tenant.id, brand_id=brand.id, name="Outlet 1", code=f"O1-{uuid.uuid4().hex[:4]}")
    outlet2 = Outlet(id=uuid.uuid4(), tenant_id=tenant.id, brand_id=brand.id, name="Outlet 2", code=f"O2-{uuid.uuid4().hex[:4]}")
    session.add_all([group, brand, outlet1, outlet2])
    session.flush()
    
    user = User(
        id=uuid.uuid4(), tenant_id=tenant.id, outlet_id=outlet1.id,
        email=f"user_{uuid.uuid4()}@example.com", phone=f"{uuid.uuid4().int % 10000000000:010d}", role="manager",
        password_hash="hash"
    )
    session.add(user)
    session.flush()
    return tenant, outlet1, outlet2, user

def test_multi_outlet_role_resolution(client, auth_test_app):
    with auth_test_app.app_context():
        with get_db() as session:
            tenant, outlet1, outlet2, user = _setup_test_data(session)
            
            perm_mgr = Permission(code="MGR.TEST", description="Mgr")
            perm_cashier = Permission(code="CASHIER.TEST", description="Cashier")
            session.add_all([perm_mgr, perm_cashier])
            session.flush()
            
            role_mgr = Role(name="manager", tenant_id=tenant.id)
            role_cashier = Role(name="staff", tenant_id=tenant.id)
            session.add_all([role_mgr, role_cashier])
            session.flush()
            
            session.add(RolePermission(role_id=role_mgr.id, permission_id=perm_mgr.id))
            session.add(RolePermission(role_id=role_cashier.id, permission_id=perm_cashier.id))
            session.flush()
            
            user.role_id = role_mgr.id
            
            # Add access for Outlet 2 as Cashier ("staff")
            access = UserOutletAccess(
                tenant_id=tenant.id,
                user_id=user.id,
                outlet_id=outlet2.id,
                role_id=role_cashier.id
            )
            session.add(access)
            session.commit()
            
            outlet1_id = str(outlet1.id)
            outlet2_id = str(outlet2.id)
            user_id = user.id

    # For testing, we use the test client with auth headers directly
    # `get_auth_headers` generates a valid JWT token for the user_id in test environment
    
    headers_o1 = get_auth_headers(user_id, auth_test_app)
    headers_o1["X-Outlet-Id"] = outlet1_id
    
    headers_o2 = get_auth_headers(user_id, auth_test_app)
    headers_o2["X-Outlet-Id"] = outlet2_id
    
    # 1. Outlet 1 -> Base Role (Manager) -> MGR.TEST allowed, CASHIER.TEST denied
    res1 = client.get("/api/test_mgr", headers=headers_o1)
    assert res1.status_code == 200
    
    res2 = client.get("/api/test_cashier", headers=headers_o1)
    assert res2.status_code == 403
    
    # 2. Outlet 2 -> Override Role (Cashier) -> CASHIER.TEST allowed, MGR.TEST denied
    res3 = client.get("/api/test_cashier", headers=headers_o2)
    assert res3.status_code == 200
    
    res4 = client.get("/api/test_mgr", headers=headers_o2)
    assert res4.status_code == 403
    
    # 3. Legacy endpoint should still work based on effective role
    res5 = client.get("/api/test_legacy", headers=headers_o1)
    assert res5.status_code == 200 # Manager in Outlet 1
    
    # In Outlet 2, user is Cashier (lower than manager) -> should be forbidden!
    res6 = client.get("/api/test_legacy", headers=headers_o2)
    assert res6.status_code == 403

def test_permission_invalidation(client, auth_test_app):
    with auth_test_app.app_context():
        with get_db() as session:
            tenant, outlet1, outlet2, user = _setup_test_data(session)
            
            perm = Permission(code="MGR.TEST", description="Mgr")
            session.add(perm)
            session.flush()
            
            role = Role(name="DynamicRole", tenant_id=tenant.id)
            session.add(role)
            session.flush()
            
            rp = RolePermission(role_id=role.id, permission_id=perm.id)
            session.add(rp)
            session.flush()
            
            user.role_id = role.id
            session.commit()
            
            rp_id = rp.id
            user_id = user.id

    headers = get_auth_headers(user_id, auth_test_app)
    
    # Step 1: Has permission -> 200
    res = client.get("/api/test_mgr", headers=headers)
    assert res.status_code == 200
    
    # Step 2: Remove permission from role
    with auth_test_app.app_context():
        with get_db() as session:
            session.query(RolePermission).filter_by(id=rp_id).delete()
            session.commit()
            
    # Step 3: Same token, but backend resolves dynamically per request -> 403
    res2 = client.get("/api/test_mgr", headers=headers)
    assert res2.status_code == 403

def test_database_invariants_duplicate_outlet(auth_test_app):
    with auth_test_app.app_context():
        with get_db() as session:
            tenant, outlet1, outlet2, user = _setup_test_data(session)
            
            access1 = UserOutletAccess(
                tenant_id=tenant.id,
                user_id=user.id,
                outlet_id=outlet1.id
            )
            session.add(access1)
            session.commit()
            
            access2 = UserOutletAccess(
                tenant_id=tenant.id,
                user_id=user.id,
                outlet_id=outlet1.id
            )
            session.add(access2)
            with pytest.raises(IntegrityError):
                session.commit()
