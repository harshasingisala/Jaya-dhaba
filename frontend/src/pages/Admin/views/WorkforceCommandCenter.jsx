import React, { useState, useEffect, useCallback } from 'react';
import { 
  Users, 
  CheckSquare, 
  Clock, 
  ArrowRightLeft, 
  TrendingUp, 
  Plus, 
  CheckCircle2, 
  AlertCircle, 
  ShieldCheck, 
  Calendar, 
  DollarSign, 
  Briefcase, 
  FileText, 
  Sparkles,
  RefreshCw,
  Search,
  Filter,
  Check,
  X,
  UserCheck,
  UserPlus,
  PlayCircle,
  Award
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

export default function WorkforceCommandCenter() {
  const { show: toast } = useToast();
  const [activeTab, setActiveTab] = useState('analytics'); // 'analytics' | 'roster' | 'tasks' | 'checklists' | 'handover' | 'payroll'
  const [loading, setLoading] = useState(true);

  // Analytics & Staff Data
  const [analytics, setAnalytics] = useState(null);
  const [employees, setEmployees] = useState([]);

  // Roster & Attendance State
  const [rosters, setRosters] = useState([]);
  const [attendance, setAttendance] = useState([]);
  const [newRosterModalOpen, setNewRosterModalOpen] = useState(false);
  const [rosterEmployeeId, setRosterEmployeeId] = useState('');
  const [rosterDate, setRosterDate] = useState(new Date().toISOString().split('T')[0]);
  const [rosterStartTime, setRosterStartTime] = useState('09:00:00');
  const [rosterEndTime, setRosterEndTime] = useState('17:00:00');
  const [rosterShiftType, setRosterShiftType] = useState('morning');

  // Employee Registration State
  const [newEmployeeModalOpen, setNewEmployeeModalOpen] = useState(false);
  const [empFullName, setEmpFullName] = useState('');
  const [empCode, setEmpCode] = useState('');
  const [empRole, setEmpRole] = useState('Floor Captain');
  const [empDept, setEmpDept] = useState('floor');
  const [empType, setEmpType] = useState('full_time');
  const [empSalary, setEmpSalary] = useState('25000');
  const [empRate, setEmpRate] = useState('150');

  // Payroll & Tips State
  const [payrollRuns, setPayrollRuns] = useState([]);
  const [tipPools, setTipPools] = useState([]);
  const [newPayrollModalOpen, setNewPayrollModalOpen] = useState(false);
  const [payrollMonth, setPayrollMonth] = useState(new Date().toISOString().slice(0, 7));
  const [newTipPoolModalOpen, setNewTipPoolModalOpen] = useState(false);
  const [tipDate, setTipDate] = useState(new Date().toISOString().split('T')[0]);
  const [tipTotal, setTipTotal] = useState('5000');
  const [tipMethod, setTipMethod] = useState('equal_split');

  // Tasks State
  const [tasks, setTasks] = useState([]);
  const [taskFilter, setTaskFilter] = useState('all');
  const [newTaskModalOpen, setNewTaskModalOpen] = useState(false);
  const [newTaskTitle, setNewTaskTitle] = useState('');
  const [newTaskDesc, setNewTaskDesc] = useState('');
  const [newTaskCat, setNewTaskCat] = useState('kitchen');
  const [newTaskPriority, setNewTaskPriority] = useState('medium');
  const [newTaskAssignee, setNewTaskAssignee] = useState('');

  // Checklists State
  const [checklists, setChecklists] = useState([]);
  const [checklistRuns, setChecklistRuns] = useState([]);
  const [activeRunModal, setActiveRunModal] = useState(null);
  const [runResponses, setRunResponses] = useState({});
  const [newChecklistModalOpen, setNewChecklistModalOpen] = useState(false);
  const [newClTitle, setNewClTitle] = useState('');
  const [newClType, setNewClType] = useState('opening');
  const [newClDept, setNewClDept] = useState('kitchen');
  const [newClItemText, setNewClItemText] = useState('');
  const [newClItems, setNewClItems] = useState([]);

  // Shift Handover State
  const [handovers, setHandovers] = useState([]);
  const [newHandoverModalOpen, setNewHandoverModalOpen] = useState(false);
  const [handoverFrom, setHandoverFrom] = useState('');
  const [handoverTo, setHandoverTo] = useState('');
  const [handoverFloat, setHandoverFloat] = useState('2000');
  const [handoverCashVerified, setHandoverCashVerified] = useState(false);
  const [handoverPendingOrders, setHandoverPendingOrders] = useState(0);
  const [handoverNotes, setHandoverNotes] = useState('');

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      const [anRes, empRes, tasksRes, clRes, runsRes, hoRes, rosRes, attRes, payRes, tipRes] = await Promise.all([
        api.getWorkforceAnalytics().catch(() => null),
        api.getWorkforceEmployees().catch(() => ({ employees: [] })),
        api.getWorkforceTasks().catch(() => ({ tasks: [] })),
        api.getWorkforceChecklists().catch(() => ({ checklists: [] })),
        api.getChecklistRuns().catch(() => ({ checklist_runs: [] })),
        api.getShiftHandovers().catch(() => ({ handovers: [] })),
        api.getWorkforceRoster().catch(() => ({ rosters: [] })),
        api.getWorkforceAttendance().catch(() => ({ attendance: [] })),
        api.getWorkforcePayrollRuns().catch(() => ({ payroll_runs: [] })),
        api.getWorkforceTipPools().catch(() => ({ tip_ledgers: [] }))
      ]);

      if (anRes) setAnalytics(anRes);
      if (empRes?.employees) setEmployees(empRes.employees);
      if (tasksRes?.tasks) setTasks(tasksRes.tasks);
      if (clRes?.checklists) setChecklists(clRes.checklists);
      if (runsRes?.checklist_runs) setChecklistRuns(runsRes.checklist_runs);
      if (hoRes?.handovers) setHandovers(hoRes.handovers);
      if (rosRes?.rosters) setRosters(rosRes.rosters);
      if (attRes?.attendance) setAttendance(attRes.attendance);
      if (payRes?.payroll_runs) setPayrollRuns(payRes.payroll_runs);
      if (tipRes?.tip_ledgers) setTipPools(tipRes.tip_ledgers);
    } catch (err) {
      console.error(err);
      toast('Failed to load workforce operations data', 'error');
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Handle Employee Registration
  const handleRegisterEmployee = async (e) => {
    e.preventDefault();
    if (!empFullName.trim()) {
      toast('Employee name is required', 'error');
      return;
    }
    try {
      const res = await api.registerWorkforceEmployee({
        full_name: empFullName.trim(),
        employee_code: empCode.trim() || undefined,
        role_title: empRole,
        department: empDept,
        employment_type: empType,
        base_salary_monthly: empSalary,
        hourly_rate: empRate
      });
      if (res?.employee) {
        toast(`Registered employee: ${res.employee.full_name}`, 'success');
        setNewEmployeeModalOpen(false);
        setEmpFullName('');
        setEmpCode('');
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to register employee', 'error');
    }
  };

  // Handle Shift Rostering
  const handleScheduleRoster = async (e) => {
    e.preventDefault();
    if (!rosterEmployeeId) {
      toast('Select an employee to schedule', 'error');
      return;
    }
    try {
      const res = await api.scheduleWorkforceRoster({
        employee_id: rosterEmployeeId,
        roster_date: rosterDate,
        start_time: rosterStartTime,
        end_time: rosterEndTime,
        shift_type: rosterShiftType
      });
      if (res?.roster) {
        toast('Shift roster scheduled successfully', 'success');
        setNewRosterModalOpen(false);
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to schedule roster', 'error');
    }
  };

  // Handle Clock In
  const handleClockIn = async (employeeId) => {
    try {
      await api.clockInWorkforce({ employee_id: employeeId });
      toast('Staff member clocked in', 'success');
      loadData();
    } catch (err) {
      toast(err.message || 'Clock-in failed', 'error');
    }
  };

  // Handle Clock Out
  const handleClockOut = async (attendanceId) => {
    try {
      await api.clockOutWorkforce({ attendance_id: attendanceId });
      toast('Staff member clocked out', 'success');
      loadData();
    } catch (err) {
      toast(err.message || 'Clock-out failed', 'error');
    }
  };

  // Handle Monthly Payroll Execution
  const handleExecutePayroll = async (e) => {
    e.preventDefault();
    try {
      const res = await api.executeWorkforcePayroll({ payroll_month: payrollMonth });
      if (res?.payroll_run) {
        toast(`Payroll batch for ${payrollMonth} executed successfully`, 'success');
        setNewPayrollModalOpen(false);
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to execute payroll', 'error');
    }
  };

  // Handle Tip Pool Calculation
  const handleCalculateTipPool = async (e) => {
    e.preventDefault();
    try {
      const res = await api.calculateWorkforceTipPool({
        date: tipDate,
        total_tips: tipTotal,
        method: tipMethod
      });
      if (res?.tip_ledger) {
        toast(`Tip pool of ₹${tipTotal} calculated and distributed`, 'success');
        setNewTipPoolModalOpen(false);
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to calculate tip pool', 'error');
    }
  };

  // Handle Task Creation
  const handleCreateTask = async (e) => {
    e.preventDefault();
    if (!newTaskTitle.trim()) {
      toast('Please provide a task title', 'error');
      return;
    }
    try {
      const res = await api.createWorkforceTask({
        title: newTaskTitle.trim(),
        description: newTaskDesc.trim(),
        category: newTaskCat,
        priority: newTaskPriority,
        assigned_to_id: newTaskAssignee || null,
      });
      if (res?.task) {
        toast('Operational task dispatched', 'success');
        setNewTaskModalOpen(false);
        setNewTaskTitle('');
        setNewTaskDesc('');
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to create task', 'error');
    }
  };

  // Handle Complete Task
  const handleCompleteTask = async (taskId) => {
    try {
      await api.updateWorkforceTask(taskId, { status: 'completed' });
      toast('Task marked as completed', 'success');
      loadData();
    } catch (err) {
      toast(err.message || 'Failed to update task', 'error');
    }
  };

  // Handle Add Checklist Item in builder
  const handleAddClItem = () => {
    if (!newClItemText.trim()) return;
    setNewClItems([...newClItems, { id: `item-${Date.now()}`, title: newClItemText.trim(), required: true }]);
    setNewClItemText('');
  };

  // Handle Create Checklist Template
  const handleCreateChecklist = async (e) => {
    e.preventDefault();
    if (!newClTitle.trim() || newClItems.length === 0) {
      toast('Title and at least one checklist step are required', 'error');
      return;
    }
    try {
      const res = await api.createWorkforceChecklist({
        title: newClTitle.trim(),
        checklist_type: newClType,
        department: newClDept,
        items: newClItems,
      });
      if (res?.checklist) {
        toast('Standardized checklist template published', 'success');
        setNewChecklistModalOpen(false);
        setNewClTitle('');
        setNewClItems([]);
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to create checklist', 'error');
    }
  };

  // Handle Submit Checklist Run
  const handleSubmitChecklistRun = async () => {
    if (!activeRunModal || employees.length === 0) return;
    const staffId = employees[0]?.id;
    try {
      await api.submitChecklistRun({
        checklist_id: activeRunModal.id,
        completed_by_id: staffId,
        responses: runResponses,
      });
      toast('Checklist completed and filed for manager verification', 'success');
      setActiveRunModal(null);
      setRunResponses({});
      loadData();
    } catch (err) {
      toast(err.message || 'Failed to submit checklist execution', 'error');
    }
  };

  // Handle Manager Verify Checklist Run
  const handleVerifyChecklistRun = async (runId) => {
    try {
      await api.verifyChecklistRun(runId, { status: 'verified', manager_notes: 'Verified OK' });
      toast('Checklist execution approved and locked into audit trail', 'success');
      loadData();
    } catch (err) {
      toast(err.message || 'Verification failed', 'error');
    }
  };

  // Handle Create Shift Handover
  const handleCreateHandover = async (e) => {
    e.preventDefault();
    if (!handoverFrom || !handoverTo) {
      toast('Select outgoing and incoming staff', 'error');
      return;
    }
    try {
      const res = await api.createShiftHandover({
        from_staff_id: handoverFrom,
        to_staff_id: handoverTo,
        cash_float_transferred: handoverFloat,
        cash_verified: handoverCashVerified,
        handover_notes: handoverNotes,
        pending_orders_count: Number(handoverPendingOrders) || 0,
      });
      if (res?.handover) {
        toast('Shift handover registered and queued for manager sign-off', 'success');
        setNewHandoverModalOpen(false);
        setHandoverNotes('');
        loadData();
      }
    } catch (err) {
      toast(err.message || 'Failed to create handover', 'error');
    }
  };

  // Handle Verify Handover
  const handleVerifyHandover = async (hoId) => {
    try {
      await api.verifyShiftHandover(hoId, { status: 'verified', manager_notes: 'Manager verified float & station handover' });
      toast('Shift handover verified and finalized', 'success');
      loadData();
    } catch (err) {
      toast(err.message || 'Verification failed', 'error');
    }
  };

  const filteredTasks = tasks.filter((t) => {
    if (taskFilter === 'all') return true;
    return t.status === taskFilter;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-widest bg-heritage-gold/10 text-heritage-gold border border-heritage-gold/20">
              Phase 4.6 Workforce & Payroll
            </span>
            <span className="text-xs text-heritage-espresso/50">• Shift Rosters, Clock-In & Payroll Automation</span>
          </div>
          <h1 className="text-2xl font-serif italic font-bold text-heritage-espresso mt-1">
            Workforce Command Center
          </h1>
          <p className="text-xs text-heritage-espresso/70 mt-0.5">
            Shift scheduling, biometric/PIN attendance, operational tasks, checklists, handover & monthly payroll runs.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setNewEmployeeModalOpen(true)}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold hover:opacity-95 transition-opacity"
          >
            <UserPlus size={14} />
            <span>Add Staff Profile</span>
          </button>
          <button
            onClick={loadData}
            className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-heritage-stone/40 border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/60 transition-colors"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>Sync Live</span>
          </button>
        </div>
      </div>

      {/* Tabs Navigation */}
      <div className="flex flex-wrap items-center gap-2 border-b border-heritage-espresso/10 pb-2">
        <button
          onClick={() => setActiveTab('analytics')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeTab === 'analytics'
              ? 'bg-heritage-espresso text-heritage-gold shadow-xs'
              : 'text-heritage-espresso/70 hover:bg-heritage-stone/40'
          }`}
        >
          <TrendingUp size={14} />
          <span>Workforce Analytics</span>
        </button>

        <button
          onClick={() => setActiveTab('roster')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeTab === 'roster'
              ? 'bg-heritage-espresso text-heritage-gold shadow-xs'
              : 'text-heritage-espresso/70 hover:bg-heritage-stone/40'
          }`}
        >
          <Calendar size={14} />
          <span>Shift Rosters & Attendance ({rosters.length})</span>
        </button>

        <button
          onClick={() => setActiveTab('payroll')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeTab === 'payroll'
              ? 'bg-heritage-espresso text-heritage-gold shadow-xs'
              : 'text-heritage-espresso/70 hover:bg-heritage-stone/40'
          }`}
        >
          <DollarSign size={14} />
          <span>Payroll Runs & Tips ({payrollRuns.length})</span>
        </button>

        <button
          onClick={() => setActiveTab('tasks')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeTab === 'tasks'
              ? 'bg-heritage-espresso text-heritage-gold shadow-xs'
              : 'text-heritage-espresso/70 hover:bg-heritage-stone/40'
          }`}
        >
          <CheckSquare size={14} />
          <span>Daily Tasks ({tasks.filter(t => t.status === 'pending').length} open)</span>
        </button>

        <button
          onClick={() => setActiveTab('checklists')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeTab === 'checklists'
              ? 'bg-heritage-espresso text-heritage-gold shadow-xs'
              : 'text-heritage-espresso/70 hover:bg-heritage-stone/40'
          }`}
        >
          <FileText size={14} />
          <span>Checklists & Hygiene</span>
        </button>

        <button
          onClick={() => setActiveTab('handover')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeTab === 'handover'
              ? 'bg-heritage-espresso text-heritage-gold shadow-xs'
              : 'text-heritage-espresso/70 hover:bg-heritage-stone/40'
          }`}
        >
          <ArrowRightLeft size={14} />
          <span>Shift Handover ({handovers.filter(h => h.status === 'pending').length} pending)</span>
        </button>
      </div>

      {/* TAB 1: WORKFORCE ANALYTICS & STAFF LEADERBOARD */}
      {activeTab === 'analytics' && (
        <div className="space-y-6">
          {/* KPI Cards Grid */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs">
              <div className="flex items-center justify-between text-heritage-espresso/60 mb-2">
                <span className="text-[10px] font-black uppercase tracking-wider">Active Staff</span>
                <Users size={16} className="text-heritage-gold" />
              </div>
              <div className="text-2xl font-serif font-bold text-heritage-espresso">
                {analytics?.active_employees || employees.length || 0}
              </div>
              <div className="text-[10px] text-emerald-600 font-bold mt-1">
                {analytics?.clocked_in_count || 0} currently clocked in
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs">
              <div className="flex items-center justify-between text-heritage-espresso/60 mb-2">
                <span className="text-[10px] font-black uppercase tracking-wider">Task Completion</span>
                <CheckSquare size={16} className="text-emerald-600" />
              </div>
              <div className="text-2xl font-serif font-bold text-heritage-espresso">
                {analytics?.task_completion_rate || 100}%
              </div>
              <div className="text-[10px] text-heritage-espresso/60 font-bold mt-1">
                {analytics?.completed_tasks || 0} of {analytics?.total_tasks || 0} resolved
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs">
              <div className="flex items-center justify-between text-heritage-espresso/60 mb-2">
                <span className="text-[10px] font-black uppercase tracking-wider">Roster Adherence</span>
                <Calendar size={16} className="text-amber-600" />
              </div>
              <div className="text-2xl font-serif font-bold text-heritage-espresso">
                {analytics?.roster_adherence_rate || 100}%
              </div>
              <div className="text-[10px] text-heritage-espresso/60 font-bold mt-1">
                {analytics?.total_hours_worked || 0} total logged hours
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs">
              <div className="flex items-center justify-between text-heritage-espresso/60 mb-2">
                <span className="text-[10px] font-black uppercase tracking-wider">Checklist Audits</span>
                <ShieldCheck size={16} className="text-indigo-600" />
              </div>
              <div className="text-2xl font-serif font-bold text-heritage-espresso">
                {analytics?.verified_checklist_runs || 0} / {analytics?.total_checklist_runs || 0}
              </div>
              <div className="text-[10px] text-heritage-espresso/60 font-bold mt-1">
                Verified by Shift In-Charge
              </div>
            </div>
          </div>

          {/* Staff Roster & Activity Table */}
          <div className="bg-white rounded-2xl border border-heritage-espresso/10 p-6 shadow-xs">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-bold text-heritage-espresso">Staff Roster & Live Attribution</h2>
                <p className="text-xs text-heritage-espresso/60">Shift presence, assigned tasks & logged hours.</p>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-heritage-espresso/10 text-heritage-espresso/50 font-black uppercase tracking-wider text-[9px]">
                    <th className="pb-3">Employee</th>
                    <th className="pb-3">Role & Dept</th>
                    <th className="pb-3">Clock-In State</th>
                    <th className="pb-3">Logged Hours</th>
                    <th className="pb-3">Tasks Completed</th>
                    <th className="pb-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-heritage-espresso/5">
                  {(analytics?.staff_summary || employees).map((emp) => (
                    <tr key={emp.employee_id || emp.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3.5 font-bold text-heritage-espresso">
                        <div className="flex items-center gap-2">
                          <div className="w-7 h-7 rounded-full bg-heritage-espresso/10 flex items-center justify-center font-bold text-[10px] text-heritage-espresso">
                            {(emp.full_name || 'S').charAt(0)}
                          </div>
                          <div>
                            <div>{emp.full_name}</div>
                            <div className="text-[9px] text-heritage-espresso/40 font-mono">{emp.employee_code}</div>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5">
                        <div className="font-medium text-heritage-espresso">{emp.role_title}</div>
                        <div className="text-[9px] text-heritage-espresso/50 uppercase">{emp.department || 'Operations'}</div>
                      </td>
                      <td className="py-3.5">
                        {emp.is_clocked_in ? (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider bg-emerald-50 text-emerald-700 border border-emerald-200">
                            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                            Clocked In
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider bg-heritage-stone/40 text-heritage-espresso/50 border border-heritage-espresso/10">
                            Off Duty
                          </span>
                        )}
                      </td>
                      <td className="py-3.5 font-mono font-bold text-heritage-espresso">
                        {emp.total_hours || 0} hrs
                      </td>
                      <td className="py-3.5">
                        <span className="font-bold text-heritage-espresso">{emp.tasks_completed || 0}</span>
                        <span className="text-heritage-espresso/40 text-[10px]"> / {emp.tasks_assigned || 0}</span>
                      </td>
                      <td className="py-3.5">
                        <span className="px-2 py-0.5 rounded-md text-[9px] font-bold uppercase bg-emerald-100/50 text-emerald-800">
                          {emp.status || 'Active'}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {(!analytics?.staff_summary || analytics.staff_summary.length === 0) && employees.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-heritage-espresso/40">
                        No workforce staff profiles registered yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: SHIFT ROSTERS & ATTENDANCE */}
      {activeTab === 'roster' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-bold text-heritage-espresso">Shift Rosters & Live Attendance</h2>
              <p className="text-xs text-heritage-espresso/60">Schedule station rosters and trigger PIN/biometric clock-ins.</p>
            </div>
            <button
              onClick={() => setNewRosterModalOpen(true)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold shadow-sm hover:opacity-90 transition-opacity"
            >
              <Plus size={14} />
              <span>Schedule Shift</span>
            </button>
          </div>

          {/* Quick Staff Clock-In / Clock-Out Grid */}
          <div className="bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
            <h3 className="font-bold text-sm text-heritage-espresso mb-3">Live Staff Presence & Clock-In Actions</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {employees.map((emp) => {
                const openAttendance = attendance.find(a => a.employee_id === emp.id && !a.clock_out_at);
                const isClockedIn = !!openAttendance;
                return (
                  <div key={emp.id} className="p-4 rounded-xl border border-heritage-espresso/10 flex items-center justify-between bg-heritage-stone/10">
                    <div>
                      <div className="font-bold text-xs text-heritage-espresso">{emp.full_name}</div>
                      <div className="text-[10px] text-heritage-espresso/60">{emp.role_title} • {emp.employee_code}</div>
                      <div className="mt-1">
                        {isClockedIn ? (
                          <span className="text-[9px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                            Active since {new Date(openAttendance.clock_in_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </span>
                        ) : (
                          <span className="text-[9px] font-medium text-heritage-espresso/50">Off Shift</span>
                        )}
                      </div>
                    </div>
                    <div>
                      {isClockedIn ? (
                        <button
                          onClick={() => handleClockOut(openAttendance.id)}
                          className="px-3 py-1.5 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 text-[10px] font-bold border border-red-200 transition-colors"
                        >
                          Clock Out
                        </button>
                      ) : (
                        <button
                          onClick={() => handleClockIn(emp.id)}
                          className="px-3 py-1.5 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-700 text-[10px] font-bold border border-emerald-200 transition-colors"
                        >
                          Clock In
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
              {employees.length === 0 && (
                <div className="col-span-full py-8 text-center text-heritage-espresso/40 text-xs">
                  No employees registered. Click "Add Staff Profile" above.
                </div>
              )}
            </div>
          </div>

          {/* Scheduled Shift Rosters Table */}
          <div className="bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
            <h3 className="font-bold text-sm text-heritage-espresso mb-3">Scheduled Shift Rosters</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-heritage-espresso/10 text-heritage-espresso/50 font-black uppercase tracking-wider text-[9px]">
                    <th className="pb-3">Date</th>
                    <th className="pb-3">Employee</th>
                    <th className="pb-3">Shift Type</th>
                    <th className="pb-3">Timings</th>
                    <th className="pb-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-heritage-espresso/5">
                  {rosters.map((r) => (
                    <tr key={r.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3 font-mono font-bold text-heritage-espresso">{r.roster_date}</td>
                      <td className="py-3 font-bold text-heritage-espresso">{r.employee_name || 'Staff Member'}</td>
                      <td className="py-3">
                        <span className="px-2 py-0.5 rounded-full text-[9px] font-bold uppercase bg-indigo-50 text-indigo-700 border border-indigo-200">
                          {r.shift_type}
                        </span>
                      </td>
                      <td className="py-3 font-mono text-heritage-espresso/70">{r.start_time} - {r.end_time}</td>
                      <td className="py-3">
                        <span className="px-2 py-0.5 rounded-md text-[9px] font-bold uppercase bg-emerald-50 text-emerald-700">
                          {r.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {rosters.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-heritage-espresso/40">
                        No shifts scheduled. Click "Schedule Shift" to create weekly rosters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Attendance Log Table */}
          <div className="bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
            <h3 className="font-bold text-sm text-heritage-espresso mb-3">Attendance Audit Trail</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-heritage-espresso/10 text-heritage-espresso/50 font-black uppercase tracking-wider text-[9px]">
                    <th className="pb-3">Staff Member</th>
                    <th className="pb-3">Clock In</th>
                    <th className="pb-3">Clock Out</th>
                    <th className="pb-3">Total Hours</th>
                    <th className="pb-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-heritage-espresso/5">
                  {attendance.map((att) => (
                    <tr key={att.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3 font-bold text-heritage-espresso">{att.employee_name || 'Staff Member'}</td>
                      <td className="py-3 text-heritage-espresso/70">{att.clock_in_at ? new Date(att.clock_in_at).toLocaleString('en-IN') : '-'}</td>
                      <td className="py-3 text-heritage-espresso/70">{att.clock_out_at ? new Date(att.clock_out_at).toLocaleString('en-IN') : 'Active Shift'}</td>
                      <td className="py-3 font-mono font-bold text-heritage-espresso">{att.total_hours} hrs</td>
                      <td className="py-3">
                        <span className="px-2 py-0.5 rounded-full text-[9px] font-bold uppercase bg-emerald-50 text-emerald-700">
                          {att.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {attendance.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-heritage-espresso/40">
                        No attendance logs recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: PAYROLL & TIP POOLING */}
      {activeTab === 'payroll' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-bold text-heritage-espresso">Automated Payroll & Tip Distribution</h2>
              <p className="text-xs text-heritage-espresso/60">Execute monthly salary calculations, bonuses, deductions & daily tip pools.</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setNewTipPoolModalOpen(true)}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-heritage-stone/40 border border-heritage-espresso/20 text-heritage-espresso text-xs font-bold hover:bg-heritage-stone/60 transition-colors"
              >
                <Award size={14} />
                <span>Distribute Tip Pool</span>
              </button>
              <button
                onClick={() => setNewPayrollModalOpen(true)}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold shadow-sm hover:opacity-90 transition-opacity"
              >
                <PlayCircle size={14} />
                <span>Execute Monthly Payroll</span>
              </button>
            </div>
          </div>

          {/* Monthly Payroll Runs Table */}
          <div className="bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
            <h3 className="font-bold text-sm text-heritage-espresso mb-3">Monthly Payroll Runs</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-heritage-espresso/10 text-heritage-espresso/50 font-black uppercase tracking-wider text-[9px]">
                    <th className="pb-3">Payroll Month</th>
                    <th className="pb-3">Processed At</th>
                    <th className="pb-3">Staff Breakdown</th>
                    <th className="pb-3">Total Gross</th>
                    <th className="pb-3">Deductions</th>
                    <th className="pb-3">Total Net Payout</th>
                    <th className="pb-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-heritage-espresso/5">
                  {payrollRuns.map((pr) => (
                    <tr key={pr.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3 font-mono font-bold text-heritage-espresso">{pr.payroll_month}</td>
                      <td className="py-3 text-heritage-espresso/70">{pr.processed_at ? new Date(pr.processed_at).toLocaleString('en-IN') : '-'}</td>
                      <td className="py-3 text-heritage-espresso/80">{pr.items?.length || 0} employees</td>
                      <td className="py-3 font-mono font-bold text-heritage-espresso">₹{(pr.total_gross || 0).toLocaleString('en-IN')}</td>
                      <td className="py-3 font-mono text-red-600">₹{(pr.total_deductions || 0).toLocaleString('en-IN')}</td>
                      <td className="py-3 font-mono font-bold text-emerald-700">₹{(pr.total_net || 0).toLocaleString('en-IN')}</td>
                      <td className="py-3">
                        <span className="px-2.5 py-0.5 rounded-full text-[9px] font-bold uppercase bg-emerald-50 text-emerald-800 border border-emerald-200">
                          {pr.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {payrollRuns.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-heritage-espresso/40">
                        No payroll runs executed yet. Click "Execute Monthly Payroll" to calculate staff payouts.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Tip Pool Distributions Table */}
          <div className="bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
            <h3 className="font-bold text-sm text-heritage-espresso mb-3">Tip Pool Collections & Disbursements</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-heritage-espresso/10 text-heritage-espresso/50 font-black uppercase tracking-wider text-[9px]">
                    <th className="pb-3">Distribution Date</th>
                    <th className="pb-3">Method</th>
                    <th className="pb-3">Total Tips Collected</th>
                    <th className="pb-3">Staff Allocation Breakdown</th>
                    <th className="pb-3">Payout Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-heritage-espresso/5">
                  {tipPools.map((tp) => (
                    <tr key={tp.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3 font-mono font-bold text-heritage-espresso">{tp.distribution_date}</td>
                      <td className="py-3 capitalize text-heritage-espresso/70">{tp.distribution_method?.replace('_', ' ')}</td>
                      <td className="py-3 font-mono font-bold text-heritage-gold">₹{(tp.total_tips_collected || 0).toLocaleString('en-IN')}</td>
                      <td className="py-3 text-[11px] text-heritage-espresso/80">
                        {Object.keys(tp.distribution_breakdown || {}).length} staff members credited
                      </td>
                      <td className="py-3">
                        <span className="px-2.5 py-0.5 rounded-full text-[9px] font-bold uppercase bg-indigo-50 text-indigo-700 border border-indigo-200">
                          {tp.payout_status}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {tipPools.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-heritage-espresso/40">
                        No tip distributions logged yet. Click "Distribute Tip Pool" to disburse tips.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: OPERATIONAL TASKS */}
      {activeTab === 'tasks' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              {['all', 'pending', 'in_progress', 'completed'].map((f) => (
                <button
                  key={f}
                  onClick={() => setTaskFilter(f)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold capitalize transition-all ${
                    taskFilter === f
                      ? 'bg-heritage-espresso text-heritage-gold shadow-2xs'
                      : 'bg-white border border-heritage-espresso/10 text-heritage-espresso/70 hover:bg-heritage-stone/40'
                  }`}
                >
                  {f.replace('_', ' ')}
                </button>
              ))}
            </div>

            <button
              onClick={() => setNewTaskModalOpen(true)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold shadow-sm hover:opacity-90 transition-opacity"
            >
              <Plus size={14} />
              <span>Create Task</span>
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredTasks.map((t) => (
              <div
                key={t.id}
                className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs flex flex-col justify-between hover:border-heritage-espresso/30 transition-all"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider ${
                      t.priority === 'urgent'
                        ? 'bg-red-100 text-red-700'
                        : t.priority === 'high'
                        ? 'bg-amber-100 text-amber-700'
                        : 'bg-heritage-stone/40 text-heritage-espresso/70'
                    }`}>
                      {t.priority}
                    </span>
                    <span className="text-[10px] uppercase font-bold text-heritage-espresso/40">
                      {t.category}
                    </span>
                  </div>
                  <h3 className="font-bold text-sm text-heritage-espresso">{t.title}</h3>
                  {t.description && (
                    <p className="text-xs text-heritage-espresso/60 mt-1 line-clamp-2">{t.description}</p>
                  )}
                  {t.assigned_to_name && (
                    <div className="flex items-center gap-1.5 mt-3 text-xs text-heritage-espresso/70">
                      <UserCheck size={12} className="text-heritage-gold" />
                      <span>Assigned to: <strong className="text-heritage-espresso">{t.assigned_to_name}</strong></span>
                    </div>
                  )}
                </div>

                <div className="mt-4 pt-3 border-t border-heritage-espresso/10 flex items-center justify-between">
                  <span className={`text-[10px] font-bold uppercase tracking-wider ${
                    t.status === 'completed' ? 'text-emerald-600' : 'text-amber-600'
                  }`}>
                    ● {t.status.replace('_', ' ')}
                  </span>
                  {t.status !== 'completed' && (
                    <button
                      onClick={() => handleCompleteTask(t.id)}
                      className="px-3 py-1 rounded-lg bg-emerald-50 hover:bg-emerald-100 text-emerald-800 text-[10px] font-bold border border-emerald-200 transition-colors flex items-center gap-1"
                    >
                      <Check size={12} />
                      <span>Mark Done</span>
                    </button>
                  )}
                </div>
              </div>
            ))}
            {filteredTasks.length === 0 && (
              <div className="col-span-full py-12 text-center bg-white rounded-2xl border border-heritage-espresso/10 text-heritage-espresso/40 text-xs">
                No tasks found for this filter. Click "Create Task" to assign one.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 5: CHECKLISTS & HYGIENE */}
      {activeTab === 'checklists' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-heritage-espresso">Standardized Shift Checklists</h2>
              <p className="text-xs text-heritage-espresso/60">Opening, Closing, Hygiene & Station audits.</p>
            </div>
            <button
              onClick={() => setNewChecklistModalOpen(true)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold shadow-sm"
            >
              <Plus size={14} />
              <span>Create Checklist Template</span>
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {checklists.map((cl) => (
              <div key={cl.id} className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider bg-indigo-50 text-indigo-700 border border-indigo-100">
                      {cl.checklist_type}
                    </span>
                    <span className="text-[10px] font-bold text-heritage-espresso/40 uppercase">{cl.department}</span>
                  </div>
                  <h3 className="font-bold text-sm text-heritage-espresso">{cl.title}</h3>
                  <div className="mt-3 space-y-1.5">
                    {cl.items?.slice(0, 3).map((it, idx) => (
                      <div key={it.id || idx} className="flex items-center gap-2 text-xs text-heritage-espresso/70">
                        <CheckSquare size={12} className="text-heritage-gold shrink-0" />
                        <span className="truncate">{it.title}</span>
                      </div>
                    ))}
                    {(cl.items?.length || 0) > 3 && (
                      <span className="text-[10px] text-heritage-espresso/40 italic font-medium">
                        +{(cl.items?.length || 0) - 3} more steps
                      </span>
                    )}
                  </div>
                </div>

                <div className="mt-5 pt-3 border-t border-heritage-espresso/10 flex items-center justify-between">
                  <span className="text-[10px] text-heritage-espresso/50 font-bold">
                    {cl.items?.length || 0} checklist items
                  </span>
                  <button
                    onClick={() => {
                      setActiveRunModal(cl);
                      setRunResponses({});
                    }}
                    className="px-3.5 py-1.5 rounded-xl bg-heritage-espresso text-heritage-gold font-bold text-xs hover:opacity-90 transition-opacity"
                  >
                    Execute Checklist
                  </button>
                </div>
              </div>
            ))}
            {checklists.length === 0 && (
              <div className="col-span-full py-12 text-center bg-white rounded-2xl border border-heritage-espresso/10 text-heritage-espresso/40 text-xs">
                No checklists published yet. Standardize opening/closing SOPs by creating one.
              </div>
            )}
          </div>

          <div className="bg-white p-6 rounded-2xl border border-heritage-espresso/10 shadow-xs">
            <h3 className="font-bold text-sm text-heritage-espresso mb-3">Recent Execution Submissions</h3>
            <div className="divide-y divide-heritage-espresso/5 text-xs">
              {checklistRuns.map((r) => (
                <div key={r.id} className="py-3 flex items-center justify-between">
                  <div>
                    <div className="font-bold text-heritage-espresso">{r.checklist_title || 'Operational Checklist'}</div>
                    <div className="text-[10px] text-heritage-espresso/50">
                      Completed by <strong>{r.completed_by_name}</strong> • {new Date(r.created_at).toLocaleString('en-IN')}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {r.status === 'verified' ? (
                      <span className="px-2.5 py-0.5 rounded-full text-[9px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                        Verified by Manager
                      </span>
                    ) : (
                      <button
                        onClick={() => handleVerifyChecklistRun(r.id)}
                        className="px-3 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 text-[10px] font-bold"
                      >
                        Manager Verify
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {checklistRuns.length === 0 && (
                <div className="py-4 text-center text-heritage-espresso/40">No checklist runs executed yet.</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 6: SHIFT HANDOVER */}
      {activeTab === 'handover' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-heritage-espresso">Shift Handover & Reconciliation</h2>
              <p className="text-xs text-heritage-espresso/60">
                Outgoing cashier to incoming cashier cash count, table state, and manager sign-off.
              </p>
            </div>
            <button
              onClick={() => setNewHandoverModalOpen(true)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold shadow-sm"
            >
              <Plus size={14} />
              <span>Record Shift Handover</span>
            </button>
          </div>

          <div className="space-y-3">
            {handovers.map((ho) => (
              <div key={ho.id} className="bg-white p-5 rounded-2xl border border-heritage-espresso/10 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-heritage-espresso">{ho.from_staff_name}</span>
                    <ArrowRightLeft size={12} className="text-heritage-gold" />
                    <span className="font-bold text-sm text-heritage-espresso">{ho.to_staff_name}</span>
                    <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider ${
                      ho.status === 'verified'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-amber-100 text-amber-800 animate-pulse'
                    }`}>
                      {ho.status}
                    </span>
                  </div>
                  <div className="text-xs text-heritage-espresso/70">
                    Transferred Float: <strong className="text-heritage-espresso">₹{ho.cash_float_transferred.toLocaleString('en-IN')}</strong> • Pending Table Orders: <strong>{ho.pending_orders_count}</strong>
                  </div>
                  {ho.handover_notes && (
                    <div className="text-xs text-heritage-espresso/60 italic bg-heritage-stone/20 p-2 rounded-xl mt-2">
                      "{ho.handover_notes}"
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-3">
                  {ho.status === 'verified' ? (
                    <div className="flex items-center gap-1.5 text-xs text-emerald-700 font-bold bg-emerald-50 px-3 py-1.5 rounded-xl border border-emerald-200">
                      <ShieldCheck size={14} />
                      <span>Manager Approved</span>
                    </div>
                  ) : (
                    <button
                      onClick={() => handleVerifyHandover(ho.id)}
                      className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold text-xs font-bold hover:opacity-90 transition-opacity"
                    >
                      Manager Sign-Off
                    </button>
                  )}
                </div>
              </div>
            ))}
            {handovers.length === 0 && (
              <div className="py-12 text-center bg-white rounded-2xl border border-heritage-espresso/10 text-heritage-espresso/40 text-xs">
                No shift handovers logged yet.
              </div>
            )}
          </div>
        </div>
      )}

      {/* REGISTER EMPLOYEE MODAL */}
      {newEmployeeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Register Staff Profile</h3>
              <button onClick={() => setNewEmployeeModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleRegisterEmployee} className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Full Name *</label>
                <input
                  type="text"
                  value={empFullName}
                  onChange={(e) => setEmpFullName(e.target.value)}
                  placeholder="e.g. Ramesh Kumar"
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Employee Code</label>
                  <input
                    type="text"
                    value={empCode}
                    onChange={(e) => setEmpCode(e.target.value)}
                    placeholder="Auto-generated if empty"
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  />
                </div>
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Department</label>
                  <select
                    value={empDept}
                    onChange={(e) => setEmpDept(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="floor">Floor Service</option>
                    <option value="kitchen">Kitchen & Cook</option>
                    <option value="bar">Beverages & Bar</option>
                    <option value="cashier">Billing / POS</option>
                    <option value="management">Management</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Designation / Role</label>
                  <input
                    type="text"
                    value={empRole}
                    onChange={(e) => setEmpRole(e.target.value)}
                    placeholder="e.g. Senior Waiter"
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Employment Type</label>
                  <select
                    value={empType}
                    onChange={(e) => setEmpType(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="full_time">Full Time</option>
                    <option value="part_time">Part Time</option>
                    <option value="contract">Contractor</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Monthly Salary (₹)</label>
                  <input
                    type="number"
                    value={empSalary}
                    onChange={(e) => setEmpSalary(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Hourly Overtime Rate (₹)</label>
                  <input
                    type="number"
                    value={empRate}
                    onChange={(e) => setEmpRate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewEmployeeModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  Register Profile
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* SCHEDULE SHIFT MODAL */}
      {newRosterModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Schedule Shift Roster</h3>
              <button onClick={() => setNewRosterModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleScheduleRoster} className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Employee *</label>
                <select
                  value={rosterEmployeeId}
                  onChange={(e) => setRosterEmployeeId(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  required
                >
                  <option value="">Select Employee</option>
                  {employees.map(emp => (
                    <option key={emp.id} value={emp.id}>{emp.full_name} ({emp.role_title})</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Date *</label>
                  <input
                    type="date"
                    value={rosterDate}
                    onChange={(e) => setRosterDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Shift Type</label>
                  <select
                    value={rosterShiftType}
                    onChange={(e) => setRosterShiftType(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="morning">Morning</option>
                    <option value="evening">Evening</option>
                    <option value="night">Night</option>
                    <option value="double">Double Shift</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Start Time</label>
                  <input
                    type="text"
                    value={rosterStartTime}
                    onChange={(e) => setRosterStartTime(e.target.value)}
                    placeholder="HH:MM:SS"
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">End Time</label>
                  <input
                    type="text"
                    value={rosterEndTime}
                    onChange={(e) => setRosterEndTime(e.target.value)}
                    placeholder="HH:MM:SS"
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewRosterModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  Schedule Shift
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EXECUTE PAYROLL MODAL */}
      {newPayrollModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Run Monthly Payroll Batch</h3>
              <button onClick={() => setNewPayrollModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleExecutePayroll} className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Payroll Month (YYYY-MM) *</label>
                <input
                  type="month"
                  value={payrollMonth}
                  onChange={(e) => setPayrollMonth(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  required
                />
              </div>

              <p className="text-heritage-espresso/60 text-[11px] leading-relaxed">
                This will calculate base salaries, overtime hours from verified attendance records, allowances, tax deductions, and pooled tips for all active staff in this outlet.
              </p>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewPayrollModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  Execute Batch
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CALCULATE TIP POOL MODAL */}
      {newTipPoolModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Distribute Daily Tip Pool</h3>
              <button onClick={() => setNewTipPoolModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCalculateTipPool} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Date *</label>
                  <input
                    type="date"
                    value={tipDate}
                    onChange={(e) => setTipDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Total Tips (₹) *</label>
                  <input
                    type="number"
                    value={tipTotal}
                    onChange={(e) => setTipTotal(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Distribution Method</label>
                <select
                  value={tipMethod}
                  onChange={(e) => setTipMethod(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                >
                  <option value="equal_split">Equal Split Among Clocked-in Staff</option>
                  <option value="hours_worked">Proportional by Logged Shift Hours</option>
                </select>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewTipPoolModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  Disburse Tips
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CREATE TASK MODAL */}
      {newTaskModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Create Operational Task</h3>
              <button onClick={() => setNewTaskModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateTask} className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Task Title *</label>
                <input
                  type="text"
                  value={newTaskTitle}
                  onChange={(e) => setNewTaskTitle(e.target.value)}
                  placeholder="e.g. Deep clean fryers and restock cooking oil"
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none focus:border-heritage-espresso"
                  required
                />
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Description / SOP Instructions</label>
                <textarea
                  value={newTaskDesc}
                  onChange={(e) => setNewTaskDesc(e.target.value)}
                  placeholder="Specific guidelines or inspection criteria..."
                  rows={3}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none focus:border-heritage-espresso resize-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Category</label>
                  <select
                    value={newTaskCat}
                    onChange={(e) => setNewTaskCat(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="kitchen">Kitchen</option>
                    <option value="floor">Floor & Tables</option>
                    <option value="bar">Bar & Beverages</option>
                    <option value="cleaning">Cleaning & Hygiene</option>
                    <option value="inventory">Inventory</option>
                    <option value="general">General</option>
                  </select>
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Priority</label>
                  <select
                    value={newTaskPriority}
                    onChange={(e) => setNewTaskPriority(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Assign Staff</label>
                <select
                  value={newTaskAssignee}
                  onChange={(e) => setNewTaskAssignee(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                >
                  <option value="">Unassigned (Any Floor/Kitchen Staff)</option>
                  {employees.map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.full_name} ({emp.role_title} • {emp.employee_code})
                    </option>
                  ))}
                </select>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewTaskModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  Dispatch Task
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CREATE CHECKLIST MODAL */}
      {newChecklistModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Build Checklist Template</h3>
              <button onClick={() => setNewChecklistModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateChecklist} className="space-y-3 text-xs">
              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Checklist Title *</label>
                <input
                  type="text"
                  value={newClTitle}
                  onChange={(e) => setNewClTitle(e.target.value)}
                  placeholder="e.g. Evening Kitchen Shutdown SOP"
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none focus:border-heritage-espresso"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Type</label>
                  <select
                    value={newClType}
                    onChange={(e) => setNewClType(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="opening">Opening Shift</option>
                    <option value="closing">Closing Shift</option>
                    <option value="hygiene">Food Safety & Hygiene</option>
                    <option value="inventory">Inventory Spot-Check</option>
                    <option value="shift_handover">Handover</option>
                  </select>
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Department</label>
                  <select
                    value={newClDept}
                    onChange={(e) => setNewClDept(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  >
                    <option value="kitchen">Kitchen</option>
                    <option value="floor">Floor</option>
                    <option value="bar">Bar</option>
                    <option value="billing">Billing / Cashier</option>
                    <option value="all">Entire Outlet</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Add Checklist Steps ({newClItems.length})</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newClItemText}
                    onChange={(e) => setNewClItemText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault();
                        handleAddClItem();
                      }
                    }}
                    placeholder="Enter SOP verification item..."
                    className="flex-1 px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  />
                  <button
                    type="button"
                    onClick={handleAddClItem}
                    className="px-4 py-2 rounded-xl bg-heritage-stone/40 border border-heritage-espresso/20 font-bold"
                  >
                    Add
                  </button>
                </div>

                <div className="mt-2 space-y-1 max-h-40 overflow-y-auto">
                  {newClItems.map((it, idx) => (
                    <div key={it.id} className="flex items-center justify-between p-2 rounded-lg bg-heritage-stone/20 text-xs">
                      <span>{idx + 1}. {it.title}</span>
                      <button
                        type="button"
                        onClick={() => setNewClItems(newClItems.filter(x => x.id !== it.id))}
                        className="text-red-500 hover:text-red-700"
                      >
                        <X size={12} />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewChecklistModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  Publish Checklist
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EXECUTE CHECKLIST MODAL */}
      {activeRunModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-bold text-heritage-espresso">{activeRunModal.title}</h3>
                <p className="text-[10px] text-heritage-espresso/50 uppercase tracking-wider">{activeRunModal.checklist_type} SOP Execution</p>
              </div>
              <button onClick={() => setActiveRunModal(null)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <div className="space-y-3 text-xs max-h-80 overflow-y-auto py-2">
              {activeRunModal.items?.map((item) => {
                const checked = !!runResponses[item.id]?.completed;
                return (
                  <div key={item.id} className="p-3 rounded-xl border border-heritage-espresso/10 hover:border-heritage-espresso/30 transition-colors">
                    <label className="flex items-start gap-3 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => {
                          setRunResponses({
                            ...runResponses,
                            [item.id]: {
                              completed: e.target.checked,
                              note: runResponses[item.id]?.note || '',
                            }
                          });
                        }}
                        className="mt-0.5 w-4 h-4 rounded text-heritage-espresso focus:ring-0"
                      />
                      <span className="font-bold text-heritage-espresso">{item.title}</span>
                    </label>
                    {checked && (
                      <input
                        type="text"
                        placeholder="Optional inspection note or metric reading..."
                        value={runResponses[item.id]?.note || ''}
                        onChange={(e) => {
                          setRunResponses({
                            ...runResponses,
                            [item.id]: {
                              completed: true,
                              note: e.target.value,
                            }
                          });
                        }}
                        className="mt-2 w-full px-2.5 py-1 rounded-lg border border-heritage-espresso/15 text-[11px] outline-none"
                      />
                    )}
                  </div>
                );
              })}
            </div>

            <div className="pt-4 border-t border-heritage-espresso/10 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setActiveRunModal(null)}
                className="px-4 py-2 rounded-xl border border-heritage-espresso/20 font-bold text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSubmitChecklistRun}
                className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold text-xs"
              >
                Submit Execution
              </button>
            </div>
          </div>
        </div>
      )}

      {/* RECORD SHIFT HANDOVER MODAL */}
      {newHandoverModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 border border-heritage-espresso/10 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-heritage-espresso">Record Shift Handover</h3>
              <button onClick={() => setNewHandoverModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateHandover} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Outgoing Staff *</label>
                  <select
                    value={handoverFrom}
                    onChange={(e) => setHandoverFrom(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  >
                    <option value="">Select Staff</option>
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>{emp.full_name} ({emp.employee_code})</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso block mb-1">Incoming Staff *</label>
                  <select
                    value={handoverTo}
                    onChange={(e) => setHandoverTo(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                    required
                  >
                    <option value="">Select Staff</option>
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>{emp.full_name} ({emp.employee_code})</option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Cash Drawer Float Handed Over (₹) *</label>
                <input
                  type="number"
                  value={handoverFloat}
                  onChange={(e) => setHandoverFloat(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                  required
                />
              </div>

              <div className="flex items-center gap-2 p-3 bg-heritage-stone/20 rounded-xl">
                <input
                  type="checkbox"
                  id="cashVerif"
                  checked={handoverCashVerified}
                  onChange={(e) => setHandoverCashVerified(e.target.checked)}
                  className="w-4 h-4 rounded text-heritage-espresso focus:ring-0"
                />
                <label htmlFor="cashVerif" className="font-bold text-heritage-espresso cursor-pointer">
                  Cash float physically verified by both staff
                </label>
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Pending Dine-In Table Orders</label>
                <input
                  type="number"
                  value={handoverPendingOrders}
                  onChange={(e) => setHandoverPendingOrders(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none"
                />
              </div>

              <div>
                <label className="font-bold text-heritage-espresso block mb-1">Handover Notes / Operational Messages</label>
                <textarea
                  value={handoverNotes}
                  onChange={(e) => setHandoverNotes(e.target.value)}
                  placeholder="Notes on VIP reservations, station stock, 86'd items..."
                  rows={3}
                  className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/20 outline-none resize-none"
                />
              </div>

              <div className="pt-3 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setNewHandoverModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-heritage-espresso/20 font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-heritage-espresso text-heritage-gold font-bold"
                >
                  File Handover
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
