import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import WorkforceCommandCenter from '../WorkforceCommandCenter';
import api from '../../../../api';

vi.mock('../../../../api', () => ({
  default: {
    getWorkforceAnalytics: vi.fn(),
    getWorkforceEmployees: vi.fn(),
    getWorkforceTasks: vi.fn(),
    getWorkforceChecklists: vi.fn(),
    getChecklistRuns: vi.fn(),
    getShiftHandovers: vi.fn(),
    getWorkforceRoster: vi.fn(),
    getWorkforceAttendance: vi.fn(),
    getWorkforcePayrollRuns: vi.fn(),
    getWorkforceTipPools: vi.fn(),
    registerWorkforceEmployee: vi.fn(),
    scheduleWorkforceRoster: vi.fn(),
    clockInWorkforce: vi.fn(),
    clockOutWorkforce: vi.fn(),
    executeWorkforcePayroll: vi.fn(),
    calculateWorkforceTipPool: vi.fn(),
    createWorkforceTask: vi.fn(),
    updateWorkforceTask: vi.fn(),
    createWorkforceChecklist: vi.fn(),
    submitChecklistRun: vi.fn(),
    verifyChecklistRun: vi.fn(),
    createShiftHandover: vi.fn(),
    verifyShiftHandover: vi.fn(),
  },
}));

describe('Phase 4.6 - WorkforceCommandCenter', () => {
  const mockEmployees = [
    {
      id: 'emp-1',
      full_name: 'Rajesh Sharma',
      employee_code: 'EMP-001',
      role_title: 'Head Chef',
      department: 'kitchen',
      is_clocked_in: false,
      total_hours: 42.5,
      tasks_completed: 12,
      tasks_assigned: 14,
      status: 'Active',
    },
    {
      id: 'emp-2',
      full_name: 'Pooja Nair',
      employee_code: 'EMP-002',
      role_title: 'Floor Captain',
      department: 'floor',
      is_clocked_in: true,
      total_hours: 38.0,
      tasks_completed: 9,
      tasks_assigned: 10,
      status: 'Active',
    },
  ];

  const mockRosters = [
    {
      id: 'ros-1',
      employee_name: 'Rajesh Sharma',
      roster_date: '2026-10-20',
      shift_type: 'morning',
      start_time: '09:00:00',
      end_time: '17:00:00',
      status: 'scheduled',
    },
  ];

  const mockAttendance = [
    {
      id: 'att-2',
      employee_id: 'emp-2',
      employee_name: 'Pooja Nair',
      clock_in_at: '2026-10-20T09:15:00Z',
      clock_out_at: null,
      total_hours: 0,
      status: 'present',
    },
  ];

  const mockPayrollRuns = [
    {
      id: 'pr-1',
      payroll_month: '2026-09',
      processed_at: '2026-09-30T18:00:00Z',
      items: [{ id: 'item-1' }, { id: 'item-2' }],
      total_gross: 85000,
      total_deductions: 5000,
      total_net: 80000,
      status: 'approved',
    },
  ];

  const mockTipPools = [
    {
      id: 'tp-1',
      distribution_date: '2026-10-19',
      distribution_method: 'equal_split',
      total_tips_collected: 4500,
      distribution_breakdown: { 'emp-1': 2250, 'emp-2': 2250 },
      payout_status: 'disbursed',
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    api.getWorkforceAnalytics.mockResolvedValue({
      active_employees: 2,
      clocked_in_count: 1,
      task_completion_rate: 92,
      completed_tasks: 21,
      total_tasks: 24,
      roster_adherence_rate: 96,
      total_hours_worked: 80.5,
      verified_checklist_runs: 5,
      total_checklist_runs: 5,
    });
    api.getWorkforceEmployees.mockResolvedValue({ employees: mockEmployees });
    api.getWorkforceTasks.mockResolvedValue({ tasks: [] });
    api.getWorkforceChecklists.mockResolvedValue({ checklists: [] });
    api.getChecklistRuns.mockResolvedValue({ checklist_runs: [] });
    api.getShiftHandovers.mockResolvedValue({ handovers: [] });
    api.getWorkforceRoster.mockResolvedValue({ rosters: mockRosters });
    api.getWorkforceAttendance.mockResolvedValue({ attendance: mockAttendance });
    api.getWorkforcePayrollRuns.mockResolvedValue({ payroll_runs: mockPayrollRuns });
    api.getWorkforceTipPools.mockResolvedValue({ tip_ledgers: mockTipPools });
  });

  it('renders Workforce Command Center with live analytics and staff table', async () => {
    render(<WorkforceCommandCenter />);

    expect(screen.getByText(/Workforce Command Center/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('Rajesh Sharma')).toBeInTheDocument();
      expect(screen.getByText('Pooja Nair')).toBeInTheDocument();
    });
  });

  it('switches to Shift Rosters & Attendance tab and performs staff clock-in', async () => {
    api.clockInWorkforce.mockResolvedValue({ status: 'clocked_in', attendance: { id: 'att-new' } });

    render(<WorkforceCommandCenter />);

    const rosterTab = screen.getByRole('button', { name: /Shift Rosters & Attendance/i });
    fireEvent.click(rosterTab);

    await waitFor(() => {
      expect(screen.getByText('Live Staff Presence & Clock-In Actions')).toBeInTheDocument();
      expect(screen.getByText('Scheduled Shift Rosters')).toBeInTheDocument();
      expect(screen.getByText('2026-10-20')).toBeInTheDocument();
    });

    // Rajesh Sharma is not clocked in -> Click Clock In
    const clockInButtons = screen.getAllByRole('button', { name: /^Clock In$/i });
    expect(clockInButtons.length).toBeGreaterThan(0);
    fireEvent.click(clockInButtons[0]);

    await waitFor(() => {
      expect(api.clockInWorkforce).toHaveBeenCalledWith({ employee_id: 'emp-1' });
    });
  });

  it('switches to Payroll Runs & Tips tab and renders monthly batches and tip distributions', async () => {
    render(<WorkforceCommandCenter />);

    const payrollTab = screen.getByRole('button', { name: /Payroll Runs & Tips/i });
    fireEvent.click(payrollTab);

    await waitFor(() => {
      expect(screen.getByText('Automated Payroll & Tip Distribution')).toBeInTheDocument();
      expect(screen.getByText('2026-09')).toBeInTheDocument();
      expect(screen.getByText('2026-10-19')).toBeInTheDocument();
      expect(screen.getByText(/80,000/)).toBeInTheDocument();
      expect(screen.getByText(/4,500/)).toBeInTheDocument();
    });
  });

  it('opens and executes monthly payroll modal', async () => {
    api.executeWorkforcePayroll.mockResolvedValue({
      status: 'processed',
      payroll_run: { id: 'pr-new', payroll_month: '2026-10' },
    });

    render(<WorkforceCommandCenter />);

    const payrollTab = screen.getByRole('button', { name: /Payroll Runs & Tips/i });
    fireEvent.click(payrollTab);

    const executeBtn = await screen.findByRole('button', { name: /^Execute Monthly Payroll$/i });
    fireEvent.click(executeBtn);

    expect(screen.getByText('Run Monthly Payroll Batch')).toBeInTheDocument();

    const submitBtn = screen.getByRole('button', { name: /^Execute Batch$/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(api.executeWorkforcePayroll).toHaveBeenCalled();
    });
  });
});
