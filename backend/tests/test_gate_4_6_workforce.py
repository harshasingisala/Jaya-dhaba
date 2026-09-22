import pytest
import uuid
from decimal import Decimal
from datetime import datetime, timezone, timedelta
from flask_jwt_extended import create_access_token
from tests.conftest import csrf_headers
from models import Tenant, Outlet, User, EmployeeProfile, ShiftRoster, AttendanceRecord, PayrollRun, TipsDistributionLedger
from utils.crypto import hash_password
from db import get_db

@pytest.fixture
def setup_workforce_data(app):
    with app.app_context():
        with get_db() as session:
            # Tenant 1: Enterprise Group
            t1 = Tenant(name="Workforce Hospitality Group", subdomain="workforce_group")
            session.add(t1)
            session.flush()

            outlet1 = Outlet(tenant_id=t1.id, name="Bistro Central", code="BC1")
            session.add(outlet1)
            session.flush()

            u1 = User(
                tenant_id=t1.id,
                outlet_id=outlet1.id,
                email="manager@bistrocentral.com",
                password_hash=hash_password("adminpw"),
                role="manager",
            )
            session.add(u1)

            # Tenant 2: Competitor
            t2 = Tenant(name="Isolated Diner Corp", subdomain="isolated_diner")
            session.add(t2)
            session.flush()

            outlet2 = Outlet(tenant_id=t2.id, name="Diner East", code="DE1")
            session.add(outlet2)
            session.flush()

            u2 = User(
                tenant_id=t2.id,
                outlet_id=outlet2.id,
                email="manager@dinereast.com",
                password_hash=hash_password("adminpw"),
                role="manager",
            )
            session.add(u2)
            session.commit()

            return {
                "t1_id": str(t1.id),
                "outlet1_id": str(outlet1.id),
                "u1_id": str(u1.id),
                "t2_id": str(t2.id),
                "outlet2_id": str(outlet2.id),
                "u2_id": str(u2.id),
            }


def test_workforce_employee_registration_and_isolation(client, app, setup_workforce_data):
    """Verifies staff profile registration and tenant/outlet isolation."""
    data = setup_workforce_data
    with app.app_context():
        token1 = create_access_token(
            identity=data["u1_id"],
            additional_claims={"tenant_id": data["t1_id"], "outlet_id": data["outlet1_id"], "role": "manager"}
        )
        token2 = create_access_token(
            identity=data["u2_id"],
            additional_claims={"tenant_id": data["t2_id"], "outlet_id": data["outlet2_id"], "role": "manager"}
        )

    def auth(token):
        return {"Authorization": f"Bearer {token}", **csrf_headers(client)}

    # 1. Register employee in Outlet 1
    resp = client.post(
        "/api/v1/workforce/employees",
        headers=auth(token1),
        json={
            "full_name": "Rakesh Patel",
            "employee_code": "EMP-RK01",
            "role_title": "Head Chef",
            "department": "kitchen",
            "employment_type": "full_time",
            "base_salary_monthly": "45000.00",
            "hourly_rate": "250.00",
        },
    )
    assert resp.status_code == 201, resp.get_json()
    emp_id = resp.get_json()["employee"]["id"]

    # 2. Outlet 1 lists employees -> should contain Rakesh Patel
    resp = client.get("/api/v1/workforce/employees", headers=auth(token1))
    assert resp.status_code == 200
    emps = resp.get_json()["employees"]
    assert len(emps) == 1
    assert emps[0]["full_name"] == "Rakesh Patel"

    # 3. Outlet 2 lists employees -> isolated, should be empty
    resp = client.get("/api/v1/workforce/employees", headers=auth(token2))
    assert resp.status_code == 200
    assert len(resp.get_json()["employees"]) == 0


def test_workforce_roster_and_attendance_lifecycle(client, app, setup_workforce_data):
    """Verifies shift rostering, clock-in, and clock-out lifecycle."""
    data = setup_workforce_data
    with app.app_context():
        token1 = create_access_token(
            identity=data["u1_id"],
            additional_claims={"tenant_id": data["t1_id"], "outlet_id": data["outlet1_id"], "role": "manager"}
        )

    def auth(token):
        return {"Authorization": f"Bearer {token}", **csrf_headers(client)}

    # Register employee
    resp = client.post(
        "/api/v1/workforce/employees",
        headers=auth(token1),
        json={
            "full_name": "Aman Verma",
            "role_title": "Floor Captain",
            "department": "floor",
            "base_salary_monthly": "30000.00",
            "hourly_rate": "180.00",
        },
    )
    assert resp.status_code == 201
    emp_id = resp.get_json()["employee"]["id"]

    # Schedule Shift Roster
    roster_date = "2026-10-15"
    resp = client.post(
        "/api/v1/workforce/roster",
        headers=auth(token1),
        json={
            "employee_id": emp_id,
            "roster_date": roster_date,
            "start_time": "10:00:00",
            "end_time": "18:00:00",
            "shift_type": "morning",
        },
    )
    assert resp.status_code == 201
    roster_id = resp.get_json()["roster"]["id"]

    # List Rosters
    resp = client.get(f"/api/v1/workforce/roster?roster_date={roster_date}", headers=auth(token1))
    assert resp.status_code == 200
    rosters = resp.get_json()["rosters"]
    assert len(rosters) == 1
    assert rosters[0]["id"] == roster_id
    assert rosters[0]["employee_name"] == "Aman Verma"

    # Clock In
    resp = client.post(
        "/api/v1/workforce/clock-in",
        headers=auth(token1),
        json={"employee_id": emp_id},
    )
    assert resp.status_code == 201
    att_id = resp.get_json()["attendance"]["id"]

    # Verify active attendance list
    resp = client.get("/api/v1/workforce/attendance", headers=auth(token1))
    assert resp.status_code == 200
    records = resp.get_json()["attendance"]
    assert len(records) == 1
    assert records[0]["clock_out_at"] is None

    # Clock Out
    resp = client.post(
        "/api/v1/workforce/clock-out",
        headers=auth(token1),
        json={"attendance_id": att_id},
    )
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "clocked_out"
    assert resp.get_json()["attendance"]["clock_out_at"] is not None


def test_workforce_payroll_and_tip_pool_execution(client, app, setup_workforce_data):
    """Verifies tip pool calculation and monthly payroll execution batch."""
    data = setup_workforce_data
    with app.app_context():
        token1 = create_access_token(
            identity=data["u1_id"],
            additional_claims={"tenant_id": data["t1_id"], "outlet_id": data["outlet1_id"], "role": "manager"}
        )

    def auth(token):
        return {"Authorization": f"Bearer {token}", **csrf_headers(client)}

    # Register 2 employees
    client.post(
        "/api/v1/workforce/employees",
        headers=auth(token1),
        json={"full_name": "Server 1", "role_title": "Server", "base_salary_monthly": "20000.00"},
    )
    client.post(
        "/api/v1/workforce/employees",
        headers=auth(token1),
        json={"full_name": "Server 2", "role_title": "Server", "base_salary_monthly": "22000.00"},
    )

    # 1. Distribute tip pool
    resp = client.post(
        "/api/v1/workforce/tip-pool",
        headers=auth(token1),
        json={
            "date": "2026-10-15",
            "total_tips": "6000.00",
            "method": "equal_split",
        },
    )
    assert resp.status_code == 200
    ledger = resp.get_json()["tip_ledger"]
    assert float(ledger["total_tips_collected"]) == 6000.0
    assert len(ledger["distribution_breakdown"]) == 2

    # Verify list tip pools
    resp = client.get("/api/v1/workforce/tip-pools", headers=auth(token1))
    assert resp.status_code == 200
    assert len(resp.get_json()["tip_ledgers"]) == 1

    # 2. Execute monthly payroll run
    month = "2026-10"
    resp = client.post(
        "/api/v1/workforce/payroll/run",
        headers=auth(token1),
        json={"payroll_month": month},
    )
    assert resp.status_code == 201
    payroll = resp.get_json()["payroll_run"]
    assert payroll["payroll_month"] == month
    assert len(payroll["items"]) == 2
    assert float(payroll["total_gross"]) > 0

    # Verify list payroll runs
    resp = client.get("/api/v1/workforce/payroll/runs", headers=auth(token1))
    assert resp.status_code == 200
    runs = resp.get_json()["payroll_runs"]
    assert len(runs) == 1
    assert runs[0]["payroll_month"] == month
