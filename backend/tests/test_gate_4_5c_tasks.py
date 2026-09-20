import pytest
import uuid
from decimal import Decimal
from models import Tenant, Outlet, EmployeeProfile, User, TaskItem, Checklist, ChecklistRun, ShiftHandover
from db import get_db
from utils.crypto import hash_password
from tests.conftest import csrf_headers


@pytest.fixture
def setup_workforce_data(app):
    with app.app_context():
        with get_db() as session:
            tenant = Tenant(name="Workforce Tenant", subdomain="wf_tenant")
            session.add(tenant)
            session.flush()

            outlet = Outlet(tenant_id=tenant.id, name="WF Outlet", code="WFO")
            session.add(outlet)
            session.flush()

            user_mgr = User(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                email="mgr@wf.com",
                password_hash=hash_password("password"),
                role="manager"
            )
            session.add(user_mgr)
            session.flush()

            emp1 = EmployeeProfile(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                employee_code="EMP-101",
                full_name="Alice Chef",
                role_title="Head Chef",
                department="kitchen",
                status="active"
            )
            emp2 = EmployeeProfile(
                tenant_id=tenant.id,
                outlet_id=outlet.id,
                employee_code="EMP-102",
                full_name="Bob Server",
                role_title="Server",
                department="floor",
                status="active"
            )
            session.add_all([emp1, emp2])
            session.commit()

            return {
                "tenant_id": str(tenant.id),
                "outlet_id": str(outlet.id),
                "manager_id": str(user_mgr.id),
                "emp1_id": str(emp1.id),
                "emp2_id": str(emp2.id),
            }


def test_task_lifecycle(client, setup_workforce_data):
    data = setup_workforce_data
    headers = {
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet_id"]
    }
    headers.update(csrf_headers(client))

    # 1. Create task
    resp = client.post("/api/v1/workforce/tasks", json={
        "title": "Clean kitchen grill and hood filter",
        "description": "Ensure degreaser is rinsed thoroughly",
        "category": "kitchen",
        "priority": "high",
        "assigned_to_id": data["emp1_id"],
        "assigned_by_id": data["manager_id"]
    }, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    task = resp.get_json()["task"]
    task_id = task["id"]
    assert task["title"] == "Clean kitchen grill and hood filter"
    assert task["status"] == "pending"
    assert task["assigned_to_name"] == "Alice Chef"

    # 2. List tasks
    resp = client.get("/api/v1/workforce/tasks", headers=headers)
    assert resp.status_code == 200
    tasks = resp.get_json()["tasks"]
    assert len(tasks) >= 1
    assert any(t["id"] == task_id for t in tasks)

    # 3. Update task to completed
    resp = client.patch(f"/api/v1/workforce/tasks/{task_id}", json={
        "status": "completed",
        "completed_by_id": data["emp1_id"],
        "notes": "Grill completely scrubbed and inspected"
    }, headers=headers)
    assert resp.status_code == 200
    updated_task = resp.get_json()["task"]
    assert updated_task["status"] == "completed"
    assert updated_task["completed_by_name"] == "Alice Chef"
    assert updated_task["completed_at"] is not None


def test_checklist_and_verification_workflow(client, setup_workforce_data):
    data = setup_workforce_data
    headers = {
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet_id"]
    }
    headers.update(csrf_headers(client))

    # 1. Create checklist template
    resp = client.post("/api/v1/workforce/checklists", json={
        "title": "Morning Shift Opening Checklist",
        "checklist_type": "opening",
        "department": "kitchen",
        "items": [
            {"id": "c1", "title": "Check walk-in chiller temperature (<= 4°C)", "required": True},
            {"id": "c2", "title": "Inspect prep line sanitation", "required": True},
            {"id": "c3", "title": "Verify fresh tandoor charcoal stock", "required": False}
        ]
    }, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    cl = resp.get_json()["checklist"]
    cl_id = cl["id"]
    assert len(cl["items"]) == 3

    # 2. List checklists
    resp = client.get("/api/v1/workforce/checklists?checklist_type=opening", headers=headers)
    assert resp.status_code == 200
    cls = resp.get_json()["checklists"]
    assert any(c["id"] == cl_id for c in cls)

    # 3. Submit checklist run
    resp = client.post("/api/v1/workforce/checklists/run", json={
        "checklist_id": cl_id,
        "completed_by_id": data["emp1_id"],
        "responses": {
            "c1": {"completed": True, "note": "Chiller at 3.2°C"},
            "c2": {"completed": True, "note": "Sanitized with food-grade spray"},
            "c3": {"completed": True, "note": "Full sack available"}
        }
    }, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    run = resp.get_json()["checklist_run"]
    run_id = run["id"]
    assert run["status"] == "completed"
    assert run["completed_by_name"] == "Alice Chef"

    # 4. Manager verification
    resp = client.post(f"/api/v1/workforce/checklists/run/{run_id}/verify", json={
        "verified_by_id": data["manager_id"],
        "status": "verified",
        "manager_notes": "All checks within compliance tolerances"
    }, headers=headers)
    assert resp.status_code == 200
    verified_run = resp.get_json()["checklist_run"]
    assert verified_run["status"] == "verified"
    assert verified_run["verified_at"] is not None


def test_shift_handover_workflow(client, setup_workforce_data):
    data = setup_workforce_data
    headers = {
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet_id"]
    }
    headers.update(csrf_headers(client))

    # 1. Create shift handover from Alice (outgoing) to Bob (incoming)
    resp = client.post("/api/v1/workforce/handover", json={
        "from_staff_id": data["emp1_id"],
        "to_staff_id": data["emp2_id"],
        "cash_float_transferred": "2500.00",
        "cash_verified": True,
        "handover_notes": "Table 4 waiting for main course. Rest of tables clear.",
        "pending_orders_count": 1
    }, headers=headers)
    assert resp.status_code == 201, resp.get_json()
    ho = resp.get_json()["handover"]
    ho_id = ho["id"]
    assert ho["status"] == "pending"
    assert ho["from_staff_name"] == "Alice Chef"
    assert ho["to_staff_name"] == "Bob Server"
    assert ho["cash_float_transferred"] == 2500.0

    # 2. List handovers
    resp = client.get("/api/v1/workforce/handover", headers=headers)
    assert resp.status_code == 200
    hos = resp.get_json()["handovers"]
    assert any(h["id"] == ho_id for h in hos)

    # 3. Manager verifies handover
    resp = client.post(f"/api/v1/workforce/handover/{ho_id}/verify", json={
        "manager_id": data["manager_id"],
        "status": "verified",
        "manager_notes": "Cash verified and logged by Shift Manager"
    }, headers=headers)
    assert resp.status_code == 200
    verified_ho = resp.get_json()["handover"]
    assert verified_ho["status"] == "verified"
    assert verified_ho["manager_verified"] is True
    assert verified_ho["verified_at"] is not None
