import pytest
import uuid
from flask_jwt_extended import create_access_token
from models import User, Tenant, RestaurantGroup, Brand, Outlet, WhiteLabelConfig
from utils.crypto import hash_password

def get_auth_headers(user_id):
    access_token = create_access_token(identity=str(user_id))
    return {"Authorization": f"Bearer {access_token}"}

def test_organization_settings_get_and_put(client, app):
    import db
    with app.app_context():
        with db.get_db() as session:
            tenant = Tenant(id=uuid.uuid4(), name="Org Test Tenant", subdomain=f"org-{uuid.uuid4()}")
            session.add(tenant)
            session.flush()

            group = RestaurantGroup(id=uuid.uuid4(), tenant_id=tenant.id, name="Org Group")
            brand = Brand(id=uuid.uuid4(), tenant_id=tenant.id, group_id=group.id, name="Org Brand")
            outlet = Outlet(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                brand_id=brand.id,
                name="Initial Outlet Name",
                code=f"O-{uuid.uuid4().hex[:4]}",
                address="123 Test St",
                phone="9999999999",
                gstin="36AAAAA0000A1Z5",
                fssai_lic="10000000000000",
            )
            session.add_all([group, brand, outlet])
            session.flush()

            owner = User(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                email=f"org_owner_{uuid.uuid4()}@example.com",
                phone=f"{uuid.uuid4().int % 10000000000:010d}",
                role="owner",
                password_hash="hash",
            )
            session.add(owner)
            session.commit()

            owner_id = owner.id
            tenant_id = tenant.id
            outlet_id = outlet.id
            headers = get_auth_headers(owner_id)

    headers["X-Tenant-Id"] = str(tenant_id)
    headers["X-Outlet-Id"] = str(outlet_id)

    # 1. GET Organization Settings
    response = client.get("/api/v1/enterprise/organization", headers=headers)
    assert response.status_code == 200
    data = response.get_json()
    assert data["outlet"]["id"] == str(outlet_id)
    assert data["outlet"]["name"] == "Initial Outlet Name"

    # 2. PUT Update Organization Settings (with CSRF token)
    csrf_res = client.get("/api/csrf-token")
    csrf_token = csrf_res.get_json()["data"]["csrfToken"]
    headers["X-CSRF-Token"] = csrf_token

    update_payload = {
        "name": "Updated Outlet Name",
        "address": "456 New Address",
        "phone": "8888888888",
        "gstin": "36BBBBB1111B2Z6",
        "fssai_lic": "20000000000000",
        "app_title": "Custom Restaurant OS",
        "primary_color": "#FF5733",
        "receipt_header": "Welcome to Updated Outlet",
        "receipt_footer": "Thank you for visiting!",
    }
    put_response = client.put("/api/v1/enterprise/organization", json=update_payload, headers=headers)
    assert put_response.status_code == 200
    assert put_response.get_json()["status"] == "updated"

    # 3. Verify GET returns updated data
    get_again = client.get("/api/v1/enterprise/organization", headers=headers)
    assert get_again.status_code == 200
    updated_data = get_again.get_json()
    assert updated_data["outlet"]["name"] == "Updated Outlet Name"
    assert updated_data["outlet"]["address"] == "456 New Address"
    assert updated_data["branding"]["app_title"] == "Custom Restaurant OS"
    assert updated_data["branding"]["receipt_header"] == "Welcome to Updated Outlet"
