import pytest
import uuid
from tests.conftest import csrf_headers
from models import EmployeeProfile, User, Tenant, Outlet, UserOutletAccess, Role, Order
from utils.crypto import hash_password
from flask_jwt_extended import create_access_token

from db import get_db

@pytest.fixture
def setup_4_5b_data(app):
    with app.app_context():
        with get_db() as session:
            tenant = Tenant(name="Test Tenant", subdomain="test_tenant")
            session.add(tenant)
            session.flush()
        
            outlet1 = Outlet(tenant_id=tenant.id, name="Outlet 1", code="O1")
            outlet2 = Outlet(tenant_id=tenant.id, name="Outlet 2", code="O2")
            session.add_all([outlet1, outlet2])
            session.flush()
        
            role_cashier = Role(tenant_id=tenant.id, name="Cashier")
            role_waiter = Role(tenant_id=tenant.id, name="Waiter")
            session.add_all([role_cashier, role_waiter])
            session.flush()
        
            user = User(tenant_id=tenant.id, outlet_id=outlet1.id, email="staff1@test.com", password_hash=hash_password("password"), role="staff")
            session.add(user)
            session.flush()
        
            access1 = UserOutletAccess(tenant_id=tenant.id, user_id=user.id, outlet_id=outlet1.id, role_id=role_cashier.id)
            access2 = UserOutletAccess(tenant_id=tenant.id, user_id=user.id, outlet_id=outlet2.id, role_id=role_waiter.id)
            session.add_all([access1, access2])
        
            employee = EmployeeProfile(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                user_id=user.id,
                employee_code="E001",
                full_name="Staff One",
                role_title="Cashier",
                pos_access_pin_hash=hash_password("1234"),
                status="active"
            )
            session.add(employee)
            
            inactive_employee = EmployeeProfile(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                employee_code="E002",
                full_name="Staff Two",
                role_title="Waiter",
                pos_access_pin_hash=hash_password("5678"),
                status="inactive"
            )
            session.add(inactive_employee)
            session.commit()
        
            return {
                "tenant_id": str(tenant.id),
                "outlet1_id": str(outlet1.id),
                "outlet2_id": str(outlet2.id),
                "user_id": str(user.id),
            }

def test_pin_auth_success(client, setup_4_5b_data, app):
    data = setup_4_5b_data
    
    with app.app_context():
        device_token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {device_token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"]
    }
    headers.update(csrf_headers(client))
    
    resp = client.post("/api/pos/auth/pin", json={
        "employee_code": "E001",
        "pin": "1234"
    }, headers=headers)
    
    assert resp.status_code == 200
    assert "staff_token" in resp.get_json()
    assert resp.get_json()["staff"]["name"] == "Staff One"

def test_pin_auth_invalid_pin(client, setup_4_5b_data, app):
    data = setup_4_5b_data
    
    with app.app_context():
        device_token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {device_token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"]
    }
    headers.update(csrf_headers(client))
    
    resp = client.post("/api/pos/auth/pin", json={
        "employee_code": "E001",
        "pin": "wrong"
    }, headers=headers)
    
    assert resp.status_code == 401
    assert "Invalid PIN" in resp.get_json()["message"]

def test_pin_auth_inactive_employee(client, setup_4_5b_data, app):
    data = setup_4_5b_data
    
    with app.app_context():
        device_token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {device_token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"]
    }
    headers.update(csrf_headers(client))
    
    resp = client.post("/api/pos/auth/pin", json={
        "employee_code": "E002",
        "pin": "5678"
    }, headers=headers)
    
    assert resp.status_code == 401
    assert "Invalid PIN or inactive employee" in resp.get_json()["message"]

def test_cross_outlet_rejection(client, setup_4_5b_data, app):
    data = setup_4_5b_data
    with app.app_context():
        with get_db() as session:
            # Employee has access to Outlet 1 and Outlet 2. Let's create Outlet 3 and try.
            outlet3 = Outlet(tenant_id=uuid.UUID(data["tenant_id"]), name="Outlet 3", code="O3")
            session.add(outlet3)
            session.commit()
            outlet3_id = str(outlet3.id)
    
    with app.app_context():
        device_token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {device_token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": outlet3_id
    }
    headers.update(csrf_headers(client))
    
    resp = client.post("/api/pos/auth/pin", json={
        "employee_code": "E001",
        "pin": "1234"
    }, headers=headers)
    
    assert resp.status_code == 403
    assert "Forbidden: User" in resp.get_json()["message"]

def test_order_attribution(client, setup_4_5b_data, app):
    from models import MenuCategory, MenuItem
    data = setup_4_5b_data
    tenant_id = data["tenant_id"]
    outlet_id = data["outlet1_id"]
    
    with app.app_context():
        with get_db() as session:
            cat = MenuCategory(tenant_id=uuid.UUID(data["tenant_id"]), outlet_id=uuid.UUID(data["outlet1_id"]), name="Mains 4_5b")
            session.add(cat)
            session.flush()
            item = MenuItem(tenant_id=uuid.UUID(data["tenant_id"]), outlet_id=uuid.UUID(data["outlet1_id"]), category_id=cat.id, name="Burger", price=100)
            session.add(item)
            session.commit()
            item_id = str(item.id)
    
    with app.app_context():
        device_token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {device_token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"]
    }
    headers.update(csrf_headers(client))
    
    # First get staff token
    resp = client.post("/api/pos/auth/pin", json={
        "employee_code": "E001",
        "pin": "1234"
    }, headers=headers)
    staff_token = resp.get_json()["staff_token"]
    
    # Then create order using staff token
    headers["X-Staff-Token"] = staff_token
    
    resp2 = client.post("/api/pos/orders", json={
        "items": [{"menu_item_id": item_id, "qty": 1}],
        "payment_method": "unpaid",
        "channel": "dine_in",
        "cashier_id": "forged_uuid_here", # Should be ignored
        "waiter_id": "forged_uuid_here" # Should be ignored
    }, headers=headers)
    
    assert resp2.status_code == 201, resp2.get_json()
    order_id = resp2.get_json()["order"]["id"]
    
    # Verify in DB
    with app.app_context():
        from request_context import system_context
        with system_context():
            with get_db() as session:
                order = session.get(Order, uuid.UUID(order_id))
                assert str(order.waiter_id) == data["user_id"]
                assert str(order.cashier_id) == data["user_id"]
                assert order.waiter_name == "Staff One"
                assert order.cashier_name == "Staff One"

def test_rate_limiting_pin(client, setup_4_5b_data, app):
    data = setup_4_5b_data
    
    # Enable rate limiting for this test
    original_testing = app.config.get("TESTING")
    app.config["TESTING"] = False
    
    try:
        with app.app_context():
            device_token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
        headers = {
            "Authorization": f"Bearer {device_token}",
            "X-Tenant-Id": data["tenant_id"],
            "X-Outlet-Id": data["outlet1_id"]
        }
        headers.update(csrf_headers(client))
        
        for _ in range(5):
            client.post("/api/pos/auth/pin", json={
                "employee_code": "E001",
                "pin": "wrong"
            }, headers=headers)
            
        resp = client.post("/api/pos/auth/pin", json={
            "employee_code": "E001",
            "pin": "1234"
        }, headers=headers)
        
        assert resp.status_code == 429 # Rate limited
    finally:
        app.config["TESTING"] = original_testing
