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
} from 'lucide-react';
import api from '../../../api';

export default function DeviceFleetManager() {
  const [devices, setDevices] = useState([]);
  const [printers, setPrinters] = useState([]);
  const [loading, setLoading] = useState(true);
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
      const [devRes, printRes] = await Promise.all([
        api.getDevices().catch(() => ({ devices: [] })),
        api.getPrinters().catch(() => ({ printers: [] })),
      ]);
      setDevices(devRes.devices || []);
      setPrinters(printRes.printers || []);
    } catch (err) {
      console.error('Failed to load hardware fleet:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFleetData();
    const interval = setInterval(loadFleetData, 20000); // 20s poll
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

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8 animate-fade-in pb-24">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 tracking-tight flex items-center gap-2">
            <Monitor className="text-amber-600" />
            Hardware Fleet & Device Manager
          </h1>
          <p className="text-sm text-stone-500 mt-1">
            Physical POS terminals, KDS touchscreens, thermal ESC/POS receipt & station printers
          </p>
        </div>
        <div className="flex items-center gap-3">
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
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-stone-100 flex items-center justify-center text-stone-700">
                      <Monitor size={20} />
                    </div>
                    <div>
                      <h3 className="font-semibold text-stone-900 text-sm">{dev.name}</h3>
                      <p className="text-xs text-stone-400 uppercase tracking-wider">{dev.device_type}</p>
                    </div>
                  </div>
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold ${
                      dev.status === 'revoked'
                        ? 'bg-rose-100 text-rose-700'
                        : dev.is_online
                        ? 'bg-emerald-100 text-emerald-700'
                        : 'bg-amber-100 text-amber-700'
                    }`}
                  >
                    {dev.status === 'revoked' ? (
                      'Revoked'
                    ) : dev.is_online ? (
                      <>
                        <Wifi size={12} /> Online
                      </>
                    ) : (
                      <>
                        <WifiOff size={12} /> Inactive
                      </>
                    )}
                  </span>
                </div>

                <div className="text-xs text-stone-500 space-y-1.5 border-t border-stone-100 pt-3">
                  <div className="flex justify-between">
                    <span>Software Version:</span>
                    <span className="font-mono text-stone-700">v{dev.software_version || '2.0.0'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Last Heartbeat:</span>
                    <span className="text-stone-700">
                      {dev.last_seen_at ? new Date(dev.last_seen_at).toLocaleTimeString() : 'Never'}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-stone-100">
                  <span className="text-[11px] font-mono text-stone-400 truncate max-w-[150px]">ID: {dev.id}</span>
                  {dev.status !== 'revoked' && (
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
