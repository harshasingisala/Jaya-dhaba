"""
Workforce Management, Shift Rostering, Attendance & Payroll API Routes.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from sqlalchemy import select
from db import get_db

from models import EmployeeProfile, ShiftRoster, AttendanceRecord, PayrollRun, TipsDistributionLedger
from request_context import DEFAULT_TENANT_ID, DEFAULT_OUTLET_ID, get_current_context
from services.workforce_payroll_service import WorkforcePayrollService

workforce_bp = Blueprint("workforce", __name__, url_prefix="/api/v1/workforce")


@workforce_bp.route("/employees", methods=["POST"])
def register_employee():
    """Registers a new staff member profile."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    code = body.get("employee_code", f"EMP-{uuid.uuid4().hex[:4].upper()}")
    name = body["full_name"]
    role = body.get("role_title", "Floor Staff")
    dept = body.get("department", "floor")
    emp_type = body.get("employment_type", "full_time")
    salary = Decimal(str(body.get("base_salary_monthly", "25000.00")))
    rate = Decimal(str(body.get("hourly_rate", "150.00")))

    with get_db() as db:
        emp = WorkforcePayrollService.register_employee(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_code=code,
            full_name=name,
            role_title=role,
            department=dept,
            employment_type=emp_type,
            base_salary_monthly=salary,
            hourly_rate=rate,
        )
        db.commit()
        return jsonify({"status": "registered", "employee": emp.to_dict()}), 201


@workforce_bp.route("/employees", methods=["GET"])
def list_employees():
    """Lists employees for an outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    with get_db() as db:
        emps = db.execute(
            select(EmployeeProfile).where(EmployeeProfile.outlet_id == outlet_id)
        ).scalars().all()
        return jsonify({"employees": [e.to_dict() for e in emps]}), 200


@workforce_bp.route("/roster", methods=["POST"])
def schedule_roster():
    """Schedules a shift roster entry."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    emp_id = uuid.UUID(body["employee_id"])
    roster_date = body.get("roster_date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    start_time = body.get("start_time", "09:00:00")
    end_time = body.get("end_time", "17:00:00")
    shift_type = body.get("shift_type", "morning")

    with get_db() as db:
        roster = WorkforcePayrollService.schedule_shift(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_id=emp_id,
            roster_date=roster_date,
            start_time=start_time,
            end_time=end_time,
            shift_type=shift_type,
        )
        db.commit()
        return jsonify({"status": "scheduled", "roster": roster.to_dict()}), 201


@workforce_bp.route("/roster", methods=["GET"])
def list_roster():
    """Lists shift rosters for the current outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    roster_date = request.args.get("roster_date")

    with get_db() as db:
        query = select(ShiftRoster).where(ShiftRoster.outlet_id == outlet_id)
        if roster_date:
            query = query.where(ShiftRoster.roster_date == roster_date)
        rosters = db.execute(
            query.order_by(ShiftRoster.roster_date.asc(), ShiftRoster.start_time.asc())
        ).scalars().all()
        return jsonify({"rosters": [r.to_dict() for r in rosters]}), 200


@workforce_bp.route("/clock-in", methods=["POST"])
def clock_in():
    """Records staff clock-in."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}
    emp_id = uuid.UUID(body["employee_id"])

    with get_db() as db:
        rec = WorkforcePayrollService.clock_in(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_id=emp_id,
        )
        db.commit()
        return jsonify({"status": "clocked_in", "attendance": rec.to_dict()}), 201


@workforce_bp.route("/clock-out", methods=["POST"])
def clock_out():
    """Records staff clock-out."""
    body = request.get_json(force=True) or {}
    rec_id = uuid.UUID(body["attendance_id"])

    with get_db() as db:
        rec = WorkforcePayrollService.clock_out(session=db, record_id=rec_id)
        db.commit()
        return jsonify({"status": "clocked_out", "attendance": rec.to_dict()}), 200


@workforce_bp.route("/tip-pool", methods=["POST"])
def calculate_tip_pool():
    """Calculates and pools tip distributions across staff."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    date_str = body.get("date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    total_tips = Decimal(str(body.get("total_tips", "0.00")))
    method = body.get("method", "equal_split")

    with get_db() as db:
        ledger = WorkforcePayrollService.calculate_tip_pool(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            distribution_date=date_str,
            total_tips=total_tips,
            method=method,
        )
        db.commit()
        return jsonify({"status": "calculated", "tip_ledger": ledger.to_dict()}), 200


@workforce_bp.route("/payroll/run", methods=["POST"])
def execute_payroll():
    """Executes the monthly payroll calculation batch for an outlet."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}
    month = body.get("payroll_month", datetime.now(timezone.utc).strftime("%Y-%m"))

    with get_db() as db:
        run = WorkforcePayrollService.execute_monthly_payroll(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            payroll_month=month,
        )
        db.commit()
        return jsonify({"status": "processed", "payroll_run": run.to_dict()}), 201


@workforce_bp.route("/payroll/runs", methods=["GET"])
def list_payroll_runs():
    """Lists historical monthly payroll calculations for the outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        runs = db.execute(
            select(PayrollRun).where(PayrollRun.outlet_id == outlet_id).order_by(PayrollRun.processed_at.desc())
        ).scalars().all()
        return jsonify({"payroll_runs": [r.to_dict() for r in runs]}), 200


@workforce_bp.route("/tip-pools", methods=["GET"])
def list_tip_pools():
    """Lists tip pool ledgers for the outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        ledgers = db.execute(
            select(TipsDistributionLedger).where(TipsDistributionLedger.outlet_id == outlet_id).order_by(TipsDistributionLedger.created_at.desc())
        ).scalars().all()
        return jsonify({"tip_ledgers": [l.to_dict() for l in ledgers]}), 200


@workforce_bp.route("/attendance", methods=["GET"])
def list_attendance():
    """Lists attendance clock-in/out records for the current outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        records = db.execute(
            select(AttendanceRecord).where(AttendanceRecord.outlet_id == outlet_id).order_by(AttendanceRecord.clock_in_at.desc())
        ).scalars().all()
        return jsonify({"attendance": [r.to_dict() for r in records]}), 200


# ==================== Phase 4.5C: Tasks & Checklists ====================

@workforce_bp.route("/tasks", methods=["POST"])
def create_task():
    """Creates a new operational task."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    title = body.get("title", "").strip()
    if not title:
        return jsonify({"error": "Task title is required"}), 400

    desc = body.get("description")
    cat = body.get("category", "general")
    priority = body.get("priority", "medium")
    assigned_to_str = body.get("assigned_to_id")
    assigned_to_id = uuid.UUID(assigned_to_str) if assigned_to_str else None
    assigned_by_str = body.get("assigned_by_id")
    assigned_by_id = uuid.UUID(assigned_by_str) if assigned_by_str else None

    due_str = body.get("due_at")
    due_at = datetime.fromisoformat(due_str.replace("Z", "+00:00")) if due_str else None

    with get_db() as db:
        task = WorkforcePayrollService.create_task(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            title=title,
            description=desc,
            category=cat,
            priority=priority,
            assigned_to_id=assigned_to_id,
            assigned_by_id=assigned_by_id,
            due_at=due_at,
        )
        db.commit()
        return jsonify({"status": "created", "task": task.to_dict()}), 201


@workforce_bp.route("/tasks", methods=["GET"])
def list_tasks():
    """Lists tasks for the current outlet with optional filters."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    status = request.args.get("status")
    assigned_to_str = request.args.get("assigned_to_id")
    assigned_to_id = uuid.UUID(assigned_to_str) if assigned_to_str else None

    with get_db() as db:
        tasks = WorkforcePayrollService.list_tasks(
            session=db,
            outlet_id=outlet_id,
            status=status,
            assigned_to_id=assigned_to_id,
        )
        return jsonify({"tasks": [t.to_dict() for t in tasks]}), 200


@workforce_bp.route("/tasks/<task_id>", methods=["PATCH"])
def update_task(task_id: str):
    """Updates task status or adds notes."""
    body = request.get_json(force=True) or {}
    t_id = uuid.UUID(task_id)
    status = body.get("status")
    completed_by_str = body.get("completed_by_id")
    completed_by_id = uuid.UUID(completed_by_str) if completed_by_str else None
    notes = body.get("notes")

    with get_db() as db:
        task = WorkforcePayrollService.update_task_status(
            session=db,
            task_id=t_id,
            status=status,
            completed_by_id=completed_by_id,
            notes=notes,
        )
        if not task:
            return jsonify({"error": "Task not found"}), 404
        db.commit()
        return jsonify({"status": "updated", "task": task.to_dict()}), 200


@workforce_bp.route("/checklists", methods=["POST"])
def create_checklist():
    """Creates an operational checklist template."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    title = body.get("title", "").strip()
    if not title:
        return jsonify({"error": "Checklist title is required"}), 400

    ctype = body.get("checklist_type", "opening")
    dept = body.get("department", "all")
    items = body.get("items", [])

    with get_db() as db:
        cl = WorkforcePayrollService.create_checklist(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            title=title,
            checklist_type=ctype,
            department=dept,
            items=items,
        )
        db.commit()
        return jsonify({"status": "created", "checklist": cl.to_dict()}), 201


@workforce_bp.route("/checklists", methods=["GET"])
def list_checklists():
    """Lists active checklists for the outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    ctype = request.args.get("checklist_type")

    with get_db() as db:
        cls = WorkforcePayrollService.list_checklists(
            session=db,
            outlet_id=outlet_id,
            checklist_type=ctype,
        )
        return jsonify({"checklists": [c.to_dict() for c in cls]}), 200


@workforce_bp.route("/checklists/run", methods=["POST"])
def submit_checklist_run():
    """Submits execution responses for a checklist."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    cl_id = uuid.UUID(body["checklist_id"])
    staff_id = uuid.UUID(body["completed_by_id"])
    responses = body.get("responses", {})
    shift_str = body.get("shift_id")
    shift_id = uuid.UUID(shift_str) if shift_str else None

    with get_db() as db:
        run = WorkforcePayrollService.submit_checklist_run(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            checklist_id=cl_id,
            completed_by_id=staff_id,
            responses=responses,
            shift_id=shift_id,
        )
        db.commit()
        return jsonify({"status": "submitted", "checklist_run": run.to_dict()}), 201


@workforce_bp.route("/checklists/run/<run_id>/verify", methods=["POST"])
def verify_checklist_run(run_id: str):
    """Manager verifies a checklist execution."""
    body = request.get_json(force=True) or {}
    r_id = uuid.UUID(run_id)
    v_str = body.get("verified_by_id")
    verified_by_id = uuid.UUID(v_str) if v_str else None
    status = body.get("status", "verified")
    notes = body.get("manager_notes")

    with get_db() as db:
        run = WorkforcePayrollService.verify_checklist_run(
            session=db,
            run_id=r_id,
            verified_by_id=verified_by_id,
            status=status,
            manager_notes=notes,
        )
        if not run:
            return jsonify({"error": "Checklist run not found"}), 404
        db.commit()
        return jsonify({"status": "verified", "checklist_run": run.to_dict()}), 200


@workforce_bp.route("/checklists/runs", methods=["GET"])
def list_checklist_runs():
    """Lists checklist executions for the outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        runs = WorkforcePayrollService.list_checklist_runs(session=db, outlet_id=outlet_id)
        return jsonify({"checklist_runs": [r.to_dict() for r in runs]}), 200


# ==================== Phase 4.5C: Shift Handover ====================

@workforce_bp.route("/handover", methods=["POST"])
def create_shift_handover():
    """Initiates a shift handover between staff members."""
    ctx = get_current_context()
    tenant_id = (ctx.tenant_id if ctx else None) or DEFAULT_TENANT_ID
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID
    body = request.get_json(force=True) or {}

    from_id = uuid.UUID(body["from_staff_id"])
    to_id = uuid.UUID(body["to_staff_id"])
    cash_float = Decimal(str(body.get("cash_float_transferred", "0.00")))
    cash_verified = bool(body.get("cash_verified", False))
    notes = body.get("handover_notes", "")
    pending_orders = int(body.get("pending_orders_count", 0))
    run_str = body.get("checklist_run_id")
    checklist_run_id = uuid.UUID(run_str) if run_str else None
    shift_str = body.get("shift_id")
    shift_id = uuid.UUID(shift_str) if shift_str else None

    with get_db() as db:
        ho = WorkforcePayrollService.create_shift_handover(
            session=db,
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            from_staff_id=from_id,
            to_staff_id=to_id,
            cash_float_transferred=cash_float,
            cash_verified=cash_verified,
            handover_notes=notes,
            pending_orders_count=pending_orders,
            checklist_run_id=checklist_run_id,
            shift_id=shift_id,
        )
        db.commit()
        return jsonify({"status": "created", "handover": ho.to_dict()}), 201


@workforce_bp.route("/handover", methods=["GET"])
def list_shift_handovers():
    """Lists shift handovers for the outlet."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        hos = WorkforcePayrollService.list_shift_handovers(session=db, outlet_id=outlet_id)
        return jsonify({"handovers": [h.to_dict() for h in hos]}), 200


@workforce_bp.route("/handover/<handover_id>/verify", methods=["POST"])
def verify_shift_handover(handover_id: str):
    """Manager verifies or rejects a shift handover."""
    body = request.get_json(force=True) or {}
    ho_id = uuid.UUID(handover_id)
    m_str = body.get("manager_id")
    manager_id = uuid.UUID(m_str) if m_str else None
    status = body.get("status", "verified")
    notes = body.get("manager_notes", "")

    with get_db() as db:
        ho = WorkforcePayrollService.verify_shift_handover(
            session=db,
            handover_id=ho_id,
            manager_id=manager_id,
            status=status,
            manager_notes=notes,
        )
        if not ho:
            return jsonify({"error": "Shift handover not found"}), 404
        db.commit()
        return jsonify({"status": status, "handover": ho.to_dict()}), 200


# ==================== Phase 4.5D: Workforce Analytics ====================

@workforce_bp.route("/analytics", methods=["GET"])
def get_workforce_analytics():
    """Returns aggregated workforce analytics, attendance, and task KPIs."""
    ctx = get_current_context()
    outlet_id = (ctx.outlet_id if ctx else None) or DEFAULT_OUTLET_ID

    with get_db() as db:
        analytics = WorkforcePayrollService.get_workforce_analytics(
            session=db,
            outlet_id=outlet_id,
        )
        return jsonify(analytics), 200

