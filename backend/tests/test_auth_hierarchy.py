import pytest
import uuid
from flask_jwt_extended import create_access_token
from models import User, Tenant, RestaurantGroup, Brand, Outlet
from utils.crypto import hash_password

def get_auth_headers(user_id):
    access_token = create_access_token(identity=str(user_id))
    return {"Authorization": f"Bearer {access_token}"}

def test_hierarchy_unauthenticated_rejected(client):
    response = client.get("/api/auth/hierarchy")
    assert response.status_code == 401

def test_hierarchy_malformed_auth(client):
    response = client.get("/api/auth/hierarchy", headers={"Authorization": "Bearer invalid_token"})
    assert response.status_code == 401

def test_hierarchy_tenant_isolation(client, app):
    import db
    with app.app_context():
        with db.get_db() as db_session:
            # Setup two tenants and two users
            tenant1 = Tenant(id=uuid.uuid4(), name="Tenant 1", subdomain=f"t1-{uuid.uuid4()}")
            tenant2 = Tenant(id=uuid.uuid4(), name="Tenant 2", subdomain=f"t2-{uuid.uuid4()}")
            db_session.add_all([tenant1, tenant2])
            db_session.flush()

            group1 = RestaurantGroup(id=uuid.uuid4(), tenant_id=tenant1.id, name="Group 1")
            brand1 = Brand(id=uuid.uuid4(), tenant_id=tenant1.id, group_id=group1.id, name="Brand 1")
            outlet1 = Outlet(id=uuid.uuid4(), tenant_id=tenant1.id, brand_id=brand1.id, name="Outlet 1", code=f"O1-{uuid.uuid4().hex[:4]}")
            
            group2 = RestaurantGroup(id=uuid.uuid4(), tenant_id=tenant2.id, name="Group 2")
            brand2 = Brand(id=uuid.uuid4(), tenant_id=tenant2.id, group_id=group2.id, name="Brand 2")
            outlet2 = Outlet(id=uuid.uuid4(), tenant_id=tenant2.id, brand_id=brand2.id, name="Outlet 2", code=f"O2-{uuid.uuid4().hex[:4]}")
            
            db_session.add_all([group1, brand1, outlet1, group2, brand2, outlet2])
            db_session.flush()

            user1 = User(
                id=uuid.uuid4(), tenant_id=tenant1.id, outlet_id=outlet1.id,
                email=f"user1_{uuid.uuid4()}@example.com", phone=f"{uuid.uuid4().int % 10000000000:010d}", role="owner",
                password_hash="hash"
            )
            user2 = User(
                id=uuid.uuid4(), tenant_id=tenant2.id, outlet_id=outlet2.id,
                email=f"user2_{uuid.uuid4()}@example.com", phone=f"{uuid.uuid4().int % 10000000000:010d}", role="owner",
                password_hash="hash"
            )
            db_session.add_all([user1, user2])
            db_session.commit()

            u1_id = user1.id
            u2_id = user2.id
            t1_id = tenant1.id
            t2_id = tenant2.id
            g1_id = group1.id
            g2_id = group2.id

        # User 1 should only see Tenant 1 hierarchy
        headers = get_auth_headers(u1_id)
        response = client.get("/api/auth/hierarchy", headers=headers)
        assert response.status_code == 200
        data = response.get_json()["data"]
        assert data["tenant"]["id"] == str(t1_id)
        assert len(data["tenant"]["groups"]) == 1
        assert data["tenant"]["groups"][0]["id"] == str(g1_id)
        assert str(g2_id) not in str(data)
        assert str(t2_id) not in str(data)

        # User 2 should only see Tenant 2 hierarchy
        headers2 = get_auth_headers(u2_id)
        response2 = client.get("/api/auth/hierarchy", headers=headers2)
        assert response2.status_code == 200
        data2 = response2.get_json()["data"]
        assert data2["tenant"]["id"] == str(t2_id)
        assert str(t1_id) not in str(data2)

def test_hierarchy_outlet_isolation_by_role(client, app):
    import db
    with app.app_context():
        with db.get_db() as db_session:
            tenant = Tenant(id=uuid.uuid4(), name="Role Tenant", subdomain=f"r-{uuid.uuid4()}")
            db_session.add(tenant)
            db_session.flush()

            group = RestaurantGroup(id=uuid.uuid4(), tenant_id=tenant.id, name="Role Group")
            brand = Brand(id=uuid.uuid4(), tenant_id=tenant.id, group_id=group.id, name="Role Brand")
            outlet_a = Outlet(id=uuid.uuid4(), tenant_id=tenant.id, brand_id=brand.id, name="Outlet A", code=f"OA-{uuid.uuid4().hex[:4]}")
            outlet_b = Outlet(id=uuid.uuid4(), tenant_id=tenant.id, brand_id=brand.id, name="Outlet B", code=f"OB-{uuid.uuid4().hex[:4]}")
            db_session.add_all([group, brand, outlet_a, outlet_b])
            db_session.flush()

            # Admin sees all outlets in tenant
            admin_user = User(
                id=uuid.uuid4(), tenant_id=tenant.id, outlet_id=outlet_a.id,
                email=f"admin_{uuid.uuid4()}@example.com", phone=f"{uuid.uuid4().int % 10000000000:010d}", role="owner",
                password_hash="hash"
            )
            staff_user = User(
                id=uuid.uuid4(), tenant_id=tenant.id, outlet_id=outlet_a.id,
                email=f"staff_{uuid.uuid4()}@example.com", phone=f"{uuid.uuid4().int % 10000000000:010d}", role="staff",
                password_hash="hash"
            )
            db_session.add_all([admin_user, staff_user])
            db_session.commit()

            au_id = admin_user.id
            su_id = staff_user.id
            oa_id = outlet_a.id
            ob_id = outlet_b.id

        # Admin test
        response_admin = client.get("/api/auth/hierarchy", headers=get_auth_headers(au_id))
        assert response_admin.status_code == 200
        admin_data = response_admin.get_json()["data"]
        outlets = admin_data["tenant"]["groups"][0]["brands"][0]["outlets"]
        assert len(outlets) == 2
        outlet_ids = [o["id"] for o in outlets]
        assert str(oa_id) in outlet_ids
        assert str(ob_id) in outlet_ids

        # Staff test
        response_staff = client.get("/api/auth/hierarchy", headers=get_auth_headers(su_id))
        assert response_staff.status_code == 200
        staff_data = response_staff.get_json()["data"]
        staff_outlets = staff_data["tenant"]["groups"][0]["brands"][0]["outlets"]
        assert len(staff_outlets) == 1
        assert staff_outlets[0]["id"] == str(oa_id)
        assert str(ob_id) not in str(staff_outlets)

def test_hierarchy_no_sensitive_leakage(client, app):
    import db
    with app.app_context():
        with db.get_db() as db_session:
            tenant = Tenant(id=uuid.uuid4(), name="Leak Test", subdomain=f"l-{uuid.uuid4()}")
            db_session.add(tenant)
            db_session.flush()
            
            group = RestaurantGroup(id=uuid.uuid4(), tenant_id=tenant.id, name="Leak Group")
            brand = Brand(id=uuid.uuid4(), tenant_id=tenant.id, group_id=group.id, name="Leak Brand")
            outlet = Outlet(id=uuid.uuid4(), tenant_id=tenant.id, brand_id=brand.id, name="Leak Outlet", code=f"LO-{uuid.uuid4().hex[:4]}")
            db_session.add_all([group, brand, outlet])
            db_session.flush()

            user = User(
                id=uuid.uuid4(), tenant_id=tenant.id, outlet_id=outlet.id,
                email=f"leak_{uuid.uuid4()}@example.com", phone=f"{uuid.uuid4().int % 10000000000:010d}", role="owner",
                password_hash="SECRET_HASH_DO_NOT_LEAK"
            )
            db_session.add(user)
            db_session.commit()
            u_id = user.id

        response = client.get("/api/auth/hierarchy", headers=get_auth_headers(u_id))
        data_str = str(response.get_json())
        assert "SECRET_HASH" not in data_str
        assert "password" not in data_str
