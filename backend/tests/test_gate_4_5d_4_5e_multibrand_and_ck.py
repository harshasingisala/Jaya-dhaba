import pytest
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from flask_jwt_extended import create_access_token
from tests.conftest import csrf_headers
from models import Tenant, Outlet, User, Brand, Order, RawMaterial, CentralKitchenFacility, CentralKitchenBatch, StockBatch
from utils.crypto import hash_password
from db import get_db

@pytest.fixture
def setup_4_5d_4_5e_data(app):
    with app.app_context():
        with get_db() as session:
            # Tenant 1: Multi-Brand & CK Operator
            t1 = Tenant(name="Cloud Kitchen Conglomerate", subdomain="cloud_kitchen_corp")
            session.add(t1)
            session.flush()

            ck_outlet = Outlet(tenant_id=t1.id, name="Central Base Kitchen", code="CK1")
            branch_outlet = Outlet(tenant_id=t1.id, name="Downtown Express Pod", code="POD1")
            session.add_all([ck_outlet, branch_outlet])
            session.flush()

            u1 = User(
                tenant_id=t1.id,
                outlet_id=ck_outlet.id,
                email="director@cloudkitchen.com",
                password_hash=hash_password("adminpw"),
                role="owner",
            )
            session.add(u1)

            # Tenant 2: Isolated Rival Tenant
            t2 = Tenant(name="Rival Kitchens", subdomain="rival_corp")
            session.add(t2)
            session.flush()

            rival_outlet = Outlet(tenant_id=t2.id, name="Rival Outlet", code="RIV1")
            session.add(rival_outlet)
            session.flush()

            u2 = User(
                tenant_id=t2.id,
                outlet_id=rival_outlet.id,
                email="director@rival.com",
                password_hash=hash_password("adminpw"),
                role="owner",
            )
            session.add(u2)

            # Raw material for CK transfers
            mat = RawMaterial(
                id=uuid.uuid4(),
                tenant_id=t1.id,
                outlet_id=ck_outlet.id,
                name="Prepared Biryani Masala",
                sku="SPICE-BIR-01",
                unit="kg",
                cost_per_unit=Decimal("250.00"),
                is_active=True,
            )
            session.add(mat)

            batch = StockBatch(
                id=uuid.uuid4(),
                tenant_id=t1.id,
                outlet_id=ck_outlet.id,
                raw_material_id=mat.id,
                batch_number="BATCH-MASALA-01",
                received_quantity=Decimal("100.000"),
                remaining_quantity=Decimal("100.000"),
                unit="kg",
                unit_cost=Decimal("250.00"),
                received_at=datetime.now(timezone.utc),
                expiry_date=datetime.now(timezone.utc) + timedelta(days=30),
                status="ACTIVE",
            )
            session.add(batch)

            session.commit()

            return {
                "t1_id": str(t1.id),
                "ck_outlet_id": str(ck_outlet.id),
                "branch_outlet_id": str(branch_outlet.id),
                "u1_id": str(u1.id),
                "t2_id": str(t2.id),
                "rival_outlet_id": str(rival_outlet.id),
                "u2_id": str(u2.id),
                "material_id": str(mat.id),
            }


def test_virtual_brand_lifecycle_and_tenant_isolation(client, setup_4_5d_4_5e_data, app):
    """Phase 4.5D: Tests virtual brand creation, listing, performance, and tenant isolation."""
    data = setup_4_5d_4_5e_data

    with app.app_context():
        token_t1 = create_access_token(identity=data["u1_id"], additional_claims={"jti": str(uuid.uuid4())})
        token_t2 = create_access_token(identity=data["u2_id"], additional_claims={"jti": str(uuid.uuid4())})

    headers_t1 = {
        "Authorization": f"Bearer {token_t1}",
        "X-Tenant-Id": data["t1_id"],
        "X-Outlet-Id": data["ck_outlet_id"],
    }
    headers_t1.update(csrf_headers(client))

    # 1. Create a virtual brand for Tenant 1
    create_payload = {
        "name": "Dum Safar Biryani",
        "code": "DSB",
        "cuisine_type": "Hyderabadi / Awadhi Dum",
        "packaging_guidelines": "Handi sealed with tamper-proof tape #7",
    }
    res = client.post("/api/v1/enterprise/brands", json=create_payload, headers=headers_t1)
    assert res.status_code == 201
    created_brand = res.json["brand"]
    brand_id = created_brand["id"]
    assert created_brand["name"] == "Dum Safar Biryani"
    assert created_brand["code"] == "DSB"

    # 2. List brands for Tenant 1
    res = client.get("/api/v1/enterprise/brands", headers=headers_t1)
    assert res.status_code == 200
    brands_t1 = res.json["brands"]
    assert any(b["id"] == brand_id for b in brands_t1)

    # 3. Verify Tenant 2 cannot see Tenant 1's brand
    headers_t2 = {
        "Authorization": f"Bearer {token_t2}",
        "X-Tenant-Id": data["t2_id"],
        "X-Outlet-Id": data["rival_outlet_id"],
    }
    headers_t2.update(csrf_headers(client))

    res_t2 = client.get("/api/v1/enterprise/brands", headers=headers_t2)
    assert res_t2.status_code == 200
    assert not any(b["id"] == brand_id for b in res_t2.json["brands"])

    # 4. Get brand performance metrics
    perf_res = client.get(f"/api/v1/enterprise/brands/{brand_id}/performance", headers=headers_t1)
    assert perf_res.status_code == 200
    perf_data = perf_res.json
    assert perf_data["brand"]["name"] == "Dum Safar Biryani"
    assert "metrics" in perf_data
    assert "gross_sales" in perf_data["metrics"]


def test_central_kitchen_facility_and_batches(client, setup_4_5d_4_5e_data, app):
    """Phase 4.5E: Tests CK facility registration and production batch planning."""
    data = setup_4_5d_4_5e_data

    with app.app_context():
        token_t1 = create_access_token(identity=data["u1_id"], additional_claims={"jti": str(uuid.uuid4())})

    headers_t1 = {
        "Authorization": f"Bearer {token_t1}",
        "X-Tenant-Id": data["t1_id"],
        "X-Outlet-Id": data["ck_outlet_id"],
    }
    headers_t1.update(csrf_headers(client))

    # 1. Register Central Kitchen Facility
    fac_payload = {
        "outlet_id": data["ck_outlet_id"],
        "facility_name": "Mega CK Hub Alpha",
        "capacity_kg_per_day": 2500.0,
    }
    res = client.post("/api/v1/central-kitchen/facilities", json=fac_payload, headers=headers_t1)
    assert res.status_code == 201
    assert res.json["status"] == "registered"

    # 2. List CK Facilities
    res = client.get("/api/v1/central-kitchen/facilities", headers=headers_t1)
    assert res.status_code == 200
    assert len(res.json["facilities"]) >= 1

    # 3. Create CK Batch
    batch_payload = {
        "outlet_id": data["ck_outlet_id"],
        "product_name": "Dum Biryani Spice Master Gravy",
        "produced_quantity": "120.000",
        "unit": "kg",
        "unit_cost": "180.00",
        "shelf_life_days": 5,
    }
    res = client.post("/api/v1/central-kitchen/batches", json=batch_payload, headers=headers_t1)
    assert res.status_code == 201
    batch = res.json["batch"]
    assert batch["product_name"] == "Dum Biryani Spice Master Gravy"
    assert float(batch["produced_quantity"]) == 120.0

    # 4. List CK Batches
    res = client.get(f"/api/v1/central-kitchen/batches?outlet_id={data['ck_outlet_id']}", headers=headers_t1)
    assert res.status_code == 200
    assert len(res.json["batches"]) >= 1


def test_inter_outlet_transfer_lifecycle(client, setup_4_5d_4_5e_data, app):
    """Phase 4.5E: Tests complete indent transfer lifecycle: Request -> Approve -> Dispatch -> Receive."""
    data = setup_4_5d_4_5e_data

    with app.app_context():
        token_t1 = create_access_token(identity=data["u1_id"], additional_claims={"jti": str(uuid.uuid4())})

    headers_t1 = {
        "Authorization": f"Bearer {token_t1}",
        "X-Tenant-Id": data["t1_id"],
        "X-Outlet-Id": data["ck_outlet_id"],
    }
    headers_t1.update(csrf_headers(client))

    # 1. Create stock transfer request / indent
    transfer_payload = {
        "source_outlet_id": data["ck_outlet_id"],
        "destination_outlet_id": data["branch_outlet_id"],
        "notes": "Weekend preparation restock for downtown pod",
        "items": [
            {
                "material_id": data["material_id"],
                "quantity": 25.0,
                "unit": "kg",
                "unit_cost": "250.00",
            }
        ],
    }
    res = client.post("/api/v1/central-kitchen/transfers", json=transfer_payload, headers=headers_t1)
    assert res.status_code == 201
    transfer = res.json["transfer"]
    transfer_id = transfer["id"]
    assert transfer["status"] == "requested"
    assert len(transfer["items"]) == 1

    # 2. List transfers
    res = client.get("/api/v1/central-kitchen/transfers", headers=headers_t1)
    assert res.status_code == 200
    assert any(t["id"] == transfer_id for t in res.json["transfers"])

    # 3. Approve transfer
    res = client.post(f"/api/v1/central-kitchen/transfers/{transfer_id}/approve", headers=headers_t1)
    assert res.status_code == 200
    assert res.json["transfer"]["status"] == "approved"

    # 4. Dispatch transfer
    res = client.post(f"/api/v1/central-kitchen/transfers/{transfer_id}/dispatch", json={}, headers=headers_t1)
    assert res.status_code == 200
    assert res.json["transfer"]["status"] == "dispatched"

    # 5. Receive transfer at destination
    receive_payload = {
        "items": [
            {
                "raw_material_id": data["material_id"],
                "received_qty": 24.5,  # 0.5 kg transit discrepancy
            }
        ]
    }
    res = client.post(f"/api/v1/central-kitchen/transfers/{transfer_id}/receive", json=receive_payload, headers=headers_t1)
    assert res.status_code == 200
    received_transfer = res.json["transfer"]
    assert received_transfer["status"] == "received"
    assert received_transfer["items"][0]["received_qty"] == 24.5
    assert received_transfer["items"][0]["discrepancy_qty"] == 0.5
