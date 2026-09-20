import pytest
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from models import (
    Tenant,
    Outlet,
    User,
    Device,
    DevicePairingCode,
    PrinterStationMapping,
    AuditLog,
    FraudIncident,
    RawMaterial,
    ShiftHandover,
    EmployeeProfile,
)
from db import get_db
from utils.crypto import hash_password
from tests.conftest import csrf_headers


@pytest.fixture
def setup_enterprise_ops_data(app):
    with app.app_context():
        with get_db() as session:
            tenant = Tenant(name="Enterprise Ops Tenant", subdomain="ent_ops_sub")
            session.add(tenant)
            session.flush()

            outlet = Outlet(tenant_id=tenant.id, name="Main Ops Outlet", code="MOPS", gstin="36AABCU9603R1ZM", phone="+917386185821")
            session.add(outlet)
            session.flush()

            user = User(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                email="ops_mgr@ent.com",
                password_hash=hash_password("password"),
                role="manager"
            )
            session.add(user)
            session.flush()

            # Seed low stock raw material for alert
            low_stock_item = RawMaterial(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                name="Basmati Rice Special",
                category="Grain",
                base_unit="kg",
                purchase_unit="kg",
                storage_unit="kg",
                current_stock=Decimal("2.500"),
                reorder_level=Decimal("10.000"),
                cost_per_unit=Decimal("80.0000"),
                active=True,
            )
            session.add(low_stock_item)

            # Seed open fraud alert
            fraud = FraudIncident(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                incident_type="excessive_post_bill_discount",
                risk_score=85,
                details={"reason": "Cashier applied 70% manual override after print"},
                is_resolved=False
            )
            session.add(fraud)

            session.commit()

            return {
                "tenant_id": str(tenant.id),
                "outlet_id": str(outlet.id),
                "user_id": str(user.id),
            }


def test_device_pairing_and_lifecycle(client, setup_enterprise_ops_data):
    headers = {
        "X-Tenant-Id": setup_enterprise_ops_data["tenant_id"],
        "X-Outlet-Id": setup_enterprise_ops_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Generate pairing PIN
    res = client.post(
        "/api/v1/developer/devices/pairing-code",
        json={"device_type": "pos_terminal", "device_name": "Counter POS 1"},
        headers=headers,
    )
    assert res.status_code == 201
    data = res.get_json()
    assert "pairing_pin" in data
    pin = data["pairing_pin"]
    assert len(pin) == 6

    # 2. Terminal claims pairing PIN
    claim_res = client.post(
        "/api/v1/developer/devices/claim",
        json={"pairing_pin": pin},
        headers=headers,
    )
    assert claim_res.status_code == 200
    claim_data = claim_res.get_json()
    assert claim_data["status"] == "paired"
    assert "device_id" in claim_data
    device_id = claim_data["device_id"]

    # 3. Terminal sends heartbeat ping
    hb_res = client.post(
        "/api/v1/developer/devices/heartbeat",
        json={"device_id": device_id, "software_version": "2.1.0"},
        headers=headers,
    )
    assert hb_res.status_code == 200
    assert hb_res.get_json()["status"] == "ok"

    # 4. List devices and verify is_online is True
    list_res = client.get("/api/v1/developer/devices", headers=headers)
    assert list_res.status_code == 200
    devices = list_res.get_json()["devices"]
    assert len(devices) >= 1
    target = next((d for d in devices if d["id"] == device_id), None)
    assert target is not None
    assert target["is_online"] is True
    assert target["software_version"] == "2.1.0"

    # 5. Revoke / Deactivate terminal
    deact_res = client.post(f"/api/v1/developer/devices/{device_id}/deactivate", headers=headers)
    assert deact_res.status_code == 200
    assert deact_res.get_json()["status"] == "revoked"

    # Verify status changed
    list_res2 = client.get("/api/v1/developer/devices", headers=headers)
    target2 = next((d for d in list_res2.get_json()["devices"] if d["id"] == device_id), None)
    assert target2["status"] == "revoked"
    assert target2["is_online"] is False


def test_station_printer_mapping_and_test_print(client, setup_enterprise_ops_data):
    headers = {
        "X-Tenant-Id": setup_enterprise_ops_data["tenant_id"],
        "X-Outlet-Id": setup_enterprise_ops_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Map new bill printer
    map_res = client.post(
        "/api/v1/developer/printers",
        json={
            "printer_name": "Main Bill Counter",
            "network_address": "192.168.1.200:9100",
            "paper_width_mm": 80,
            "is_bill_printer": True,
        },
        headers=headers,
    )
    assert map_res.status_code == 201
    printer_id = map_res.get_json()["printer"]["id"]

    # 2. List printers
    list_res = client.get("/api/v1/developer/printers", headers=headers)
    assert list_res.status_code == 200
    printers = list_res.get_json()["printers"]
    assert any(p["id"] == printer_id for p in printers)

    # 3. Test print packet dispatch
    test_res = client.post(f"/api/v1/developer/printers/{printer_id}/test", headers=headers)
    assert test_res.status_code == 200
    assert test_res.get_json()["status"] == "success"

    # 4. Delete printer
    del_res = client.delete(f"/api/v1/developer/printers/{printer_id}", headers=headers)
    assert del_res.status_code == 200


def test_audit_logs_and_operational_alerts(client, setup_enterprise_ops_data):
    headers = {
        "X-Tenant-Id": setup_enterprise_ops_data["tenant_id"],
        "X-Outlet-Id": setup_enterprise_ops_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Query live operational alerts (low stock and fraud incident should be present)
    alerts_res = client.get("/api/v1/enterprise/alerts", headers=headers)
    assert alerts_res.status_code == 200
    alerts_data = alerts_res.get_json()
    assert alerts_data["count"] >= 2
    types = [a["type"] for a in alerts_data["alerts"]]
    assert "LOW_STOCK" in types
    assert "FRAUD_INCIDENT" in types
    assert alerts_data["summary"]["critical"] >= 1 or alerts_data["summary"]["high"] >= 1

    # 2. Query system audit logs
    audit_res = client.get("/api/v1/developer/audit-logs", headers=headers)
    assert audit_res.status_code == 200
    assert "audit_logs" in audit_res.get_json()


def test_organization_settings_lifecycle(client, setup_enterprise_ops_data):
    headers = {
        "X-Tenant-Id": setup_enterprise_ops_data["tenant_id"],
        "X-Outlet-Id": setup_enterprise_ops_data["outlet_id"],
    }
    headers.update(csrf_headers(client))

    # 1. Get org settings
    get_res = client.get("/api/v1/enterprise/organization", headers=headers)
    assert get_res.status_code == 200
    data = get_res.get_json()
    assert "outlet" in data
    assert "branding" in data
    assert data["outlet"]["name"] == "Main Ops Outlet"

    # 2. Update org settings
    update_res = client.put(
        "/api/v1/enterprise/organization",
        json={
            "name": "Jaya Dhaba Flagship",
            "gstin": "36AABCU9603R1ZM",
            "app_title": "Jaya Dhaba Executive",
            "primary_color": "#D97706",
            "receipt_header": "Welcome to Royal Jaya Dhaba",
            "receipt_footer": "Please come again soon!",
        },
        headers=headers,
    )
    assert update_res.status_code == 200

    # 3. Verify changes persisted
    verify_res = client.get("/api/v1/enterprise/organization", headers=headers)
    vdata = verify_res.get_json()
    assert vdata["outlet"]["name"] == "Jaya Dhaba Flagship"
    assert vdata["branding"]["app_title"] == "Jaya Dhaba Executive"
    assert vdata["branding"]["receipt_header"] == "Welcome to Royal Jaya Dhaba"
