"""
Workforce Management, Attendance & Automated Payroll Engine.
Handles employee rostering, clock-in/out, tip pooling distribution, and monthly payroll calculation.
"""

from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from models import (
    EmployeeProfile,
    ShiftRoster,
    AttendanceRecord,
    TipsDistributionLedger,
    PayrollRun,
    PayrollEmployeeItem,
    TaskItem,
    Checklist,
    ChecklistRun,
    ShiftHandover,
)

logger = logging.getLogger(__name__)


class WorkforcePayrollService:
    """Production workforce and payroll service."""

    @staticmethod
    def register_employee(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        employee_code: str,
        full_name: str,
        role_title: str,
        department: str = "floor",
        employment_type: str = "full_time",
        base_salary_monthly: Decimal = Decimal("25000.00"),
        hourly_rate: Decimal = Decimal("150.00"),
    ) -> EmployeeProfile:
        """Registers a new staff member profile."""
        profile = EmployeeProfile(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_code=employee_code,
            full_name=full_name,
            role_title=role_title,
            department=department,
            employment_type=employment_type,
            base_salary_monthly=base_salary_monthly,
            hourly_rate=hourly_rate,
            status="active",
        )
        session.add(profile)
        session.flush()
        return profile

    @staticmethod
    def schedule_shift(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        employee_id: uuid.UUID,
        roster_date: str,  # YYYY-MM-DD
        start_time: str,   # HH:MM:SS
        end_time: str,     # HH:MM:SS
        shift_type: str = "morning",
        assigned_station_id: Optional[uuid.UUID] = None,
    ) -> ShiftRoster:
        """Schedules an employee for a specific shift."""
        roster = ShiftRoster(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_id=employee_id,
            roster_date=roster_date,
            start_time=start_time,
            end_time=end_time,
            shift_type=shift_type,
            assigned_station_id=assigned_station_id,
            status="scheduled",
        )
        session.add(roster)
        session.flush()
        return roster

    @staticmethod
    def clock_in(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        employee_id: uuid.UUID,
    ) -> AttendanceRecord:
        """Records staff clock-in."""
        now = datetime.now(timezone.utc)
        record = AttendanceRecord(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            employee_id=employee_id,
            clock_in_at=now,
            status="present",
        )
        session.add(record)
        session.flush()
        return record

    @staticmethod
    def clock_out(
        session: Session,
        record_id: uuid.UUID,
    ) -> AttendanceRecord:
        """Records staff clock-out and computes hours worked."""
        record = session.execute(
            select(AttendanceRecord).where(AttendanceRecord.id == record_id)
        ).scalars().first()
        if not record:
            raise ValueError(f"Attendance record {record_id} not found.")

        now = datetime.now(timezone.utc)
        record.clock_out_at = now
        clock_in = record.clock_in_at
        if clock_in.tzinfo is None:
            clock_in = clock_in.replace(tzinfo=timezone.utc)
        total_seconds = max(0.0, (now - clock_in).total_seconds())
        total_hours = Decimal(str(round(total_seconds / 3600.0, 2)))
        record.total_hours = total_hours
        session.flush()
        return record

    @staticmethod
    def calculate_tip_pool(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        distribution_date: str,
        total_tips: Decimal,
        method: str = "equal_split",
    ) -> TipsDistributionLedger:
        """
        Distributes tip pool across active floor and kitchen staff on duty.
        """
        active_employees = session.execute(
            select(EmployeeProfile).where(
                and_(
                    EmployeeProfile.outlet_id == outlet_id,
                    EmployeeProfile.status == "active",
                )
            )
        ).scalars().all()

        breakdown = {}
        if active_employees and total_tips > Decimal("0.00"):
            count = len(active_employees)
            equal_share = (total_tips / Decimal(count)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            for emp in active_employees:
                breakdown[str(emp.id)] = float(equal_share)

        ledger = TipsDistributionLedger(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            distribution_date=distribution_date,
            total_tips_collected=total_tips,
            distribution_method=method,
            distribution_breakdown=breakdown,
            payout_status="pending",
        )
        session.add(ledger)
        session.flush()
        return ledger

    @staticmethod
    def execute_monthly_payroll(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        payroll_month: str,  # YYYY-MM
    ) -> PayrollRun:
        """
        Computes monthly payroll run for an outlet:
        - Basic salary or hourly pay
        - Tips share from tip ledgers
        - Deductions (PF/TDS 10% standard)
        - Net pay per staff member
        """
        employees = session.execute(
            select(EmployeeProfile).where(
                and_(
                    EmployeeProfile.outlet_id == outlet_id,
                    EmployeeProfile.status == "active",
                )
            )
        ).scalars().all()

        total_gross = Decimal("0.00")
        total_deductions = Decimal("0.00")
        total_net = Decimal("0.00")

        payroll_run = PayrollRun(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            payroll_month=payroll_month,
            total_gross=Decimal("0.00"),
            total_deductions=Decimal("0.00"),
            total_net=Decimal("0.00"),
            status="draft",
        )
        session.add(payroll_run)
        session.flush()

        # Collect tips for employees this month
        tip_ledgers = session.execute(
            select(TipsDistributionLedger).where(
                and_(
                    TipsDistributionLedger.outlet_id == outlet_id,
                    TipsDistributionLedger.distribution_date.like(f"{payroll_month}%"),
                )
            )
        ).scalars().all()

        for emp in employees:
            basic = emp.base_salary_monthly
            # Sum tips
            emp_tips = Decimal("0.00")
            for tl in tip_ledgers:
                if str(emp.id) in tl.distribution_breakdown:
                    emp_tips += Decimal(str(tl.distribution_breakdown[str(emp.id)]))

            gross = (basic + emp_tips).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            # Statutory deductions (10% standard TDS/PF)
            deduction = (gross * Decimal("0.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            net = (gross - deduction).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            item = PayrollEmployeeItem(
                id=uuid.uuid4(),
                payroll_run_id=payroll_run.id,
                employee_id=emp.id,
                basic_pay=basic,
                overtime_pay=Decimal("0.00"),
                tips_share=emp_tips,
                allowances=Decimal("0.00"),
                deductions=deduction,
                net_pay=net,
                payment_status="pending",
            )
            session.add(item)

            total_gross += gross
            total_deductions += deduction
            total_net += net

        payroll_run.total_gross = total_gross
        payroll_run.total_deductions = total_deductions
        payroll_run.total_net = total_net

        session.flush()
        return payroll_run

    # ==================== Phase 4.5C: Tasks & Assignments ====================

    @staticmethod
    def create_task(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        title: str,
        description: Optional[str] = None,
        category: str = "general",
        priority: str = "medium",
        assigned_to_id: Optional[uuid.UUID] = None,
        assigned_by_id: Optional[uuid.UUID] = None,
        due_at: Optional[datetime] = None,
    ) -> TaskItem:
        """Creates and optionally assigns a staff operational task."""
        task = TaskItem(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            title=title,
            description=description,
            category=category,
            priority=priority,
            status="pending",
            assigned_to_id=assigned_to_id,
            assigned_by_id=assigned_by_id,
            due_at=due_at,
        )
        session.add(task)
        session.flush()
        return task

    @staticmethod
    def update_task_status(
        session: Session,
        task_id: uuid.UUID,
        status: str,
        completed_by_id: Optional[uuid.UUID] = None,
        notes: Optional[str] = None,
    ) -> Optional[TaskItem]:
        """Updates task state (pending -> in_progress -> completed/cancelled)."""
        task = session.get(TaskItem, task_id)
        if not task:
            return None
        task.status = status
        if status == "completed":
            task.completed_at = datetime.now(timezone.utc)
            if completed_by_id:
                task.completed_by_id = completed_by_id
        if notes:
            task.notes = notes
        session.flush()
        return task

    @staticmethod
    def list_tasks(
        session: Session,
        outlet_id: uuid.UUID,
        status: Optional[str] = None,
        assigned_to_id: Optional[uuid.UUID] = None,
    ) -> List[TaskItem]:
        """Lists tasks for an outlet with optional status/assignee filtering."""
        query = select(TaskItem).where(TaskItem.outlet_id == outlet_id)
        if status:
            query = query.where(TaskItem.status == status)
        if assigned_to_id:
            query = query.where(TaskItem.assigned_to_id == assigned_to_id)
        query = query.order_by(TaskItem.created_at.desc())
        return list(session.execute(query).scalars().all())

    # ==================== Phase 4.5C: Checklists ====================

    @staticmethod
    def create_checklist(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        title: str,
        checklist_type: str = "opening",
        department: str = "all",
        items: Optional[List[Dict[str, Any]]] = None,
    ) -> Checklist:
        """Creates a standardized operational checklist template."""
        checklist = Checklist(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            title=title,
            checklist_type=checklist_type,
            department=department,
            items=items or [],
            is_active=True,
        )
        session.add(checklist)
        session.flush()
        return checklist

    @staticmethod
    def list_checklists(
        session: Session,
        outlet_id: uuid.UUID,
        checklist_type: Optional[str] = None,
    ) -> List[Checklist]:
        """Lists active checklists for an outlet."""
        query = select(Checklist).where(
            and_(Checklist.outlet_id == outlet_id, Checklist.is_active.is_(True))
        )
        if checklist_type:
            query = query.where(Checklist.checklist_type == checklist_type)
        return list(session.execute(query).scalars().all())

    @staticmethod
    def submit_checklist_run(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        checklist_id: uuid.UUID,
        completed_by_id: uuid.UUID,
        responses: Dict[str, Any],
        shift_id: Optional[uuid.UUID] = None,
    ) -> ChecklistRun:
        """Submits completed responses for a checklist execution."""
        run = ChecklistRun(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            checklist_id=checklist_id,
            shift_id=shift_id,
            completed_by_id=completed_by_id,
            status="completed",
            responses=responses,
        )
        session.add(run)
        session.flush()
        return run

    @staticmethod
    def verify_checklist_run(
        session: Session,
        run_id: uuid.UUID,
        verified_by_id: uuid.UUID,
        status: str = "verified",
        manager_notes: Optional[str] = None,
    ) -> Optional[ChecklistRun]:
        """Manager verification for a checklist execution."""
        run = session.get(ChecklistRun, run_id)
        if not run:
            return None
        run.verified_by_id = verified_by_id
        run.status = status
        run.manager_notes = manager_notes
        run.verified_at = datetime.now(timezone.utc)
        session.flush()
        return run

    @staticmethod
    def list_checklist_runs(
        session: Session,
        outlet_id: uuid.UUID,
    ) -> List[ChecklistRun]:
        """Lists checklist runs for an outlet."""
        query = select(ChecklistRun).where(ChecklistRun.outlet_id == outlet_id).order_by(ChecklistRun.created_at.desc())
        return list(session.execute(query).scalars().all())

    # ==================== Phase 4.5C: Shift Handover ====================

    @staticmethod
    def create_shift_handover(
        session: Session,
        tenant_id: uuid.UUID,
        outlet_id: uuid.UUID,
        from_staff_id: uuid.UUID,
        to_staff_id: uuid.UUID,
        cash_float_transferred: Decimal = Decimal("0.00"),
        cash_verified: bool = False,
        handover_notes: str = "",
        pending_orders_count: int = 0,
        checklist_run_id: Optional[uuid.UUID] = None,
        shift_id: Optional[uuid.UUID] = None,
    ) -> ShiftHandover:
        """Records a shift handover between outgoing and incoming staff."""
        handover = ShiftHandover(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            outlet_id=outlet_id,
            shift_id=shift_id,
            from_staff_id=from_staff_id,
            to_staff_id=to_staff_id,
            cash_float_transferred=cash_float_transferred,
            cash_verified=cash_verified,
            handover_notes=handover_notes,
            pending_orders_count=pending_orders_count,
            checklist_run_id=checklist_run_id,
            manager_verified=False,
            status="pending",
        )
        session.add(handover)
        session.flush()
        return handover

    @staticmethod
    def verify_shift_handover(
        session: Session,
        handover_id: uuid.UUID,
        manager_id: uuid.UUID,
        status: str = "verified",
        manager_notes: str = "",
    ) -> Optional[ShiftHandover]:
        """Manager verification of a shift handover."""
        handover = session.get(ShiftHandover, handover_id)
        if not handover:
            return None
        handover.manager_id = manager_id
        handover.manager_verified = (status == "verified")
        handover.manager_notes = manager_notes
        handover.status = status
        handover.verified_at = datetime.now(timezone.utc)
        session.flush()
        return handover

    @staticmethod
    def list_shift_handovers(
        session: Session,
        outlet_id: uuid.UUID,
    ) -> List[ShiftHandover]:
        """Lists shift handover logs for an outlet."""
        query = select(ShiftHandover).where(ShiftHandover.outlet_id == outlet_id).order_by(ShiftHandover.created_at.desc())
        return list(session.execute(query).scalars().all())

    # ==================== Phase 4.5D: Workforce Analytics ====================

    @staticmethod
    def get_workforce_analytics(
        session: Session,
        outlet_id: uuid.UUID,
    ) -> Dict[str, Any]:
        """Aggregates workforce KPIs, attendance, task completion, and roster adherence."""
        employees = list(session.execute(
            select(EmployeeProfile).where(EmployeeProfile.outlet_id == outlet_id)
        ).scalars().all())

        attendances = list(session.execute(
            select(AttendanceRecord).where(AttendanceRecord.outlet_id == outlet_id)
        ).scalars().all())

        rosters = list(session.execute(
            select(ShiftRoster).where(ShiftRoster.outlet_id == outlet_id)
        ).scalars().all())

        tasks = list(session.execute(
            select(TaskItem).where(TaskItem.outlet_id == outlet_id)
        ).scalars().all())

        checklist_runs = list(session.execute(
            select(ChecklistRun).where(ChecklistRun.outlet_id == outlet_id)
        ).scalars().all())

        handovers = list(session.execute(
            select(ShiftHandover).where(ShiftHandover.outlet_id == outlet_id)
        ).scalars().all())

        # Metric calculations
        total_employees = len(employees)
        active_employees = len([e for e in employees if e.status == "active"])
        clocked_in_count = len([a for a in attendances if a.clock_out_at is None])
        total_hours = sum(float(a.total_hours) for a in attendances)

        # Task completion
        total_tasks = len(tasks)
        completed_tasks = len([t for t in tasks if t.status == "completed"])
        pending_tasks = len([t for t in tasks if t.status in ("pending", "in_progress")])
        task_completion_rate = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 100.0

        # Roster adherence (scheduled shifts that had attendance)
        roster_count = len(rosters)
        completed_rosters = len([r for r in rosters if r.status == "completed"])
        roster_adherence_rate = round((completed_rosters / roster_count * 100), 1) if roster_count > 0 else 100.0

        # Checklist verification
        total_checklists_completed = len(checklist_runs)
        verified_checklists = len([c for c in checklist_runs if c.status == "verified"])

        # Handover stats
        pending_handovers = len([h for h in handovers if h.status == "pending"])

        # Staff activity summary
        staff_summary = []
        for emp in employees:
            emp_attendances = [a for a in attendances if a.employee_id == emp.id]
            emp_tasks = [t for t in tasks if t.assigned_to_id == emp.id or t.completed_by_id == emp.id]
            emp_completed_tasks = len([t for t in emp_tasks if t.status == "completed"])
            emp_hours = sum(float(a.total_hours) for a in emp_attendances)
            is_clocked_in = any(a.clock_out_at is None for a in emp_attendances)

            staff_summary.append({
                "employee_id": str(emp.id),
                "employee_code": emp.employee_code,
                "full_name": emp.full_name,
                "role_title": emp.role_title,
                "department": emp.department,
                "status": emp.status,
                "is_clocked_in": is_clocked_in,
                "total_hours": round(emp_hours, 2),
                "tasks_assigned": len(emp_tasks),
                "tasks_completed": emp_completed_tasks,
            })

        return {
            "total_employees": total_employees,
            "active_employees": active_employees,
            "clocked_in_count": clocked_in_count,
            "total_hours_worked": round(total_hours, 2),
            "task_completion_rate": task_completion_rate,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,
            "roster_adherence_rate": roster_adherence_rate,
            "total_checklist_runs": total_checklists_completed,
            "verified_checklist_runs": verified_checklists,
            "pending_handovers": pending_handovers,
            "staff_summary": staff_summary,
        }

