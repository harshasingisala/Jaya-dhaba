import React, { useState, useEffect } from 'react';
import {
  ShieldAlert,
  FileText,
  AlertTriangle,
  CheckCircle,
  RefreshCw,
  Search,
  Filter,
  UserCheck,
  Clock,
  ChevronRight,
  Eye,
  AlertCircle,
} from 'lucide-react';
import api from '../../../api';

export default function AuditCenter() {
  const [activeTab, setActiveTab] = useState('alerts'); // 'alerts' | 'audit' | 'fraud'
  const [alerts, setAlerts] = useState([]);
  const [alertSummary, setAlertSummary] = useState({ critical: 0, high: 0, medium: 0, low: 0 });
  const [auditLogs, setAuditLogs] = useState([]);
  const [fraudIncidents, setFraudIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState(null);

  // Filters
  const [actionFilter, setActionFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');

  // Fraud resolution modal
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [resolving, setResolving] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [alertsRes, logsRes, fraudRes] = await Promise.all([
        api.getOperationalAlerts().catch(() => ({ alerts: [], summary: {} })),
        api.getAuditLogs({ action: actionFilter, entity_type: entityFilter }).catch(() => ({ audit_logs: [] })),
        api.getFraudIncidents().catch(() => ({ incidents: [] })),
      ]);
      setAlerts(alertsRes.alerts || []);
      setAlertSummary(alertsRes.summary || { critical: 0, high: 0, medium: 0, low: 0 });
      setAuditLogs(logsRes.audit_logs || []);
      setFraudIncidents(fraudRes.incidents || []);
    } catch (err) {
      console.error('Failed to load audit center data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [actionFilter, entityFilter]);

  const handleResolveFraud = async (e) => {
    e.preventDefault();
    if (!selectedIncident) return;
    setResolving(true);
    try {
      await api.resolveFraudIncident(selectedIncident.id, { notes: resolutionNotes });
      setFeedback({ type: 'success', text: 'Fraud incident marked as resolved.' });
      setSelectedIncident(null);
      setResolutionNotes('');
      loadData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to resolve incident.' });
    } finally {
      setResolving(false);
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8 animate-fade-in pb-24">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 tracking-tight flex items-center gap-2">
            <ShieldAlert className="text-amber-600" />
            Audit Center & Loss Prevention
          </h1>
          <p className="text-sm text-stone-500 mt-1">
            Real-time operational anomaly alerts, cashier theft prevention, and system audit logs
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={loadData}
            className="p-2 text-stone-500 hover:text-stone-800 bg-stone-100 rounded-lg hover:bg-stone-200 transition"
            title="Refresh"
          >
            <RefreshCw size={18} className={loading ? 'animate-spin' : ''} />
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

      {/* Tabs */}
      <div className="flex gap-2 border-b border-stone-200">
        <button
          onClick={() => setActiveTab('alerts')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition relative ${
            activeTab === 'alerts'
              ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600'
              : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          Operational Alerts
          {alerts.length > 0 && (
            <span className="ml-2 px-2 py-0.5 rounded-full text-xs bg-amber-200 text-amber-900 font-bold">
              {alerts.length}
            </span>
          )}
        </button>
        <button
          onClick={() => setActiveTab('fraud')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition ${
            activeTab === 'fraud'
              ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600'
              : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          Loss Prevention & Fraud
          {fraudIncidents.filter((i) => !i.is_resolved).length > 0 && (
            <span className="ml-2 px-2 py-0.5 rounded-full text-xs bg-rose-100 text-rose-700 font-bold">
              {fraudIncidents.filter((i) => !i.is_resolved).length}
            </span>
          )}
        </button>
        <button
          onClick={() => setActiveTab('audit')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition ${
            activeTab === 'audit'
              ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600'
              : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          System Audit Trail ({auditLogs.length})
        </button>
      </div>

      {/* TAB 1: OPERATIONAL ALERTS */}
      {activeTab === 'alerts' && (
        <div className="space-y-6">
          {/* Alert Counter Badges */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-rose-50 border border-rose-200 rounded-2xl p-4">
              <span className="text-xs font-semibold uppercase text-rose-700">Critical</span>
              <p className="text-2xl font-bold text-rose-900 mt-1">{alertSummary.critical || 0}</p>
            </div>
            <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4">
              <span className="text-xs font-semibold uppercase text-amber-700">High Severity</span>
              <p className="text-2xl font-bold text-amber-900 mt-1">{alertSummary.high || 0}</p>
            </div>
            <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4">
              <span className="text-xs font-semibold uppercase text-blue-700">Medium</span>
              <p className="text-2xl font-bold text-blue-900 mt-1">{alertSummary.medium || 0}</p>
            </div>
            <div className="bg-stone-50 border border-stone-200 rounded-2xl p-4">
              <span className="text-xs font-semibold uppercase text-stone-600">Low / Informative</span>
              <p className="text-2xl font-bold text-stone-900 mt-1">{alertSummary.low || 0}</p>
            </div>
          </div>

          {alerts.length === 0 ? (
            <div className="bg-white border border-stone-200 rounded-2xl p-12 text-center">
              <CheckCircle size={44} className="mx-auto text-emerald-500 mb-2" />
              <p className="font-semibold text-stone-800">All systems operating within normal parameters</p>
              <p className="text-xs text-stone-400 mt-1">No anomalous loss prevention incidents or inventory stockouts detected.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {alerts.map((al) => (
                <div
                  key={al.id}
                  className={`p-4 rounded-2xl border flex items-start justify-between gap-4 transition shadow-sm ${
                    al.severity === 'critical'
                      ? 'bg-rose-50/70 border-rose-200 text-rose-900'
                      : al.severity === 'high'
                      ? 'bg-amber-50/70 border-amber-200 text-amber-900'
                      : 'bg-white border-stone-200 text-stone-800'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className="mt-0.5">
                      {al.severity === 'critical' || al.severity === 'high' ? (
                        <AlertTriangle className="text-rose-600" size={18} />
                      ) : (
                        <AlertCircle className="text-amber-600" size={18} />
                      )}
                    </div>
                    <div>
                      <h4 className="font-bold text-sm">{al.title}</h4>
                      <p className="text-xs mt-0.5 opacity-90">{al.description}</p>
                      <span className="text-[10px] text-stone-400 font-mono mt-1 block">
                        Event: {al.type} • {al.created_at ? new Date(al.created_at).toLocaleTimeString() : ''}
                      </span>
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                      al.severity === 'critical'
                        ? 'bg-rose-200 text-rose-900'
                        : al.severity === 'high'
                        ? 'bg-amber-200 text-amber-900'
                        : 'bg-stone-100 text-stone-700'
                    }`}
                  >
                    {al.severity}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: LOSS PREVENTION & FRAUD */}
      {activeTab === 'fraud' && (
        <div className="space-y-4">
          <div className="bg-white border border-stone-200 rounded-2xl overflow-hidden shadow-sm">
            <table className="w-full text-left text-xs">
              <thead className="bg-stone-50 border-b border-stone-200 text-stone-500 font-semibold uppercase tracking-wider">
                <tr>
                  <th className="p-3.5">Incident Type</th>
                  <th className="p-3.5">Risk Score</th>
                  <th className="p-3.5">Order / Entity</th>
                  <th className="p-3.5">Flagged Reason</th>
                  <th className="p-3.5">Status</th>
                  <th className="p-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 text-stone-700">
                {fraudIncidents.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-stone-400">
                      No fraud or theft anomalies recorded.
                    </td>
                  </tr>
                ) : (
                  fraudIncidents.map((inc) => (
                    <tr key={inc.id} className="hover:bg-stone-50">
                      <td className="p-3.5 font-bold text-stone-900 uppercase tracking-wider">
                        {inc.incident_type?.replace(/_/g, ' ')}
                      </td>
                      <td className="p-3.5">
                        <span
                          className={`px-2 py-0.5 rounded font-mono font-bold text-xs ${
                            inc.risk_score >= 80
                              ? 'bg-rose-100 text-rose-800'
                              : inc.risk_score >= 50
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-stone-100 text-stone-700'
                          }`}
                        >
                          {inc.risk_score}/100
                        </span>
                      </td>
                      <td className="p-3.5 font-mono text-stone-500">
                        {inc.order_id ? `Order #${String(inc.order_id).slice(-6)}` : 'N/A'}
                      </td>
                      <td className="p-3.5 max-w-xs truncate text-stone-600">
                        {inc.details?.reason || JSON.stringify(inc.details)}
                      </td>
                      <td className="p-3.5">
                        {inc.is_resolved ? (
                          <span className="text-emerald-700 font-semibold flex items-center gap-1">
                            <CheckCircle size={12} /> Resolved
                          </span>
                        ) : (
                          <span className="text-rose-700 font-semibold flex items-center gap-1">
                            <AlertTriangle size={12} /> Open Investigation
                          </span>
                        )}
                      </td>
                      <td className="p-3.5 text-right">
                        {!inc.is_resolved && (
                          <button
                            onClick={() => setSelectedIncident(inc)}
                            className="px-3 py-1 bg-stone-800 hover:bg-stone-900 text-white rounded-lg text-xs font-semibold transition"
                          >
                            Resolve Alert
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: SYSTEM AUDIT TRAIL */}
      {activeTab === 'audit' && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search size={16} className="absolute left-3 top-2.5 text-stone-400" />
              <input
                type="text"
                placeholder="Filter by Action (e.g. EOD_CLOSED, PIN_AUTH)..."
                value={actionFilter}
                onChange={(e) => setActionFilter(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-stone-200 rounded-xl text-xs focus:ring-2 focus:ring-amber-500 focus:outline-none"
              />
            </div>
            <div className="relative flex-1">
              <Filter size={16} className="absolute left-3 top-2.5 text-stone-400" />
              <input
                type="text"
                placeholder="Filter by Entity Type (e.g. DailyClosure, Order)..."
                value={entityFilter}
                onChange={(e) => setEntityFilter(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-stone-200 rounded-xl text-xs focus:ring-2 focus:ring-amber-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="bg-white border border-stone-200 rounded-2xl overflow-hidden shadow-sm">
            <table className="w-full text-left text-xs">
              <thead className="bg-stone-50 border-b border-stone-200 text-stone-500 font-semibold uppercase tracking-wider">
                <tr>
                  <th className="p-3.5">Timestamp</th>
                  <th className="p-3.5">Action</th>
                  <th className="p-3.5">Entity</th>
                  <th className="p-3.5">Entity ID</th>
                  <th className="p-3.5">Actor / User</th>
                  <th className="p-3.5">Payload Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 text-stone-700">
                {auditLogs.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-stone-400">
                      No audit log entries matching filters.
                    </td>
                  </tr>
                ) : (
                  auditLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-stone-50 font-mono text-[11px]">
                      <td className="p-3.5 text-stone-500">
                        {log.created_at ? new Date(log.created_at).toLocaleString() : ''}
                      </td>
                      <td className="p-3.5 font-bold text-stone-900">{log.action}</td>
                      <td className="p-3.5 text-stone-600">{log.entity_type}</td>
                      <td className="p-3.5 text-stone-500 truncate max-w-[120px]">{log.entity_id}</td>
                      <td className="p-3.5 text-stone-500 truncate max-w-[100px]">{log.user_id || 'System'}</td>
                      <td className="p-3.5 font-sans max-w-xs truncate text-stone-600">
                        {JSON.stringify(log.payload)}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Resolve Incident Modal */}
      {selectedIncident && (
        <div className="fixed inset-0 z-50 bg-stone-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl p-6 max-w-md w-full shadow-2xl space-y-5">
            <div className="flex items-center justify-between border-b border-stone-100 pb-3">
              <h3 className="text-lg font-bold text-stone-900 flex items-center gap-2">
                <ShieldAlert className="text-amber-600" /> Resolve Loss Prevention Alert
              </h3>
              <button onClick={() => setSelectedIncident(null)} className="text-stone-400 hover:text-stone-700">✕</button>
            </div>

            <div className="bg-stone-50 p-4 rounded-xl text-xs space-y-1">
              <p className="font-bold text-stone-800 uppercase">{selectedIncident.incident_type?.replace(/_/g, ' ')}</p>
              <p className="text-stone-600">Risk Score: {selectedIncident.risk_score}/100</p>
              <p className="text-stone-500">Details: {JSON.stringify(selectedIncident.details)}</p>
            </div>

            <form onSubmit={handleResolveFraud} className="space-y-4 text-xs">
              <div>
                <label className="block text-stone-700 font-semibold mb-1">Manager Investigation Notes</label>
                <textarea
                  required
                  rows={3}
                  placeholder="Explain why this void/discount was deemed legitimate..."
                  value={resolutionNotes}
                  onChange={(e) => setResolutionNotes(e.target.value)}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setSelectedIncident(null)}
                  className="px-4 py-2 border border-stone-200 rounded-xl text-stone-600 hover:bg-stone-50 font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={resolving}
                  className="px-4 py-2 bg-stone-800 hover:bg-stone-900 text-white rounded-xl font-semibold shadow-sm"
                >
                  {resolving ? 'Submitting...' : 'Mark Resolved'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
