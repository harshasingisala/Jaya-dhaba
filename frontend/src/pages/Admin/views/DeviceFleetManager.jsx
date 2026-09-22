import React, { useState, useEffect } from 'react';
import {
  Monitor,
  Printer,
  Wifi,
  WifiOff,
  Plus,
  Trash2,
  RefreshCw,
  ShieldCheck,
  Clock,
  Key,
  CheckCircle,
  AlertTriangle,
  Play,
  RotateCcw,
  CloudDownload,
  FileText,
  Activity
} from 'lucide-react';
import api from '../../../api';
import { syncEngine } from '../../../utils/syncEngine';

export default function DeviceFleetManager() {
  const [devices, setDevices] = useState([]);
  const [printers, setPrinters] = useState([]);
  const [printJobs, setPrintJobs] = useState([]);
  const [syncHealth, setSyncHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncingOffline, setSyncingOffline] = useState(false);
  const [pairingModalOpen, setPairingModalOpen] = useState(false);
  const [activePairingCode, setActivePairingCode] = useState(null);
  const [pairingLoading, setPairingLoading] = useState(false);
  const [printerModalOpen, setPrinterModalOpen] = useState(false);
  const [printerForm, setPrinterForm] = useState({
    printer_name: '',
    network_address: '192.168.1.200:9100',
    paper_width_mm: 80,
    is_bill_printer: false,
  });
  const [feedback, setFeedback] = useState(null);

  const loadFleetData = async () => {
    setLoading(true);
    try {
      const [devRes, printRes, jobsRes, healthRes] = await Promise.all([
        api.getDevices().catch(() => ({ devices: [] })),
        api.getPrinters().catch(() => ({ printers: [] })),
        api.getPrintJobs('all').catch(() => ({ print_jobs: [] })),
        api.getSyncHealth().catch(() => null),
      ]);
      setDevices(devRes?.devices || []);
      setPrinters(printRes?.printers || []);
      setPrintJobs(jobsRes?.print_jobs || []);
      if (healthRes) setSyncHealth(healthRes);
    } catch (err) {
      console.error('Failed to load hardware fleet:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFleetData();
    const interval = setInterval(loadFleetData, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleGeneratePairingCode = async (devType = 'pos_terminal') => {
    setPairingLoading(true);
    try {
      const res = await api.generatePairingCode({
        device_type: devType,
        device_name: `${devType === 'pos_terminal' ? 'POS Terminal' : 'KDS Display'} ${devices.length + 1}`,
      });
      setActivePairingCode(res);
      setPairingModalOpen(true);
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to generate pairing PIN' });
    } finally {
      setPairingLoading(false);
    }
  };

  const handleDeactivateDevice = async (deviceId) => {
    if (!window.confirm('Are you sure you want to revoke this hardware terminal?')) return;
    try {
      await api.deactivateDevice(deviceId);
      setFeedback({ type: 'success', text: 'Device terminal revoked successfully.' });
      loadFleetData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to revoke device.' });
    }
  };

  const handleSavePrinter = async (e) => {
    e.preventDefault();
    try {
      await api.mapPrinter({
        printer_name: printerForm.printer_name,
        network_address: printerForm.network_address,
        paper_width_mm: Number(printerForm.paper_width_mm),
        is_bill_printer: printerForm.is_bill_printer,
      });
      setPrinterModalOpen(false);
      setPrinterForm({ printer_name: '', network_address: '192.168.1.200:9100', paper_width_mm: 80, is_bill_printer: false });
      setFeedback({ type: 'success', text: 'Hardware printer station mapped successfully.' });
      loadFleetData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to save printer mapping.' });
    }
  };

  const handleDeletePrinter = async (printerId) => {
    if (!window.confirm('Delete this printer configuration?')) return;
    try {
      await api.deletePrinter(printerId);
      setFeedback({ type: 'success', text: 'Printer mapping deleted.' });
      loadFleetData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to delete printer.' });
    }
  };

  const handleTestPrint = async (printerId) => {
    try {
      const res = await api.testPrinter(printerId);
      setFeedback({ type: 'success', text: res.message || 'Test print sent!' });
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Printer test failed.' });
    }
  };

  const handleEnqueueTestJob = async () => {
    try {
      await api.enqueuePrintJob({
        job_type: 'receipt',
        payload_text: '=== JAYA DHABA HARDWARE SPOOLER TEST ===\nTerminal: COUNTER-01\nStatus: READY\n========================================',
      });
      setFeedback({ type: 'success', text: 'Test receipt print job enqueued to hardware spooler.' });
      loadFleetData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to enqueue test job' });
    }
  };

  const handleRetryJob = async (jobId) => {
    try {
      await api.updatePrintJobStatus(jobId, 'queued');
      setFeedback({ type: 'success', text: 'Print job requeued for hardware printing.' });
      loadFleetData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to requeue print job' });
    }
  };

  const handleSyncOfflineNow = async () => {
    setSyncingOffline(true);
    try {
      const res = await syncEngine.syncNow();
      if (res?.error) {
        setFeedback({ type: 'error', text: res.error });
      } else {
        setFeedback({ type: 'success', text: `Sync complete: ${res.synced?.length || 0} orders reconciled.` });
      }
      loadFleetData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Offline sync failed' });
    } finally {
      setSyncingOffline(false);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8 animate-fade-in pb-24">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-widest bg-amber-100 text-amber-800 border border-amber-200">
              Phase 4.7 Hardware & Sync
            </span>
            <span className="text-xs text-stone-500">• Local Spooler & Offline Fallback</span>
          </div>
          <h1 className="text-2xl font-bold text-stone-900 tracking-tight flex items-center gap-2 mt-1">
            <Monitor className="text-amber-600" />
            Hardware Fleet & Offline Sync Manager
          </h1>
          <p className="text-sm text-stone-500 mt-1">
            Physical POS terminals, thermal ESC/POS receipt printers, KOT spoolers, and local offline sync engine.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleSyncOfflineNow}
            disabled={syncingOffline}
            className="flex items-center gap-2 px-3.5 py-2 bg-emerald-700 hover:bg-emerald-800 text-white rounded-lg text-xs font-semibold shadow-sm transition"
          >
            <CloudDownload size={15} className={syncingOffline ? 'animate-bounce' : ''} />
            <span>{syncingOffline ? 'Syncing...' : 'Sync Offline Queue'}</span>
          </button>
          <button
            onClick={loadFleetData}
            className="p-2 text-stone-500 hover:text-stone-800 bg-stone-100 rounded-lg hover:bg-stone-200 transition"
            title="Refresh Fleet"
          >
            <RefreshCw size={18} className={loading ? 'animate-spin' : ''} />
          </button>
          <button
            onClick={() => setPrinterModalOpen(true)}
            className="flex items-center gap-2 px-4 py-2 bg-stone-800 hover:bg-stone-900 text-white rounded-lg text-sm font-medium transition shadow-sm"
          >
            <Printer size={16} /> Add Printer
          </button>
          <button
            onClick={() => handleGeneratePairingCode('pos_terminal')}
            disabled={pairingLoading}
            className="flex items-center gap-2 px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-sm font-medium transition shadow-sm"
          >
            <Plus size={16} /> Pair Terminal
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`p-4 rounded-xl text-sm flex items-center justify-between ${
            feedback.type === 'error' ? 'bg-rose-50 text-rose-800 border border-rose-200' : 'bg-emerald-50 text-emerald-800 border border-emerald-200'
          }`}
        >
          <span>{feedback.text}</span>
          <button onClick={() => setFeedback(null)} className="text-xs font-semibold hover:underline">Dismiss</button>
        </div>
      )}

      {/* Sync Health & Spooler Overview Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-stone-200 shadow-xs">
          <div className="flex items-center justify-between text-stone-500 mb-2">
            <span className="text-[10px] font-bold uppercase tracking-wider">Sync Service</span>
            <Activity size={16} className="text-emerald-600" />
          </div>
          <div className="text-xl font-bold text-stone-900 flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            {syncHealth?.ready ? 'Ready & Online' : 'Sync Active'}
          </div>
          <p className="text-[10px] text-stone-400 mt-1">Automatic 15s daemon poll</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-stone-200 shadow-xs">
          <div className="flex items-center justify-between text-stone-500 mb-2">
            <span className="text-[10px] font-bold uppercase tracking-wider">Active Terminals</span>
            <Monitor size={16} className="text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-stone-900">
            {devices.filter(d => d.is_active).length} / {devices.length}
          </div>
          <p className="text-[10px] text-stone-400 mt-1">Paired POS & KDS stations</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-stone-200 shadow-xs">
          <div className="flex items-center justify-between text-stone-500 mb-2">
            <span className="text-[10px] font-bold uppercase tracking-wider">Hardware Printers</span>
            <Printer size={16} className="text-indigo-600" />
          </div>
          <div className="text-2xl font-bold text-stone-900">
            {syncHealth?.active_printers ?? printers.length}
          </div>
          <p className="text-[10px] text-stone-400 mt-1">ESC/POS thermal mapped</p>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-stone-200 shadow-xs">
          <div className="flex items-center justify-between text-stone-500 mb-2">
            <span className="text-[10px] font-bold uppercase tracking-wider">Print Spool Queue</span>
            <FileText size={16} className="text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-stone-900">
            {syncHealth?.pending_print_jobs ?? printJobs.filter(j => j.status === 'queued').length}
          </div>
          <p className="text-[10px] text-stone-400 mt-1">Pending hardware jobs</p>
        </div>
      </div>

      {/* POS / KDS Terminals Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-stone-900 flex items-center gap-2">
            <ShieldCheck size={20} className="text-amber-600" />
            Connected Terminals ({devices.length})
          </h2>
          <span className="text-xs text-stone-400 font-mono">Heartbeat window: 5 mins</span>
        </div>

        {devices.length === 0 ? (
          <div className="bg-white border border-stone-200 rounded-2xl p-12 text-center">
            <Monitor size={48} className="mx-auto text-stone-300 mb-3" />
            <p className="font-semibold text-stone-700">No hardware terminals registered</p>
            <p className="text-xs text-stone-400 max-w-md mx-auto mt-1">
              Generate a 6-digit pairing code to securely bind a physical Android/iPad tablet or POS terminal to this outlet.
            </p>
            <button
              onClick={() => handleGeneratePairingCode('pos_terminal')}
              className="mt-4 px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold"
            >
              Generate Pairing PIN
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {devices.map((dev) => (
              <div
                key={dev.id}
                className="bg-white border border-stone-200 rounded-2xl p-5 shadow-sm space-y-4 hover:border-amber-400 transition"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center font-bold">
                      <Monitor size={20} />
                    </div>
                    <div>
                      <h3 className="font-bold text-stone-900 text-sm">{dev.device_name}</h3>
                      <p className="text-[11px] text-stone-400 capitalize">{dev.device_type?.replace('_', ' ')}</p>
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                      dev.is_active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-stone-100 text-stone-500'
                    }`}
                  >
                    {dev.is_active ? 'Active' : 'Revoked'}
                  </span>
                </div>

                <div className="text-xs space-y-1.5 text-stone-600 bg-stone-50 p-3 rounded-xl font-mono">
                  <div className="flex justify-between">
                    <span className="text-stone-400">Device ID:</span>
                    <span className="truncate max-w-[150px]">{dev.device_id || dev.id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-stone-400">Last Seen:</span>
                    <span>{dev.last_seen_at ? new Date(dev.last_seen_at).toLocaleTimeString() : 'Never'}</span>
                  </div>
                </div>

                <div className="flex justify-end pt-2 border-t border-stone-100">
                  {dev.is_active && (
                    <button
                      onClick={() => handleDeactivateDevice(dev.id)}
                      className="text-xs text-rose-600 hover:text-rose-700 font-semibold px-2 py-1 rounded hover:bg-rose-50 transition"
                    >
                      Revoke
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Station Printers Section */}
      <div className="space-y-4 pt-4 border-t border-stone-200">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-stone-900 flex items-center gap-2">
            <Printer size={20} className="text-amber-600" />
            Hardware Printers & KOT Routing ({printers.length})
          </h2>
        </div>

        {printers.length === 0 ? (
          <div className="bg-white border border-stone-200 rounded-2xl p-10 text-center">
            <Printer size={40} className="mx-auto text-stone-300 mb-2" />
            <p className="font-medium text-stone-700 text-sm">No station or bill printers mapped</p>
            <p className="text-xs text-stone-400 mt-1">Configure ESC/POS thermal printers via IP or Serial port.</p>
          </div>
        ) : (
          <div className="bg-white border border-stone-200 rounded-2xl overflow-hidden shadow-sm">
            <table className="w-full text-left text-xs">
              <thead className="bg-stone-50 border-b border-stone-200 text-stone-500 font-semibold uppercase tracking-wider">
                <tr>
                  <th className="p-3.5">Printer Name</th>
                  <th className="p-3.5">Role</th>
                  <th className="p-3.5">Network Address</th>
                  <th className="p-3.5">Paper Width</th>
                  <th className="p-3.5">Status</th>
                  <th className="p-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 text-stone-700">
                {printers.map((p) => (
                  <tr key={p.id} className="hover:bg-stone-50">
                    <td className="p-3.5 font-semibold text-stone-900">{p.printer_name}</td>
                    <td className="p-3.5">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                          p.is_bill_printer ? 'bg-purple-100 text-purple-700' : 'bg-blue-100 text-blue-700'
                        }`}
                      >
                        {p.is_bill_printer ? 'Billing Receipt' : 'Kitchen Station (KOT)'}
                      </span>
                    </td>
                    <td className="p-3.5 font-mono text-stone-600">{p.network_address}</td>
                    <td className="p-3.5">{p.paper_width_mm}mm</td>
                    <td className="p-3.5">
                      <span className="text-emerald-700 font-semibold flex items-center gap-1">
                        <CheckCircle size={12} /> Active
                      </span>
                    </td>
                    <td className="p-3.5 text-right space-x-2">
                      <button
                        onClick={() => handleTestPrint(p.id)}
                        className="px-2.5 py-1 bg-stone-100 hover:bg-stone-200 text-stone-700 rounded text-xs font-semibold"
                        title="Send Test Print"
                      >
                        Test Ping
                      </button>
                      <button
                        onClick={() => handleDeletePrinter(p.id)}
                        className="p-1 text-stone-400 hover:text-rose-600 rounded"
                        title="Delete Printer"
                      >
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Hardware Print Spooler Queue */}
      <div className="space-y-4 pt-4 border-t border-stone-200">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-stone-900 flex items-center gap-2">
              <FileText size={20} className="text-amber-600" />
              Hardware Print Spooler Queue ({printJobs.length})
            </h2>
            <p className="text-xs text-stone-500">Live thermal receipt and KOT tickets dispatched to hardware printers.</p>
          </div>
          <button
            onClick={handleEnqueueTestJob}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-stone-100 hover:bg-stone-200 text-stone-800 rounded-lg text-xs font-semibold transition"
          >
            <Play size={13} />
            <span>Enqueue Test Ticket</span>
          </button>
        </div>

        <div className="bg-white border border-stone-200 rounded-2xl overflow-hidden shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="bg-stone-50 border-b border-stone-200 text-stone-500 font-semibold uppercase tracking-wider">
              <tr>
                <th className="p-3.5">Job ID</th>
                <th className="p-3.5">Type</th>
                <th className="p-3.5">Payload Preview</th>
                <th className="p-3.5">Attempts</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Queued At</th>
                <th className="p-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 text-stone-700">
              {printJobs.map((job) => (
                <tr key={job.id} className="hover:bg-stone-50">
                  <td className="p-3.5 font-mono text-stone-500 text-[11px]">{job.id?.slice(0, 8)}...</td>
                  <td className="p-3.5 font-bold uppercase text-stone-800">{job.job_type}</td>
                  <td className="p-3.5 font-mono text-stone-600 max-w-xs truncate">{job.payload_text}</td>
                  <td className="p-3.5 font-bold">{job.attempts || 0}</td>
                  <td className="p-3.5">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                        job.status === 'completed'
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : job.status === 'printing'
                          ? 'bg-blue-50 text-blue-700 animate-pulse'
                          : job.status === 'failed'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200'
                          : 'bg-amber-50 text-amber-700 border border-amber-200'
                      }`}
                    >
                      {job.status}
                    </span>
                  </td>
                  <td className="p-3.5 text-stone-500">{job.created_at ? new Date(job.created_at).toLocaleTimeString() : '-'}</td>
                  <td className="p-3.5 text-right">
                    {job.status !== 'completed' && (
                      <button
                        onClick={() => handleRetryJob(job.id)}
                        className="px-2.5 py-1 bg-stone-100 hover:bg-stone-200 text-stone-700 rounded text-xs font-semibold flex items-center gap-1 ml-auto"
                      >
                        <RotateCcw size={11} /> Requeue
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {printJobs.length === 0 && (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-stone-400">
                    No print jobs currently in the spooler queue.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pairing Modal */}
      {pairingModalOpen && activePairingCode && (
        <div className="fixed inset-0 z-50 bg-stone-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl p-8 max-w-sm w-full text-center shadow-2xl space-y-6">
            <div className="w-14 h-14 bg-amber-100 text-amber-700 rounded-2xl flex items-center justify-center mx-auto">
              <Key size={28} />
            </div>
            <div>
              <h3 className="text-xl font-bold text-stone-900">Device Pairing PIN</h3>
              <p className="text-xs text-stone-500 mt-1">
                Enter this 6-digit code on the new terminal screen to securely register it.
              </p>
            </div>

            <div className="bg-amber-50 border-2 border-amber-300 rounded-2xl p-4 tracking-widest text-4xl font-extrabold text-amber-800 font-mono">
              {activePairingCode.pairing_pin}
            </div>

            <p className="text-xs text-stone-400 flex items-center justify-center gap-1">
              <Clock size={12} /> Valid for 15 minutes
            </p>

            <button
              onClick={() => setPairingModalOpen(false)}
              className="w-full py-2.5 bg-stone-800 hover:bg-stone-900 text-white rounded-xl text-sm font-semibold transition"
            >
              Done
            </button>
          </div>
        </div>
      )}

      {/* Add Printer Modal */}
      {printerModalOpen && (
        <div className="fixed inset-0 z-50 bg-stone-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl p-6 max-w-md w-full shadow-2xl space-y-5">
            <div className="flex items-center justify-between border-b border-stone-100 pb-3">
              <h3 className="text-lg font-bold text-stone-900 flex items-center gap-2">
                <Printer className="text-amber-600" /> Map New Printer
              </h3>
              <button onClick={() => setPrinterModalOpen(false)} className="text-stone-400 hover:text-stone-700">✕</button>
            </div>

            <form onSubmit={handleSavePrinter} className="space-y-4 text-xs">
              <div>
                <label className="block text-stone-700 font-semibold mb-1">Printer Display Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Counter Bill Printer, Tandoor Station"
                  value={printerForm.printer_name}
                  onChange={(e) => setPrinterForm({ ...printerForm, printer_name: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-stone-700 font-semibold mb-1">Network IP & Port</label>
                <input
                  type="text"
                  required
                  placeholder="192.168.1.200:9100"
                  value={printerForm.network_address}
                  onChange={(e) => setPrinterForm({ ...printerForm, network_address: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl font-mono focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-stone-700 font-semibold mb-1">Paper Width</label>
                  <select
                    value={printerForm.paper_width_mm}
                    onChange={(e) => setPrinterForm({ ...printerForm, paper_width_mm: Number(e.target.value) })}
                    className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                  >
                    <option value={80}>80mm (Standard)</option>
                    <option value={58}>58mm (Compact)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-stone-700 font-semibold mb-1">Printer Role</label>
                  <select
                    value={printerForm.is_bill_printer ? 'bill' : 'kot'}
                    onChange={(e) => setPrinterForm({ ...printerForm, is_bill_printer: e.target.value === 'bill' })}
                    className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                  >
                    <option value="bill">Customer Billing</option>
                    <option value="kot">Kitchen KOT Station</option>
                  </select>
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-stone-100">
                <button
                  type="button"
                  onClick={() => setPrinterModalOpen(false)}
                  className="px-4 py-2 border border-stone-200 rounded-xl text-stone-600 hover:bg-stone-50 font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-xl font-semibold shadow-sm"
                >
                  Save Printer
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
