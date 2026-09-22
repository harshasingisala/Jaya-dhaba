import pytest
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from flask_jwt_extended import create_access_token
from tests.conftest import csrf_headers
from models import Tenant, Outlet, User, Order, FranchiseAgreement, FranchiseRoyaltyLedger, FraudIncident
from utils.crypto import hash_password
from db import get_db

@pytest.fixture
def setup_4_5c_data(app):
    with app.app_context():
        with get_db() as session:
            tenant = Tenant(name="Enterprise HQ", subdomain="enterprise_hq")
            session.add(tenant)
            session.flush()

            outlet1 = Outlet(tenant_id=tenant.id, name="Downtown Express", code="DT1")
            outlet2 = Outlet(tenant_id=tenant.id, name="Uptown Bistro", code="UP1")
            session.add_all([outlet1, outlet2])
            session.flush()

            user = User(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                email="director@enterprise.com",
                password_hash=hash_password("adminpw"),
                role="owner"
            )
            session.add(user)
            session.flush()

            # Add settled orders for financial P&L
            now = datetime.now(timezone.utc)
            order1 = Order(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                status="settled",
                subtotal=50000, # ₹500
                tax=2500,
                total=52500, # ₹525
                created_at=now,
            )
            order2 = Order(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                outlet_id=outlet2.id,
                status="paid",
                subtotal=80000, # ₹800
                tax=4000,
                total=84000, # ₹840
                created_at=now,
            )
            session.add_all([order1, order2])

            # Add sample fraud incident for alerts
            incident = FraudIncident(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                incident_type="void_spike",
                risk_score=85,
                details={"reason": "Excessive voids after midnight"},
                is_resolved=False,
                created_at=now,
            )
            session.add(incident)
            session.commit()

            return {
                "tenant_id": str(tenant.id),
                "outlet1_id": str(outlet1.id),
                "outlet2_id": str(outlet2.id),
                "user_id": str(user.id),
            }

def test_enterprise_command_center_and_pnl(client, setup_4_5c_data, app):
    data = setup_4_5c_data
    with app.app_context():
        token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Command Center endpoint
    res_cc = client.get("/api/v1/enterprise/command-center", headers=headers)
    assert res_cc.status_code == 200
    cc_json = res_cc.get_json()
    assert "active_outlets_count" in cc_json
    assert "consolidated_orders_count" in cc_json

    # 2. Group P&L endpoint
    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    res_pnl = client.get(f"/api/v1/enterprise/group-pnl?month={current_month}", headers=headers)
    assert res_pnl.status_code == 200
    pnl_json = res_pnl.get_json()
    assert "financial_summary" in pnl_json
    summary = pnl_json["financial_summary"]
    assert "net_sales" in summary
    assert "net_operating_profit" in summary

def test_franchise_agreements_lifecycle(client, setup_4_5c_data, app):
    data = setup_4_5c_data
    with app.app_context():
        token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Create Franchise Agreement
    res_create = client.post("/api/v1/enterprise/franchise/agreements", json={
        "outlet_id": data["outlet1_id"],
        "franchisee_name": "Apex Foodworks Partner",
        "franchisee_contact": "partner@apexfoods.com",
        "royalty_percentage": 5.0,
        "flat_monthly_fee": 10000.0,
    }, headers=headers)
    assert res_create.status_code == 201
    agreement = res_create.get_json()["agreement"]
    assert agreement["franchisee_name"] == "Apex Foodworks Partner"
    assert agreement["royalty_percentage"] == 5.0

    # 2. List Franchise Agreements
    res_list = client.get("/api/v1/enterprise/franchise/agreements", headers=headers)
    assert res_list.status_code == 200
    agreements = res_list.get_json()["agreements"]
    assert len(agreements) >= 1
    assert any(a["franchisee_name"] == "Apex Foodworks Partner" for a in agreements)

def test_franchise_royalty_calculation_and_settlement(client, setup_4_5c_data, app):
    data = setup_4_5c_data
    with app.app_context():
        token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"],
    }
    headers.update(csrf_headers(client))

    # Create agreement first
    client.post("/api/v1/enterprise/franchise/agreements", json={
        "outlet_id": data["outlet1_id"],
        "franchisee_name": "Metro Dining LLC",
        "franchisee_contact": "finance@metrodining.com",
        "royalty_percentage": 6.0,
        "flat_monthly_fee": 5000.0,
    }, headers=headers)

    current_month = datetime.now(timezone.utc).strftime("%Y-%m")

    # 1. Calculate Royalty
    res_calc = client.post("/api/v1/enterprise/franchise/royalty/calculate", json={
        "outlet_id": data["outlet1_id"],
        "billing_period": current_month,
    }, headers=headers)
    assert res_calc.status_code == 200
    ledger = res_calc.get_json()["ledger"]
    assert ledger["billing_period"] == current_month
    assert ledger["total_due"] > 0
    ledger_id = ledger["id"]

    # 2. List Ledgers
    res_ledgers = client.get(f"/api/v1/enterprise/franchise/royalty/ledgers?billing_period={current_month}", headers=headers)
    assert res_ledgers.status_code == 200
    ledgers_list = res_ledgers.get_json()["ledgers"]
    assert len(ledgers_list) >= 1

    # 3. Settle Payment
    res_pay = client.post("/api/v1/enterprise/franchise/royalty/pay", json={
        "ledger_id": ledger_id,
        "amount": ledger["total_due"],
    }, headers=headers)
    assert res_pay.status_code == 200
    updated_ledger = res_pay.get_json()["ledger"]
    assert updated_ledger["status"] == "paid"
    assert updated_ledger["paid_amount"] == ledger["total_due"]

def test_executive_briefing_and_alerts(client, setup_4_5c_data, app):
    data = setup_4_5c_data
    with app.app_context():
        token = create_access_token(identity=data["user_id"], additional_claims={"jti": str(uuid.uuid4())})
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Daily Briefing
    res_briefing = client.get("/api/v1/enterprise/briefing", headers=headers)
    assert res_briefing.status_code == 200
    briefing = res_briefing.get_json()
    assert "briefing_date" in briefing
    assert "kpi_summary" in briefing
    assert "owner_recommendations" in briefing

    # 2. Operational Alerts
    res_alerts = client.get("/api/v1/enterprise/alerts", headers=headers)
    assert res_alerts.status_code == 200
    alerts_data = res_alerts.get_json()
    assert "alerts" in alerts_data
    assert any("Suspicious Activity" in al.get("title", "") for al in alerts_data["alerts"])
