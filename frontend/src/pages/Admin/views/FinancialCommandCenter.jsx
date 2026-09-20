import React, { useState, useEffect } from 'react';
import {
  DollarSign,
  Calendar,
  CheckCircle,
  AlertTriangle,
  FileText,
  Printer,
  RefreshCw,
  Lock,
  Unlock,
  TrendingUp,
  CreditCard,
  Building,
  Info,
  ShieldAlert,
  ArrowRight,
} from 'lucide-react';
import api from '../../../api';

export default function FinancialCommandCenter() {
  const [activeTab, setActiveTab] = useState('eod'); // 'eod' | 'cash' | 'payments' | 'pnl'
  const [selectedDate, setSelectedDate] = useState(new Date().toISOString().split('T')[0]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState(null);

  // EOD State
  const [eodSummary, setEodSummary] = useState(null);
  const [closingCash, setClosingCash] = useState('');
  const [eodNotes, setEodNotes] = useState('');
  const [forceClose, setForceClose] = useState(false);
  const [closingInProgress, setClosingInProgress] = useState(false);
  const [generatedZReport, setGeneratedZReport] = useState(null);

  // Denomination calculator
  const [denominations, setDenominations] = useState({
    500: 0,
    200: 0,
    100: 0,
    50: 0,
    20: 0,
    10: 0,
    coins: 0,
  });

  // Cash Reconciliation State
  const [cashRecon, setCashRecon] = useState(null);

  // Payment Reconciliation State
  const [paymentRecon, setPaymentRecon] = useState(null);

  // P&L State
  const [pnlMonth, setPnlMonth] = useState(new Date().toISOString().slice(0, 7));
  const [pnlData, setPnlData] = useState(null);

  const loadFinancialData = async () => {
    setLoading(true);
    setFeedback(null);
    try {
      if (activeTab === 'eod') {
        const res = await api.getEodSummary(selectedDate);
        setEodSummary(res);
        if (res?.existing_closure?.details) {
          setGeneratedZReport(res.existing_closure.details);
        } else {
          setGeneratedZReport(null);
        }
      } else if (activeTab === 'cash') {
        const res = await api.getCashReconciliation(selectedDate);
        setCashRecon(res);
      } else if (activeTab === 'payments') {
        const res = await api.getPaymentReconciliation(selectedDate);
        setPaymentRecon(res);
      } else if (activeTab === 'pnl') {
        const res = await api.getFinancialPnl(pnlMonth);
        setPnlData(res?.financial_summary || null);
      }
    } catch (err) {
      console.error('Failed to load financial data:', err);
      setFeedback({ type: 'error', text: err.message || 'Error fetching financial records.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFinancialData();
  }, [activeTab, selectedDate, pnlMonth]);

  // Update declared cash when denomination inputs change
  useEffect(() => {
    const total =
      denominations[500] * 500 +
      denominations[200] * 200 +
      denominations[100] * 100 +
      denominations[50] * 50 +
      denominations[20] * 20 +
      denominations[10] * 10 +
      Number(denominations.coins || 0);
    if (total > 0) {
      setClosingCash(String(total));
    }
  }, [denominations]);

  const handleExecuteEod = async (e) => {
    e.preventDefault();
    if (!closingCash && closingCash !== 0) {
      setFeedback({ type: 'error', text: 'Please enter declared physical cash in drawer.' });
      return;
    }
    setClosingInProgress(true);
    try {
      const res = await api.executeEodClose({
        closing_cash_declared_rupees: Number(closingCash),
        notes: eodNotes,
        force: forceClose,
      });
      setFeedback({ type: 'success', text: `End of Day closed successfully! Z-Report: ${res.z_report?.z_report_number}` });
      setGeneratedZReport(res.z_report);
      loadFinancialData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to complete EOD closure.' });
    } finally {
      setClosingInProgress(false);
    }
  };

  const expectedCash = eodSummary?.cash_drawer?.expected_cash_rupees || 0;
  const declaredCashVal = Number(closingCash) || 0;
  const variance = Math.round((declaredCashVal - expectedCash) * 100) / 100;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8 animate-fade-in pb-24">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 tracking-tight flex items-center gap-2">
            <DollarSign className="text-amber-600" />
            Financial Command Center & EOD
          </h1>
          <p className="text-sm text-stone-500 mt-1">
            End-of-Day closing, Z-Reports, cash drawer balancing, tender reconciliation, and audited P&L
          </p>
        </div>

        {/* Date Selector & Refresh */}
        <div className="flex items-center gap-3">
          {activeTab !== 'pnl' ? (
            <div className="flex items-center gap-2 bg-stone-100 px-3 py-1.5 rounded-xl border border-stone-200 text-xs">
              <Calendar size={14} className="text-stone-500" />
              <input
                type="date"
                value={selectedDate}
                onChange={(e) => setSelectedDate(e.target.value)}
                className="bg-transparent font-medium text-stone-800 focus:outline-none"
              />
            </div>
          ) : (
            <div className="flex items-center gap-2 bg-stone-100 px-3 py-1.5 rounded-xl border border-stone-200 text-xs">
              <Calendar size={14} className="text-stone-500" />
              <input
                type="month"
                value={pnlMonth}
                onChange={(e) => setPnlMonth(e.target.value)}
                className="bg-transparent font-medium text-stone-800 focus:outline-none"
              />
            </div>
          )}

          <button
            onClick={loadFinancialData}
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
          onClick={() => setActiveTab('eod')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition ${
            activeTab === 'eod' ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600' : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          Guided End of Day (EOD)
        </button>
        <button
          onClick={() => setActiveTab('cash')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition ${
            activeTab === 'cash' ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600' : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          Cash Drawer Reconciliation
        </button>
        <button
          onClick={() => setActiveTab('payments')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition ${
            activeTab === 'payments' ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600' : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          Payment Tender Audit
        </button>
        <button
          onClick={() => setActiveTab('pnl')}
          className={`px-4 py-2.5 text-sm font-semibold rounded-t-xl transition ${
            activeTab === 'pnl' ? 'bg-amber-50 text-amber-900 border-b-2 border-amber-600' : 'text-stone-500 hover:text-stone-800'
          }`}
        >
          P&L Statement (Provenance Audited)
        </button>
      </div>

      {/* TAB 1: GUIDED END OF DAY CLOSE */}
      {activeTab === 'eod' && (
        <div className="space-y-6">
          {generatedZReport ? (
            /* Closed State - Show Official Z-Report */
            <div className="bg-white border-2 border-stone-800 rounded-3xl p-8 max-w-2xl mx-auto shadow-xl space-y-6">
              <div className="flex items-center justify-between border-b-2 border-stone-800 pb-4">
                <div>
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold mb-2">
                    <CheckCircle size={14} /> DAY CLOSED • OFFICIAL Z-REPORT
                  </div>
                  <h2 className="text-xl font-extrabold text-stone-900 font-mono">
                    {generatedZReport.z_report_number}
                  </h2>
                </div>
                <button
                  onClick={() => window.print()}
                  className="flex items-center gap-1.5 px-4 py-2 bg-stone-800 text-white rounded-xl text-xs font-semibold hover:bg-stone-900"
                >
                  <Printer size={14} /> Print Z-Report
                </button>
              </div>

              <div className="grid grid-cols-2 gap-4 text-xs font-mono">
                <div className="bg-stone-50 p-3 rounded-xl">
                  <span className="text-stone-500">Gross Sales:</span>
                  <p className="text-base font-bold text-stone-900">₹{generatedZReport.financial_summary?.gross_sales_rupees}</p>
                </div>
                <div className="bg-stone-50 p-3 rounded-xl">
                  <span className="text-stone-500">Net Sales:</span>
                  <p className="text-base font-bold text-stone-900">₹{generatedZReport.financial_summary?.net_sales_rupees}</p>
                </div>
                <div className="bg-stone-50 p-3 rounded-xl">
                  <span className="text-stone-500">Total Tax:</span>
                  <p className="text-base font-bold text-stone-900">₹{generatedZReport.financial_summary?.tax_rupees}</p>
                </div>
                <div className="bg-stone-50 p-3 rounded-xl">
                  <span className="text-stone-500">Total Orders:</span>
                  <p className="text-base font-bold text-stone-900">{generatedZReport.financial_summary?.total_orders}</p>
                </div>
              </div>

              <div className="border-t border-stone-200 pt-4 space-y-2 text-xs">
                <h4 className="font-bold text-stone-800 uppercase tracking-wider">Tender Collections</h4>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <div className="p-2.5 bg-stone-50 rounded-lg text-center">
                    <span className="text-[10px] text-stone-400 uppercase">Cash</span>
                    <p className="font-bold text-stone-800 mt-0.5">₹{generatedZReport.tender_breakdown?.cash_rupees}</p>
                  </div>
                  <div className="p-2.5 bg-stone-50 rounded-lg text-center">
                    <span className="text-[10px] text-stone-400 uppercase">UPI</span>
                    <p className="font-bold text-stone-800 mt-0.5">₹{generatedZReport.tender_breakdown?.upi_rupees}</p>
                  </div>
                  <div className="p-2.5 bg-stone-50 rounded-lg text-center">
                    <span className="text-[10px] text-stone-400 uppercase">Card</span>
                    <p className="font-bold text-stone-800 mt-0.5">₹{generatedZReport.tender_breakdown?.card_rupees}</p>
                  </div>
                  <div className="p-2.5 bg-stone-50 rounded-lg text-center">
                    <span className="text-[10px] text-stone-400 uppercase">Aggregators</span>
                    <p className="font-bold text-stone-800 mt-0.5">₹{generatedZReport.tender_breakdown?.aggregator_rupees}</p>
                  </div>
                </div>
              </div>

              <div className="border-t border-stone-200 pt-4 space-y-2 text-xs">
                <h4 className="font-bold text-stone-800 uppercase tracking-wider">Cash Drawer Reconciliation</h4>
                <div className="space-y-1.5 font-mono text-stone-600 bg-stone-50 p-4 rounded-xl">
                  <div className="flex justify-between">
                    <span>Opening Float:</span>
                    <span>₹{generatedZReport.cash_drawer_reconciliation?.opening_cash_rupees}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Cash Sales:</span>
                    <span>₹{generatedZReport.cash_drawer_reconciliation?.cash_sales_rupees}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Expected Drawer Cash:</span>
                    <span className="font-bold">₹{generatedZReport.cash_drawer_reconciliation?.expected_cash_rupees}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Declared Physical Cash:</span>
                    <span className="font-bold text-stone-900">₹{generatedZReport.cash_drawer_reconciliation?.declared_cash_rupees}</span>
                  </div>
                  <div className="flex justify-between border-t border-stone-200 pt-1 font-bold">
                    <span>Variance:</span>
                    <span
                      className={
                        generatedZReport.cash_drawer_reconciliation?.variance_rupees === 0
                          ? 'text-emerald-700'
                          : 'text-rose-700'
                      }
                    >
                      ₹{generatedZReport.cash_drawer_reconciliation?.variance_rupees}
                    </span>
                  </div>
                </div>
                {generatedZReport.variance_explanation && (
                  <p className="text-xs text-stone-500 italic mt-2">
                    Note: {generatedZReport.variance_explanation}
                  </p>
                )}
              </div>
            </div>
          ) : (
            /* Open State - Guided Closing Wizard */
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
              {/* Step 1 & 2: Checks and Cash Count */}
              <div className="lg:col-span-2 space-y-6">
                {/* Pre-close health check */}
                <div className="bg-white border border-stone-200 rounded-2xl p-6 space-y-4 shadow-sm">
                  <h3 className="font-bold text-stone-900 text-base flex items-center gap-2">
                    <ShieldAlert size={20} className="text-amber-600" />
                    Step 1: Pre-Close System Validation
                  </h3>

                  {eodSummary?.blockers && eodSummary.blockers.length > 0 ? (
                    <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 text-xs text-rose-800 space-y-2">
                      <div className="font-bold flex items-center gap-1.5">
                        <AlertTriangle size={16} /> Blockers Detected ({eodSummary.blockers.length})
                      </div>
                      <ul className="list-disc pl-4 space-y-1">
                        {eodSummary.blockers.map((b, i) => (
                          <li key={i}>{b}</li>
                        ))}
                      </ul>
                      <label className="flex items-center gap-2 pt-2 text-rose-900 font-semibold cursor-pointer">
                        <input
                          type="checkbox"
                          checked={forceClose}
                          onChange={(e) => setForceClose(e.target.checked)}
                          className="rounded text-rose-600 focus:ring-rose-500"
                        />
                        Manager Override: Force close with open orders/shifts
                      </label>
                    </div>
                  ) : (
                    <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3.5 text-xs text-emerald-800 flex items-center gap-2">
                      <CheckCircle size={16} /> All tables settled and cashier shifts ready for EOD closure.
                    </div>
                  )}

                  <div className="grid grid-cols-3 gap-3 text-xs">
                    <div className="bg-stone-50 p-3 rounded-xl">
                      <span className="text-stone-400">Total Orders:</span>
                      <p className="font-bold text-stone-800 text-sm mt-0.5">{eodSummary?.financial_summary?.total_orders || 0}</p>
                    </div>
                    <div className="bg-stone-50 p-3 rounded-xl">
                      <span className="text-stone-400">Net Sales:</span>
                      <p className="font-bold text-stone-800 text-sm mt-0.5">₹{eodSummary?.financial_summary?.net_sales_rupees || 0}</p>
                    </div>
                    <div className="bg-stone-50 p-3 rounded-xl">
                      <span className="text-stone-400">Cash Expected:</span>
                      <p className="font-bold text-amber-700 text-sm mt-0.5">₹{expectedCash}</p>
                    </div>
                  </div>
                </div>

                {/* Cash Drawer Denominations */}
                <div className="bg-white border border-stone-200 rounded-2xl p-6 space-y-4 shadow-sm">
                  <h3 className="font-bold text-stone-900 text-base flex items-center gap-2">
                    <DollarSign size={20} className="text-amber-600" />
                    Step 2: Physical Cash Drawer Tally
                  </h3>
                  <p className="text-xs text-stone-500">
                    Count currency notes in cash drawer. Total is computed automatically.
                  </p>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    {[500, 200, 100, 50, 20, 10].map((denom) => (
                      <div key={denom} className="space-y-1">
                        <label className="font-semibold text-stone-700">₹{denom} Notes</label>
                        <input
                          type="number"
                          min="0"
                          value={denominations[denom] || ''}
                          onChange={(e) =>
                            setDenominations({ ...denominations, [denom]: Math.max(0, parseInt(e.target.value) || 0) })
                          }
                          className="w-full px-3 py-1.5 border border-stone-200 rounded-xl text-xs focus:ring-2 focus:ring-amber-500 focus:outline-none"
                          placeholder="0"
                        />
                        <span className="text-[10px] text-stone-400 block font-mono">
                          = ₹{(denominations[denom] || 0) * denom}
                        </span>
                      </div>
                    ))}
                    <div className="space-y-1">
                      <label className="font-semibold text-stone-700">Coins / Change</label>
                      <input
                        type="number"
                        min="0"
                        value={denominations.coins || ''}
                        onChange={(e) =>
                          setDenominations({ ...denominations, coins: Math.max(0, parseFloat(e.target.value) || 0) })
                        }
                        className="w-full px-3 py-1.5 border border-stone-200 rounded-xl text-xs focus:ring-2 focus:ring-amber-500 focus:outline-none"
                        placeholder="₹0.00"
                      />
                    </div>
                  </div>
                </div>
              </div>

              {/* Step 3: Variance & Execute */}
              <div className="space-y-6">
                <div className="bg-stone-50 border border-stone-200 rounded-2xl p-6 space-y-5 shadow-sm">
                  <h3 className="font-bold text-stone-900 text-base flex items-center gap-2">
                    <Lock size={18} className="text-amber-600" />
                    Step 3: Close Verification
                  </h3>

                  <div className="space-y-3 font-mono text-xs">
                    <div className="flex justify-between text-stone-600">
                      <span>Expected Cash:</span>
                      <span className="font-bold">₹{expectedCash.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-stone-600">
                      <span>Declared Cash:</span>
                      <span className="font-bold text-stone-900">₹{declaredCashVal.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between border-t border-stone-200 pt-2 text-sm font-extrabold">
                      <span>Variance:</span>
                      <span className={variance === 0 ? 'text-emerald-700' : 'text-rose-700'}>
                        {variance > 0 ? `+₹${variance}` : variance < 0 ? `-₹${Math.abs(variance)}` : '₹0.00 (Balanced)'}
                      </span>
                    </div>
                  </div>

                  {variance !== 0 && (
                    <div className="space-y-2">
                      <label className="block text-xs font-semibold text-stone-700">
                        Discrepancy Explanation <span className="text-rose-600">*</span>
                      </label>
                      <textarea
                        required
                        rows={3}
                        placeholder="Explain reason for drawer surplus or shortage..."
                        value={eodNotes}
                        onChange={(e) => setEodNotes(e.target.value)}
                        className="w-full px-3 py-2 border border-stone-300 rounded-xl text-xs focus:ring-2 focus:ring-amber-500 focus:outline-none"
                      />
                    </div>
                  )}

                  <button
                    onClick={handleExecuteEod}
                    disabled={closingInProgress || (!eodSummary?.can_close && !forceClose)}
                    className="w-full py-3 bg-amber-600 hover:bg-amber-700 text-white rounded-xl text-sm font-bold shadow-md transition disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    {closingInProgress ? 'Generating Z-Report...' : 'Execute EOD & Generate Z-Report'}
                    <ArrowRight size={16} />
                  </button>

                  <p className="text-[11px] text-stone-400 text-center">
                    Note: Closing EOD freezes daily sales and commits fiscal daily report.
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: CASH RECONCILIATION */}
      {activeTab === 'cash' && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">Opening Cash</span>
              <p className="text-xl font-bold text-stone-800 mt-1">₹{cashRecon?.summary?.total_opening_rupees || 0}</p>
            </div>
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">Total Cash Sales</span>
              <p className="text-xl font-bold text-stone-800 mt-1">₹{cashRecon?.summary?.total_cash_sales_rupees || 0}</p>
            </div>
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">Safe Drops</span>
              <p className="text-xl font-bold text-stone-800 mt-1">₹{cashRecon?.summary?.total_safe_drops_rupees || 0}</p>
            </div>
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">Net Drawer Variance</span>
              <p className={`text-xl font-bold mt-1 ${cashRecon?.summary?.is_balanced ? 'text-emerald-700' : 'text-rose-700'}`}>
                ₹{cashRecon?.summary?.net_variance_rupees || 0}
              </p>
            </div>
          </div>

          <div className="bg-white border border-stone-200 rounded-2xl overflow-hidden shadow-sm">
            <div className="p-4 border-b border-stone-100 font-bold text-sm text-stone-900">
              Shift Drawer Summary
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-stone-50 border-b border-stone-200 text-stone-500 font-semibold uppercase">
                <tr>
                  <th className="p-3.5">Cashier</th>
                  <th className="p-3.5">Opened</th>
                  <th className="p-3.5">Opening Float</th>
                  <th className="p-3.5">Cash Sales</th>
                  <th className="p-3.5">Declared</th>
                  <th className="p-3.5">Variance</th>
                  <th className="p-3.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 text-stone-700">
                {!cashRecon?.shifts || cashRecon.shifts.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="p-6 text-center text-stone-400">No shifts recorded for this date.</td>
                  </tr>
                ) : (
                  cashRecon.shifts.map((s) => (
                    <tr key={s.id} className="hover:bg-stone-50">
                      <td className="p-3.5 font-semibold text-stone-900">{s.opened_by_name}</td>
                      <td className="p-3.5 text-stone-500">{s.opened_at ? new Date(s.opened_at).toLocaleTimeString() : ''}</td>
                      <td className="p-3.5">₹{s.opening_cash}</td>
                      <td className="p-3.5">₹{s.total_sales_cash}</td>
                      <td className="p-3.5 font-bold">₹{s.closing_cash_declared ?? '—'}</td>
                      <td className="p-3.5">
                        <span className={`font-bold ${s.variance === 0 ? 'text-emerald-700' : 'text-rose-700'}`}>
                          ₹{s.variance}
                        </span>
                      </td>
                      <td className="p-3.5 uppercase text-[10px] font-bold">
                        <span className={`px-2 py-0.5 rounded ${s.status === 'open' ? 'bg-amber-100 text-amber-800' : 'bg-stone-100 text-stone-700'}`}>
                          {s.status}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: PAYMENT TENDER AUDIT */}
      {activeTab === 'payments' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">POS Recorded Total</span>
              <p className="text-2xl font-bold text-stone-900 mt-1">
                ₹{paymentRecon?.summary?.total_pos_recorded_rupees || 0}
              </p>
            </div>
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">Settlement Expected</span>
              <p className="text-2xl font-bold text-stone-900 mt-1">
                ₹{paymentRecon?.summary?.total_settlement_expected_rupees || 0}
              </p>
            </div>
            <div className="bg-white border border-stone-200 rounded-2xl p-4 shadow-sm">
              <span className="text-xs text-stone-400">Net Discrepancy</span>
              <p className={`text-2xl font-bold mt-1 ${paymentRecon?.summary?.is_reconciled ? 'text-emerald-700' : 'text-rose-700'}`}>
                ₹{paymentRecon?.summary?.net_discrepancy_rupees || 0}
              </p>
            </div>
          </div>

          <div className="bg-white border border-stone-200 rounded-2xl overflow-hidden shadow-sm">
            <div className="p-4 border-b border-stone-100 font-bold text-sm text-stone-900">
              Tender Channel Reconciliation
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-stone-50 border-b border-stone-200 text-stone-500 font-semibold uppercase">
                <tr>
                  <th className="p-3.5">Payment Method</th>
                  <th className="p-3.5">Transactions</th>
                  <th className="p-3.5">POS Recorded Total</th>
                  <th className="p-3.5">Settled / Gateway</th>
                  <th className="p-3.5">Discrepancy</th>
                  <th className="p-3.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100 text-stone-700">
                {paymentRecon?.tenders &&
                  Object.entries(paymentRecon.tenders).map(([method, val]) => (
                    <tr key={method} className="hover:bg-stone-50">
                      <td className="p-3.5 font-bold text-stone-900">{method}</td>
                      <td className="p-3.5">{val.tx_count}</td>
                      <td className="p-3.5 font-mono">₹{val.pos_total_rupees}</td>
                      <td className="p-3.5 font-mono">₹{val.settled_total_rupees}</td>
                      <td className="p-3.5 font-mono">
                        <span className={val.discrepancy === 0 ? 'text-emerald-700' : 'text-rose-700 font-bold'}>
                          ₹{val.discrepancy}
                        </span>
                      </td>
                      <td className="p-3.5">
                        {val.discrepancy === 0 ? (
                          <span className="text-emerald-700 font-semibold flex items-center gap-1">
                            <CheckCircle size={12} /> Reconciled
                          </span>
                        ) : (
                          <span className="text-rose-700 font-semibold flex items-center gap-1">
                            <AlertTriangle size={12} /> Action Needed
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: AUDITED P&L STATEMENT */}
      {activeTab === 'pnl' && (
        <div className="space-y-6">
          {/* CRITICAL PROVENANCE BANNER */}
          {pnlData?.provenance?.is_cogs_estimated ? (
            <div className="bg-amber-50 border-2 border-amber-300 rounded-2xl p-5 text-xs text-amber-900 space-y-1">
              <div className="font-extrabold flex items-center gap-2 text-amber-800 text-sm">
                <AlertTriangle size={18} />
                ESTIMATED FINANCIAL DATA NOTICE (BENCHMARK FALLBACK)
              </div>
              <p>
                <strong>Method:</strong> {pnlData.provenance.cogs_method} (32% food cost benchmark).
              </p>
              <p className="opacity-90">
                {pnlData.provenance.provenance_notes} Prime cost and net operating profits shown below are
                directional estimates and must NOT be certified as audited tax statements until recipe depletions are recorded.
              </p>
            </div>
          ) : (
            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 text-xs text-emerald-900 flex items-center gap-2">
              <CheckCircle size={18} className="text-emerald-600" />
              <span>
                <strong>100% AUDITED EXACT DATA:</strong> COGS computed directly from dish recipe batch depletions (
                {pnlData?.provenance?.recipe_snapshot_count || 0} recipe snapshots verified).
              </span>
            </div>
          )}

          <div className="bg-white border border-stone-200 rounded-3xl p-8 max-w-3xl mx-auto shadow-sm space-y-6">
            <div className="flex items-center justify-between border-b border-stone-200 pb-4">
              <div>
                <h3 className="text-xl font-extrabold text-stone-900">Profit & Loss Statement</h3>
                <p className="text-xs text-stone-500 font-mono">Period: {pnlMonth}</p>
              </div>
              <span
                className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
                  pnlData?.provenance?.is_cogs_estimated ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
                }`}
              >
                {pnlData?.provenance?.is_cogs_estimated ? 'Benchmark Estimate' : 'Audited Exact'}
              </span>
            </div>

            <div className="space-y-4 text-sm font-mono">
              {/* Sales */}
              <div className="space-y-2">
                <div className="flex justify-between text-stone-600">
                  <span>Gross Sales</span>
                  <span>₹{pnlData?.gross_sales || 0}</span>
                </div>
                <div className="flex justify-between text-stone-500 text-xs pl-4">
                  <span>Discounts Given</span>
                  <span>- ₹{pnlData?.discounts || 0}</span>
                </div>
                <div className="flex justify-between font-bold text-stone-900 pt-1 border-t border-stone-100">
                  <span>Net Sales</span>
                  <span>₹{pnlData?.net_sales || 0}</span>
                </div>
              </div>

              {/* COGS */}
              <div className="border-t border-stone-200 pt-3 space-y-2">
                <div className="flex justify-between items-center text-stone-700">
                  <span className="flex items-center gap-2">
                    Cost of Goods Sold (COGS)
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded font-sans font-bold ${
                        pnlData?.provenance?.is_cogs_estimated
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-emerald-100 text-emerald-800'
                      }`}
                    >
                      {pnlData?.provenance?.is_cogs_estimated ? '32% ESTIMATE' : 'AUDITED'}
                    </span>
                  </span>
                  <span>- ₹{pnlData?.cost_of_goods_sold || 0}</span>
                </div>
                <div className="flex justify-between font-bold text-emerald-800 pt-1">
                  <span>Gross Profit ({pnlData?.gross_margin_pct || 0}%)</span>
                  <span>₹{pnlData?.gross_profit || 0}</span>
                </div>
              </div>

              {/* Labor & Prime Cost */}
              <div className="border-t border-stone-200 pt-3 space-y-2">
                <div className="flex justify-between text-stone-700">
                  <span>Labor & Payroll Costs</span>
                  <span>- ₹{pnlData?.labor_cost || 0}</span>
                </div>
                <div className="flex justify-between text-stone-600 text-xs font-semibold pl-4">
                  <span>Prime Cost (COGS + Labor) [{pnlData?.prime_cost_pct || 0}% of sales]</span>
                  <span>₹{pnlData?.prime_cost || 0}</span>
                </div>
              </div>

              {/* Overheads */}
              <div className="border-t border-stone-200 pt-3 space-y-2">
                <div className="flex justify-between text-stone-700">
                  <span>Platform Commissions & Royalties</span>
                  <span>- ₹{pnlData?.operating_overheads?.total_overheads || 0}</span>
                </div>
              </div>

              {/* Net Operating Profit */}
              <div className="border-t-2 border-stone-800 pt-4 flex justify-between items-center text-lg font-extrabold text-stone-900">
                <div>
                  <div>NET OPERATING PROFIT</div>
                  <div className="text-xs text-stone-400 font-sans font-normal">
                    Margin: {pnlData?.net_margin_pct || 0}%
                  </div>
                </div>
                <div className={pnlData?.net_operating_profit >= 0 ? 'text-emerald-700' : 'text-rose-700'}>
                  ₹{pnlData?.net_operating_profit || 0}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
