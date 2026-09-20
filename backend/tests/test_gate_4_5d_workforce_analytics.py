import pytest
import uuid
from decimal import Decimal
from datetime import datetime, timezone
from models import Tenant, Outlet, EmployeeProfile, User, TaskItem, Checklist, ChecklistRun, ShiftHandover, AttendanceRecord
from db import get_db
from utils.crypto import hash_password


@pytest.fixture
def setup_analytics_data(app):
    with app.app_context():
        with get_db() as session:
            tenant = Tenant(name="Analytics Tenant", subdomain="analytics_tenant")
            session.add(tenant)
            session.flush()

            outlet1 = Outlet(tenant_id=tenant.id, name="Outlet Alpha", code="OA")
            outlet2 = Outlet(tenant_id=tenant.id, name="Outlet Beta", code="OB")
            session.add_all([outlet1, outlet2])
            session.flush()

            emp1 = EmployeeProfile(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                employee_code="EMP-201",
                full_name="Karan Server",
                role_title="Captain",
                department="floor",
                status="active"
            )
            emp2 = EmployeeProfile(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                employee_code="EMP-202",
                full_name="Pooja Cashier",
                role_title="Cashier",
                department="billing",
                status="active"
            )
            session.add_all([emp1, emp2])
            session.flush()

            # Active attendance for emp1 (clocked in)
            att1 = AttendanceRecord(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                employee_id=emp1.id,
                clock_in_at=datetime.now(timezone.utc),
                clock_out_at=None,
                total_hours=Decimal("0.00"),
                status="present"
            )
            # Completed attendance for emp2
            att2 = AttendanceRecord(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                employee_id=emp2.id,
                clock_in_at=datetime.now(timezone.utc),
                clock_out_at=datetime.now(timezone.utc),
                total_hours=Decimal("7.50"),
                status="present"
            )
            session.add_all([att1, att2])

            # Tasks: 1 completed, 1 pending
            t1 = TaskItem(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                title="Stock cutlery and napkins",
                status="completed",
                assigned_to_id=emp1.id,
                completed_by_id=emp1.id,
                completed_at=datetime.now(timezone.utc)
            )
            t2 = TaskItem(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                title="Count change denominations in register",
                status="pending",
                assigned_to_id=emp2.id
            )
            session.add_all([t1, t2])

            # Checklist
            cl = Checklist(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                title="Daily Station Cleanliness",
                checklist_type="hygiene",
                items=[{"id": "h1", "title": "Wipe POS screen"}]
            )
            session.add(cl)
            session.flush()

            cl_run = ChecklistRun(
                tenant_id=tenant.id,
                outlet_id=outlet1.id,
                checklist_id=cl.id,
                completed_by_id=emp1.id,
                status="verified",
                responses={"h1": {"completed": True}}
            )
            session.add(cl_run)

            session.commit()

            return {
                "tenant_id": str(tenant.id),
                "outlet1_id": str(outlet1.id),
                "outlet2_id": str(outlet2.id),
            }


def test_workforce_analytics_aggregation(client, setup_analytics_data):
    data = setup_analytics_data
    headers = {
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet1_id"]
    }

    resp = client.get("/api/v1/workforce/analytics", headers=headers)
    assert resp.status_code == 200, resp.get_json()
    metrics = resp.get_json()

    assert metrics["total_employees"] == 2
    assert metrics["active_employees"] == 2
    assert metrics["clocked_in_count"] == 1
    assert metrics["total_hours_worked"] == 7.5
    assert metrics["total_tasks"] == 2
    assert metrics["completed_tasks"] == 1
    assert metrics["pending_tasks"] == 1
    assert metrics["task_completion_rate"] == 50.0
    assert metrics["total_checklist_runs"] == 1
    assert metrics["verified_checklist_runs"] == 1
    assert len(metrics["staff_summary"]) == 2


def test_workforce_analytics_outlet_isolation(client, setup_analytics_data):
    data = setup_analytics_data
    headers_outlet2 = {
        "X-Tenant-Id": data["tenant_id"],
        "X-Outlet-Id": data["outlet2_id"]
    }

    resp = client.get("/api/v1/workforce/analytics", headers=headers_outlet2)
    assert resp.status_code == 200
    metrics = resp.get_json()

    # Outlet 2 has no employees, attendances, or tasks
    assert metrics["total_employees"] == 0
    assert metrics["active_employees"] == 0
    assert metrics["clocked_in_count"] == 0
    assert metrics["total_hours_worked"] == 0.0
    assert metrics["total_tasks"] == 0
    assert len(metrics["staff_summary"]) == 0
