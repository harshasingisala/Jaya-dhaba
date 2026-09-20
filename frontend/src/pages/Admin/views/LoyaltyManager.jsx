import React, { useState, useEffect } from 'react';
import {
  Award, Sliders, History, PlusCircle, ArrowUpRight, ArrowDownRight,
  ShieldCheck, AlertCircle, Loader2, RefreshCw, X
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

export default function LoyaltyManager() {
  const [policy, setPolicy] = useState(null);
  const [ledger, setLedger] = useState([]);
  const [loading, setLoading] = useState(true);
  const [eventTypeFilter, setEventTypeFilter] = useState('');
  const [showAdjustModal, setShowAdjustModal] = useState(false);
  const [adjustData, setAdjustData] = useState({ customer_id: '', delta: '', reason: '' });
  const [adjusting, setAdjusting] = useState(false);
  const [customers, setCustomers] = useState([]);
  const { show: toast } = useToast();

  useEffect(() => {
    loadData();
  }, [eventTypeFilter]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [polRes, ledgerRes, custRes] = await Promise.all([
        api.getLoyaltyPolicy(),
        api.getLoyaltyLedger(eventTypeFilter ? { event_type: eventTypeFilter } : {}),
        api.getCustomers(),
      ]);
      setPolicy(polRes.policy || null);
      setLedger(ledgerRes.entries || []);
      setCustomers(custRes.customers || []);
    } catch (err) {
      toast(err.message || 'Failed to load loyalty details', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleAdjust = async (e) => {
    e.preventDefault();
    if (!adjustData.customer_id || !adjustData.delta || !adjustData.reason) {
      toast('All fields including mandatory reason are required for auditing', 'error');
      return;
    }
    setAdjusting(true);
    try {
      await api.adjustLoyaltyPoints({
        customer_id: adjustData.customer_id,
        delta: parseInt(adjustData.delta, 10),
        reason: adjustData.reason,
      });
      toast('Loyalty adjustment committed to immutable ledger', 'success');
      setShowAdjustModal(false);
      setAdjustData({ customer_id: '', delta: '', reason: '' });
      loadData();
    } catch (err) {
      toast(err.message || 'Adjustment failed', 'error');
    } finally {
      setAdjusting(false);
    }
  };

  const TIERS = [
    { name: 'Bronze', spend: '₹0', multiplier: '1.0x', color: 'border-orange-200 bg-orange-50/50' },
    { name: 'Silver', spend: '₹5,000', multiplier: '1.25x', color: 'border-slate-200 bg-slate-50/50' },
    { name: 'Gold', spend: '₹15,000', multiplier: '1.50x', color: 'border-amber-200 bg-amber-50/50' },
    { name: 'Platinum', spend: '₹50,000', multiplier: '2.00x', color: 'border-purple-200 bg-purple-50/50' },
  ];

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4 border-b border-heritage-espresso/10 pb-6">
        <div>
          <p className="text-heritage-gold font-black uppercase tracking-[0.4em] text-[10px]">Tiered Loyalty Engine</p>
          <h1 className="text-4xl font-serif italic text-heritage-espresso">Loyalty <span className="text-heritage-gold">Ledger & Tiers</span></h1>
          <p className="text-xs text-heritage-espresso/60 mt-1 font-mono">Immutable Double-Entry Ledger • 7 Serialization Mutations • Customer-Level Locking</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowAdjustModal(true)}
            className="flex items-center gap-2 px-4 py-2.5 bg-heritage-espresso text-white rounded-2xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all shadow-md"
          >
            <PlusCircle size={15} />
            Audited Adjustment
          </button>
        </div>
      </div>

      {/* Tier Multipliers Grid */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {TIERS.map((t) => (
          <div key={t.name} className={`p-5 rounded-3xl border ${t.color} relative overflow-hidden`}>
            <div className="flex justify-between items-start">
              <div>
                <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Tier</span>
                <h3 className="text-xl font-serif italic text-heritage-espresso">{t.name}</h3>
              </div>
              <span className="text-sm font-bold text-heritage-gold font-mono">{t.multiplier}</span>
            </div>
            <div className="mt-4 pt-4 border-t border-heritage-espresso/5 flex justify-between items-center text-xs">
              <span className="text-heritage-espresso/50">Qualifying Spend:</span>
              <span className="font-bold text-heritage-espresso font-mono">{t.spend}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Financial Rule Strip */}
      <div className="p-4 bg-white rounded-2xl border border-heritage-espresso/10 flex flex-wrap items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-3">
          <ShieldCheck className="text-emerald-600 shrink-0" size={20} />
          <div>
            <span className="font-bold text-heritage-espresso">Authoritative Earning Base: </span>
            <span className="text-heritage-espresso/70 font-mono">
              Net Taxable Subtotal (Order.subtotal − coupon_discount − loyalty_discount)
            </span>
          </div>
        </div>
        <div className="flex items-center gap-6 font-mono text-heritage-espresso/80">
          <span>Rate: 1 pt / ₹1.00</span>
          <span>•</span>
          <span>Redemption: 1 pt = ₹0.25</span>
          <span>•</span>
          <span>Max Order Cap: 20%</span>
        </div>
      </div>

      {/* Ledger Table */}
      <div className="bg-white rounded-3xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
        <div className="p-5 border-b border-heritage-espresso/10 flex flex-wrap justify-between items-center gap-4">
          <div>
            <h2 className="text-sm font-black uppercase tracking-wider text-heritage-espresso">Immutable Loyalty Ledger</h2>
            <p className="text-[10px] text-heritage-espresso/50 font-mono">Every balance mutation is append-only with actor & reason audit logs</p>
          </div>
          <div className="flex items-center gap-3">
            <select
              value={eventTypeFilter}
              onChange={(e) => setEventTypeFilter(e.target.value)}
              className="px-3 py-2 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-xl text-xs font-mono"
            >
              <option value="">All Event Types</option>
              <option value="EARN">EARN</option>
              <option value="REDEEM">REDEEM</option>
              <option value="REFUND_REVERSAL">REFUND_REVERSAL</option>
              <option value="BONUS">BONUS</option>
              <option value="ADJUSTMENT">ADJUSTMENT</option>
              <option value="CORRECTION">CORRECTION</option>
              <option value="EXPIRY">EXPIRY</option>
            </select>
            <button
              onClick={loadData}
              className="p-2 border border-heritage-espresso/10 rounded-xl hover:bg-heritage-gold/10 transition-colors"
            >
              <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            </button>
          </div>
        </div>

        {loading ? (
          <div className="p-12 text-center text-heritage-espresso/60 flex items-center justify-center gap-3">
            <Loader2 className="animate-spin text-heritage-gold" size={20} />
            <span>Streaming ledger records...</span>
          </div>
        ) : ledger.length === 0 ? (
          <div className="p-12 text-center text-heritage-espresso/50 text-sm">
            No ledger entries found.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-espresso/[0.02] border-b border-heritage-espresso/10 text-heritage-espresso/60 font-black uppercase tracking-wider">
                <tr>
                  <th className="p-4">Timestamp</th>
                  <th className="p-4">Event Type</th>
                  <th className="p-4">Customer ID</th>
                  <th className="p-4">Points Delta</th>
                  <th className="p-4">Reason / Notes</th>
                  <th className="p-4">Actor</th>
                  <th className="p-4 font-mono">Idempotency Key</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {ledger.map((entry) => (
                  <tr key={entry.id} className="hover:bg-heritage-gold/5 transition-colors font-mono">
                    <td className="p-4 text-heritage-espresso/60 text-[11px]">
                      {entry.created_at ? new Date(entry.created_at).toLocaleString('en-IN') : '—'}
                    </td>
                    <td className="p-4">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        entry.event_type === 'EARN' ? 'bg-emerald-100 text-emerald-800' :
                        entry.event_type === 'REDEEM' ? 'bg-rose-100 text-rose-800' :
                        entry.event_type === 'REFUND_REVERSAL' ? 'bg-amber-100 text-amber-800' :
                        'bg-slate-100 text-slate-800'
                      }`}>
                        {entry.event_type}
                      </span>
                    </td>
                    <td className="p-4 text-heritage-espresso/80">
                      {entry.customer_id ? entry.customer_id.slice(0, 8) + '...' : '—'}
                    </td>
                    <td className="p-4 font-bold text-sm">
                      <span className={entry.delta > 0 ? 'text-emerald-600' : 'text-rose-600'}>
                        {entry.delta > 0 ? `+${entry.delta}` : entry.delta}
                      </span>
                    </td>
                    <td className="p-4 font-sans text-heritage-espresso/70 max-w-xs truncate">
                      {entry.reason || '—'}
                    </td>
                    <td className="p-4 text-heritage-espresso/60 text-[11px]">
                      {entry.actor || 'system'}
                    </td>
                    <td className="p-4 text-[10px] text-heritage-espresso/40 truncate max-w-[140px]">
                      {entry.idempotency_key}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Manual Adjustment Modal */}
      {showAdjustModal && (
        <div className="fixed inset-0 bg-heritage-espresso/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-6 shadow-2xl border border-heritage-espresso/10">
            <div className="flex justify-between items-center">
              <div>
                <h3 className="text-lg font-serif italic text-heritage-espresso">Manual Loyalty Adjustment</h3>
                <p className="text-xs text-heritage-espresso/60">Creates an explicit audited ledger entry with mandatory reason.</p>
              </div>
              <button onClick={() => setShowAdjustModal(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleAdjust} className="space-y-4">
              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Customer
                </label>
                <select
                  value={adjustData.customer_id}
                  onChange={(e) => setAdjustData({ ...adjustData, customer_id: e.target.value })}
                  required
                  className="w-full p-3 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-xl text-xs"
                >
                  <option value="">Select customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name || 'Unnamed'} ({c.phone || c.email || c.id.slice(0, 8)}) — Bal: {c.loyalty_balance} pts
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Points Delta (e.g. +50 or -20)
                </label>
                <input
                  type="number"
                  placeholder="+50 or -20"
                  value={adjustData.delta}
                  onChange={(e) => setAdjustData({ ...adjustData, delta: e.target.value })}
                  required
                  className="w-full p-3 bg-white border border-heritage-espresso/10 rounded-xl text-xs focus:outline-none focus:border-heritage-gold"
                />
              </div>

              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Mandatory Audit Reason
                </label>
                <textarea
                  placeholder="E.g. Guest goodwill for table delay order #1042..."
                  value={adjustData.reason}
                  onChange={(e) => setAdjustData({ ...adjustData, reason: e.target.value })}
                  required
                  rows={3}
                  className="w-full p-3 bg-white border border-heritage-espresso/10 rounded-xl text-xs focus:outline-none focus:border-heritage-gold"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAdjustModal(false)}
                  className="px-4 py-2.5 rounded-xl border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={adjusting}
                  className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 flex items-center gap-2"
                >
                  {adjusting && <Loader2 className="animate-spin" size={14} />}
                  Commit Adjustment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
