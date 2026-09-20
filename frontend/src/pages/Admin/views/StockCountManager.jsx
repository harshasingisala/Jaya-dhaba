import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ClipboardCheck,
  CheckCircle2,
  AlertTriangle,
  Plus,
  RefreshCw,
  Search,
  Scale,
  Calendar,
  Layers,
  ArrowRight,
  X,
  FileCheck
} from 'lucide-react';
import api from '../../../api';

export default function StockCountManager() {
  const [sessions, setSessions] = useState([]);
  const [rawMaterials, setRawMaterials] = useState([]);
  const [activeSession, setActiveSession] = useState(null);
  const [loading, setLoading] = useState(true);

  // New session modal
  const [showStartModal, setShowStartModal] = useState(false);
  const [newSessionNumber, setNewSessionNumber] = useState('');
  const [newSessionNotes, setNewSessionNotes] = useState('');

  // Item entry
  const [selectedMaterialId, setSelectedMaterialId] = useState('');
  const [countedQty, setCountedQty] = useState('');
  const [countReason, setCountReason] = useState('Periodic physical audit');

  const [notification, setNotification] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [sessList, mats] = await Promise.all([
        api.getStockCountSessions().catch(() => []),
        api.getRawMaterials().catch(() => []),
      ]);
      setSessions(Array.isArray(sessList) ? sessList : []);
      setRawMaterials(Array.isArray(mats) ? mats : []);
    } catch (err) {
      console.error('[StockCountManager] Load error:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleStartSession = async (e) => {
    e.preventDefault();
    try {
      const sessNum = newSessionNumber || `SC-${new Date().toISOString().slice(0, 10)}-${Date.now().toString().slice(-4)}`;
      const created = await api.createStockCountSession({
        session_number: sessNum,
        notes: newSessionNotes,
      });
      setShowStartModal(false);
      setNewSessionNumber('');
      setNewSessionNotes('');
      setNotification({ type: 'success', text: `Audit Session ${sessNum} initiated.` });
      await loadData();
      // Load details into active view
      if (created?.id) {
        const full = await api.getStockCountSession(created.id);
        setActiveSession(full);
      }
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to start count session.' });
    }
  };

  const handleSelectSession = async (sess) => {
    try {
      const full = await api.getStockCountSession(sess.id);
      setActiveSession(full);
    } catch (err) {
      setActiveSession(sess);
    }
  };

  const handleAddCountedItem = async (e) => {
    e.preventDefault();
    if (!activeSession || !selectedMaterialId) return;
    try {
      await api.addStockCountItem(activeSession.id, {
        raw_material_id: selectedMaterialId,
        counted_quantity: parseFloat(countedQty),
        reason: countReason,
      });
      setCountedQty('');
      const updated = await api.getStockCountSession(activeSession.id);
      setActiveSession(updated);
      setNotification({ type: 'success', text: 'Count recorded.' });
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to record count.' });
    }
  };

  const handleFinalizeSession = async () => {
    if (!activeSession) return;
    if (!window.confirm('Finalize this stock count? Variances will automatically post adjustment entries to the stock ledger.')) {
      return;
    }
    try {
      await api.finalizeStockCountSession(activeSession.id);
      setNotification({
        type: 'success',
        text: `Session ${activeSession.session_number} finalized and reconciled with ledger.`,
      });
      setActiveSession(null);
      loadData();
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to finalize session.' });
    }
  };

  return (
    <div className="space-y-8 animate-fadeIn pb-12">
      {/* HEADER */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-heritage-espresso tracking-tight flex items-center gap-3">
            <ClipboardCheck className="text-heritage-gold" size={32} />
            Physical Stock Count & Audits
          </h1>
          <p className="text-xs uppercase tracking-[0.25em] text-heritage-espresso/60 font-bold mt-1">
            Reconciliation Sessions • Discrepancy Variance Analysis • Automated Ledger Settlement
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={loadData}
            disabled={loading}
            className="px-4 py-2.5 bg-white border border-heritage-espresso/15 rounded-xl text-heritage-espresso text-xs font-black uppercase tracking-wider hover:bg-heritage-stone/50 transition-all flex items-center gap-2 shadow-sm"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
          <button
            onClick={() => setShowStartModal(true)}
            className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all flex items-center gap-2 shadow-lg shadow-heritage-espresso/10"
          >
            <Plus size={16} />
            Start Audit Session
          </button>
        </div>
      </div>

      {notification && (
        <div
          className={`p-4 rounded-xl flex items-center justify-between text-xs font-bold ${
            notification.type === 'success'
              ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
              : 'bg-red-50 text-red-800 border border-red-200'
          }`}
        >
          <span>{notification.text}</span>
          <button onClick={() => setNotification(null)}>
            <X size={14} />
          </button>
        </div>
      )}

      {/* ACTIVE AUDIT SESSION WORKSPACE */}
      {activeSession ? (
        <div className="bg-white rounded-3xl border border-heritage-espresso/15 p-6 shadow-sm space-y-6">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-heritage-espresso/10 pb-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-[10px] font-black uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-blue-100 text-blue-800">
                  {activeSession.status}
                </span>
                <span className="text-xs font-mono font-bold text-heritage-espresso/60">
                  Started: {activeSession.created_at ? new Date(activeSession.created_at).toLocaleDateString('en-IN') : 'Today'}
                </span>
              </div>
              <h2 className="text-xl font-black text-heritage-espresso mt-1">
                Session #{activeSession.session_number}
              </h2>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => setActiveSession(null)}
                className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso text-xs font-bold hover:bg-heritage-stone/40"
              >
                Back to All Sessions
              </button>
              {activeSession.status !== 'FINALIZED' && (
                <button
                  onClick={handleFinalizeSession}
                  className="px-5 py-2 bg-emerald-700 text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-emerald-800 shadow-md flex items-center gap-1.5"
                >
                  <FileCheck size={14} />
                  Finalize & Post Variances
                </button>
              )}
            </div>
          </div>

          {/* ITEM ENTRY FORM */}
          {activeSession.status !== 'FINALIZED' && (
            <form onSubmit={handleAddCountedItem} className="bg-heritage-stone/30 rounded-2xl p-4 text-xs space-y-3">
              <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">
                Record Physical Count
              </span>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                <div className="md:col-span-2">
                  <select
                    required
                    value={selectedMaterialId}
                    onChange={(e) => setSelectedMaterialId(e.target.value)}
                    className="w-full p-2.5 bg-white border border-heritage-espresso/15 rounded-xl text-xs font-medium"
                  >
                    <option value="">-- Select Material to Count --</option>
                    {rawMaterials.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} (System Stock: {Number(m.current_stock || 0).toFixed(3)} {m.base_unit})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <input
                    required
                    type="number"
                    step="0.001"
                    min="0"
                    value={countedQty}
                    onChange={(e) => setCountedQty(e.target.value)}
                    placeholder="Physical Counted Qty"
                    className="w-full p-2.5 bg-white border border-heritage-espresso/15 rounded-xl text-xs font-bold"
                  />
                </div>
                <div>
                  <button
                    type="submit"
                    className="w-full p-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90"
                  >
                    + Save Count
                  </button>
                </div>
              </div>
            </form>
          )}

          {/* COUNTED ITEMS TABLE */}
          <div className="border border-heritage-espresso/10 rounded-2xl overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase font-black tracking-wider">
                <tr>
                  <th className="p-3">Material</th>
                  <th className="p-3 text-right">System Expected</th>
                  <th className="p-3 text-right">Physical Counted</th>
                  <th className="p-3 text-right">Variance</th>
                  <th className="p-3">Reason / Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {(activeSession.items || []).length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-heritage-espresso/40 font-medium">
                      No items counted yet in this session.
                    </td>
                  </tr>
                ) : (
                  (activeSession.items || []).map((it, idx) => {
                    const variance = Number(it.variance_quantity || 0);
                    return (
                      <tr key={idx} className="hover:bg-heritage-stone/20">
                        <td className="p-3 font-bold text-heritage-espresso">{it.raw_material?.name || 'Material'}</td>
                        <td className="p-3 text-right font-medium text-heritage-espresso/60">
                          {Number(it.system_quantity || 0).toFixed(3)} {it.unit}
                        </td>
                        <td className="p-3 text-right font-bold text-heritage-espresso">
                          {Number(it.counted_quantity || 0).toFixed(3)} {it.unit}
                        </td>
                        <td className="p-3 text-right font-black">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] ${
                              variance === 0
                                ? 'bg-emerald-100 text-emerald-800'
                                : variance > 0
                                ? 'bg-blue-100 text-blue-800'
                                : 'bg-red-100 text-red-800'
                            }`}
                          >
                            {variance > 0 ? `+${variance.toFixed(3)}` : variance.toFixed(3)} {it.unit}
                          </span>
                        </td>
                        <td className="p-3 text-heritage-espresso/60 text-[11px]">{it.reason || 'Count audit'}</td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        /* ALL SESSIONS LIST */
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">Session #</th>
                  <th className="py-3.5 px-4 font-black">Created At</th>
                  <th className="py-3.5 px-4 font-black">Finalized At</th>
                  <th className="py-3.5 px-4 font-black text-center">Status</th>
                  <th className="py-3.5 px-4 font-black text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {sessions.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No stock count sessions found. Start an audit session to reconcile stock.
                    </td>
                  </tr>
                ) : (
                  sessions.map((s) => (
                    <tr key={s.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3.5 px-4 font-mono font-bold text-heritage-espresso">{s.session_number}</td>
                      <td className="py-3.5 px-4 text-heritage-espresso/60 font-medium">
                        {s.created_at ? new Date(s.created_at).toLocaleDateString('en-IN') : 'N/A'}
                      </td>
                      <td className="py-3.5 px-4 text-heritage-espresso/60 font-medium">
                        {s.finalized_at ? new Date(s.finalized_at).toLocaleDateString('en-IN') : 'Pending'}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                            s.status === 'FINALIZED'
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-blue-100 text-blue-800'
                          }`}
                        >
                          {s.status}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <button
                          onClick={() => handleSelectSession(s)}
                          className="px-3 py-1.5 bg-heritage-stone text-heritage-espresso font-bold text-[10px] uppercase tracking-wider rounded-lg hover:bg-heritage-gold/20 transition-all inline-flex items-center gap-1"
                        >
                          Open Session
                          <ArrowRight size={12} />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* START SESSION MODAL */}
      <AnimatePresence>
        {showStartModal && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-md w-full border border-heritage-espresso/15 shadow-2xl space-y-4 text-xs"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <h3 className="text-base font-black text-heritage-espresso">New Stock Count Session</h3>
                <button onClick={() => setShowStartModal(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={18} />
                </button>
              </div>

              <form onSubmit={handleStartSession} className="space-y-3">
                <div>
                  <label className="font-bold text-heritage-espresso/70">Session Number (Optional)</label>
                  <input
                    type="text"
                    value={newSessionNumber}
                    onChange={(e) => setNewSessionNumber(e.target.value)}
                    placeholder="Auto-generated if blank"
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                  />
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso/70">Audit Scope / Notes</label>
                  <textarea
                    rows={2}
                    value={newSessionNotes}
                    onChange={(e) => setNewSessionNotes(e.target.value)}
                    placeholder="e.g. End of Month Full Kitchen Audit"
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowStartModal(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-heritage-espresso text-white rounded-xl font-black uppercase tracking-wider"
                  >
                    Begin Audit
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
