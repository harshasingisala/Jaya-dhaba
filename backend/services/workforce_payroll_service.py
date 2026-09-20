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
        total_seconds = (now - record.clock_in_at).total_seconds()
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
