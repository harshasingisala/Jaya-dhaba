import React, { useState, useEffect } from 'react';
import {
  Users, Search, UserCheck, ShieldAlert, ArrowRightLeft,
  Phone, Mail, Award, CheckCircle2, XCircle, Edit3, X, Eye, Loader2
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

export default function CustomerCommandCenter() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [showMergeModal, setShowMergeModal] = useState(false);
  const [sourceMergeId, setSourceMergeId] = useState('');
  const [targetMergeId, setTargetMergeId] = useState('');
  const [merging, setMerging] = useState(false);
  const { show: toast } = useToast();

  useEffect(() => {
    loadCustomers();
  }, [query]);

  const loadCustomers = async () => {
    setLoading(true);
    try {
      const res = await api.getCustomers(query);
      setCustomers(res.customers || []);
    } catch (err) {
      toast(err.message || 'Failed to load customers', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleMerge = async (e) => {
    e.preventDefault();
    if (!sourceMergeId || !targetMergeId) {
      toast('Please select both source and target customers', 'error');
      return;
    }
    if (sourceMergeId === targetMergeId) {
      toast('Cannot merge a customer into themselves', 'error');
      return;
    }
    setMerging(true);
    try {
      await api.mergeCustomers(sourceMergeId, targetMergeId);
      toast('Customers merged successfully. Loyalty balances & spend aggregated.', 'success');
      setShowMergeModal(false);
      setSourceMergeId('');
      setTargetMergeId('');
      loadCustomers();
    } catch (err) {
      toast(err.message || 'Merge failed', 'error');
    } finally {
      setMerging(false);
    }
  };

  const getTierBadge = (tier) => {
    const t = (tier || 'bronze').toLowerCase();
    const map = {
      platinum: 'bg-purple-100 text-purple-900 border-purple-300',
      gold: 'bg-amber-100 text-amber-900 border-amber-300',
      silver: 'bg-slate-100 text-slate-800 border-slate-300',
      bronze: 'bg-orange-50 text-orange-800 border-orange-200',
    };
    return (
      <span className={`px-2.5 py-1 text-[10px] font-black uppercase tracking-wider rounded-full border ${map[t] || map.bronze}`}>
        {t}
      </span>
    );
  };

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4 border-b border-heritage-espresso/10 pb-6">
        <div>
          <p className="text-heritage-gold font-black uppercase tracking-[0.4em] text-[10px]">Customer Relationship Management</p>
          <h1 className="text-4xl font-serif italic text-heritage-espresso">Customer <span className="text-heritage-gold">Command Center</span></h1>
          <p className="text-xs text-heritage-espresso/60 mt-1 font-mono">Unified Identity • Server-Side PII Masking • Customer 360</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowMergeModal(true)}
            className="flex items-center gap-2 px-4 py-2.5 bg-heritage-espresso text-white rounded-2xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all shadow-md"
          >
            <ArrowRightLeft size={15} />
            Merge Identity
          </button>
        </div>
      </div>

      {/* Search & KPIs */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="md:col-span-2 relative">
          <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-heritage-espresso/40" />
          <input
            type="text"
            placeholder="Search by name, phone (+91...), or email..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full pl-12 pr-4 py-3 bg-white border border-heritage-espresso/10 rounded-2xl text-sm focus:outline-none focus:border-heritage-gold transition-all shadow-sm"
          />
        </div>
        <div className="bg-white p-4 rounded-2xl border border-heritage-espresso/10 flex items-center justify-between">
          <div>
            <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">Total Profiles</p>
            <p className="text-2xl font-bold text-heritage-espresso mt-0.5">{customers.length}</p>
          </div>
          <Users className="text-heritage-gold/50" size={28} />
        </div>
        <div className="bg-white p-4 rounded-2xl border border-heritage-espresso/10 flex items-center justify-between">
          <div>
            <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">Gold & Platinum VIPs</p>
            <p className="text-2xl font-bold text-heritage-gold mt-0.5">
              {customers.filter(c => ['gold', 'platinum'].includes((c.loyalty_tier || '').toLowerCase())).length}
            </p>
          </div>
          <Award className="text-heritage-gold/50" size={28} />
        </div>
      </div>

      {/* Customer Registry Table */}
      <div className="bg-white rounded-3xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
        <div className="p-5 border-b border-heritage-espresso/10 flex justify-between items-center">
          <h2 className="text-sm font-black uppercase tracking-wider text-heritage-espresso">Customer Registry</h2>
          <span className="text-xs text-heritage-espresso/50 font-mono">Protected by Role-Based PII Masking</span>
        </div>
        {loading ? (
          <div className="p-12 text-center text-heritage-espresso/60 flex items-center justify-center gap-3">
            <Loader2 className="animate-spin text-heritage-gold" size={20} />
            <span>Loading customer profiles...</span>
          </div>
        ) : customers.length === 0 ? (
          <div className="p-12 text-center text-heritage-espresso/50 text-sm">
            No customer profiles match your search query.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-espresso/[0.02] border-b border-heritage-espresso/10 text-heritage-espresso/60 font-black uppercase tracking-wider">
                <tr>
                  <th className="p-4">Customer</th>
                  <th className="p-4">Contact (Masked)</th>
                  <th className="p-4">Tier</th>
                  <th className="p-4">Loyalty Balance</th>
                  <th className="p-4">Spend (₹)</th>
                  <th className="p-4">Orders</th>
                  <th className="p-4">Channel Consents</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {customers.map((c) => (
                  <tr key={c.id} className="hover:bg-heritage-gold/5 transition-colors">
                    <td className="p-4">
                      <div className="font-bold text-heritage-espresso">{c.name || 'Unnamed Guest'}</div>
                      <div className="text-[10px] text-heritage-espresso/40 font-mono">{c.id.slice(0, 8)}...</div>
                    </td>
                    <td className="p-4 font-mono text-heritage-espresso/80">
                      <div>{c.phone || '—'}</div>
                      <div className="text-[10px] text-heritage-espresso/50">{c.email || '—'}</div>
                    </td>
                    <td className="p-4">{getTierBadge(c.loyalty_tier)}</td>
                    <td className="p-4 font-bold text-heritage-gold">
                      {c.loyalty_balance} pts
                    </td>
                    <td className="p-4 font-semibold">
                      ₹{((c.total_spend_paise || 0) / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                    </td>
                    <td className="p-4">{c.total_orders || 0}</td>
                    <td className="p-4">
                      <div className="flex items-center gap-1.5 text-[10px]">
                        <span title="WhatsApp Consent" className={c.whatsapp_consent ? 'text-emerald-600 font-bold' : 'text-heritage-espresso/30'}>WA</span>
                        <span>•</span>
                        <span title="SMS Consent" className={c.sms_consent ? 'text-emerald-600 font-bold' : 'text-heritage-espresso/30'}>SMS</span>
                        <span>•</span>
                        <span title="Email Consent" className={c.email_consent ? 'text-emerald-600 font-bold' : 'text-heritage-espresso/30'}>Email</span>
                      </div>
                    </td>
                    <td className="p-4 text-right">
                      <button
                        onClick={() => setSelectedCustomer(c)}
                        className="px-3 py-1.5 bg-heritage-gold/10 text-heritage-espresso rounded-xl text-[10px] font-black uppercase tracking-wider hover:bg-heritage-gold hover:text-white transition-all inline-flex items-center gap-1"
                      >
                        <Eye size={12} />
                        View 360
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Customer 360 Detail Drawer */}
      {selectedCustomer && (
        <div className="fixed inset-0 bg-heritage-espresso/50 backdrop-blur-sm z-50 flex justify-end">
          <div className="bg-white w-full max-w-md h-full p-6 overflow-y-auto space-y-6 shadow-2xl animate-in slide-in-from-right duration-300">
            <div className="flex justify-between items-center border-b border-heritage-espresso/10 pb-4">
              <div>
                <h3 className="text-xl font-serif italic text-heritage-espresso">Customer 360 View</h3>
                <p className="text-[10px] text-heritage-espresso/50 font-mono">ID: {selectedCustomer.id}</p>
              </div>
              <button
                onClick={() => setSelectedCustomer(null)}
                className="p-2 text-heritage-espresso/40 hover:text-heritage-espresso rounded-full"
              >
                <X size={18} />
              </button>
            </div>

            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-heritage-gold/10 border border-heritage-gold/20 flex justify-between items-center">
                <div>
                  <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Loyalty Tier</p>
                  <p className="text-2xl font-serif italic text-heritage-espresso capitalize">{selectedCustomer.loyalty_tier || 'Bronze'}</p>
                </div>
                <div className="text-right">
                  <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Current Balance</p>
                  <p className="text-2xl font-bold text-heritage-gold">{selectedCustomer.loyalty_balance} pts</p>
                  <p className="text-[10px] text-heritage-espresso/60 font-mono">Value: ₹{(selectedCustomer.loyalty_balance * 0.25).toFixed(2)}</p>
                </div>
              </div>

              <div className="bg-heritage-espresso/[0.02] p-4 rounded-2xl space-y-2 text-xs border border-heritage-espresso/10">
                <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Customer Profile</p>
                <div className="flex justify-between py-1 border-b border-heritage-espresso/5">
                  <span className="text-heritage-espresso/60">Name:</span>
                  <span className="font-bold text-heritage-espresso">{selectedCustomer.name || '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-heritage-espresso/5">
                  <span className="text-heritage-espresso/60">Phone (Masked):</span>
                  <span className="font-mono text-heritage-espresso">{selectedCustomer.phone || '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-heritage-espresso/5">
                  <span className="text-heritage-espresso/60">Email (Masked):</span>
                  <span className="font-mono text-heritage-espresso">{selectedCustomer.email || '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-heritage-espresso/5">
                  <span className="text-heritage-espresso/60">Total Lifetime Spend:</span>
                  <span className="font-bold text-heritage-espresso">
                    ₹{((selectedCustomer.total_spend_paise || 0) / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-heritage-espresso/60">Total Orders:</span>
                  <span className="font-bold text-heritage-espresso">{selectedCustomer.total_orders || 0}</span>
                </div>
              </div>

              {/* Consent Authority */}
              <div className="bg-heritage-espresso/[0.02] p-4 rounded-2xl space-y-2 text-xs border border-heritage-espresso/10">
                <p className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/60">Authoritative Consent Registry</p>
                <div className="grid grid-cols-2 gap-2 mt-2">
                  <div className="p-2 bg-white rounded-xl border border-heritage-espresso/5 flex items-center justify-between">
                    <span>Marketing Opt-in</span>
                    {selectedCustomer.marketing_consent ? <CheckCircle2 size={16} className="text-emerald-600" /> : <XCircle size={16} className="text-rose-500" />}
                  </div>
                  <div className="p-2 bg-white rounded-xl border border-heritage-espresso/5 flex items-center justify-between">
                    <span>WhatsApp</span>
                    {selectedCustomer.whatsapp_consent ? <CheckCircle2 size={16} className="text-emerald-600" /> : <XCircle size={16} className="text-rose-500" />}
                  </div>
                  <div className="p-2 bg-white rounded-xl border border-heritage-espresso/5 flex items-center justify-between">
                    <span>SMS Direct</span>
                    {selectedCustomer.sms_consent ? <CheckCircle2 size={16} className="text-emerald-600" /> : <XCircle size={16} className="text-rose-500" />}
                  </div>
                  <div className="p-2 bg-white rounded-xl border border-heritage-espresso/5 flex items-center justify-between">
                    <span>Email Digest</span>
                    {selectedCustomer.email_consent ? <CheckCircle2 size={16} className="text-emerald-600" /> : <XCircle size={16} className="text-rose-500" />}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Merge Modal */}
      {showMergeModal && (
        <div className="fixed inset-0 bg-heritage-espresso/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-6 shadow-2xl border border-heritage-espresso/10">
            <div className="flex justify-between items-center">
              <div>
                <h3 className="text-lg font-serif italic text-heritage-espresso">Merge Customer Identities</h3>
                <p className="text-xs text-heritage-espresso/60">Combine duplicate accounts safely with audited ledger transfer.</p>
              </div>
              <button onClick={() => setShowMergeModal(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleMerge} className="space-y-4">
              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Source Customer (Will be archived)
                </label>
                <select
                  value={sourceMergeId}
                  onChange={(e) => setSourceMergeId(e.target.value)}
                  required
                  className="w-full p-3 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-xl text-xs"
                >
                  <option value="">Select source customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name || 'Unnamed'} ({c.phone || c.email || c.id.slice(0, 8)}) — {c.loyalty_balance} pts
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Target Customer (Will retain merged balance)
                </label>
                <select
                  value={targetMergeId}
                  onChange={(e) => setTargetMergeId(e.target.value)}
                  required
                  className="w-full p-3 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-xl text-xs"
                >
                  <option value="">Select target customer...</option>
                  {customers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name || 'Unnamed'} ({c.phone || c.email || c.id.slice(0, 8)}) — {c.loyalty_balance} pts
                    </option>
                  ))}
                </select>
              </div>

              <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 text-[11px] text-amber-800 space-y-1">
                <p className="font-bold">Authoritative Atomic Transfer:</p>
                <p>• Source's loyalty points and order history are transferred to Target.</p>
                <p>• Source status becomes 'merged'. An immutable CustomerMergeLog is created.</p>
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowMergeModal(false)}
                  className="px-4 py-2.5 rounded-xl border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={merging}
                  className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 flex items-center gap-2"
                >
                  {merging && <Loader2 className="animate-spin" size={14} />}
                  Confirm Merge
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
