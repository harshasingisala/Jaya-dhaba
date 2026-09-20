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

from models import EmployeeProfile, ShiftRoster, AttendanceRecord, PayrollRun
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
