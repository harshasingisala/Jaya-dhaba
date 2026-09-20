import React, { useState, useEffect } from 'react';
import {
  Tag, Send, PlusCircle, Calendar, Users, Percent,
  CheckCircle, AlertTriangle, ShieldCheck, Loader2, X
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

export default function CampaignBuilder() {
  const [activeTab, setActiveTab] = useState('coupons');
  const [coupons, setCoupons] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [segments, setSegments] = useState([]);
  const [loading, setLoading] = useState(true);

  // New Coupon Form
  const [showCouponModal, setShowCouponModal] = useState(false);
  const [couponForm, setCouponForm] = useState({
    code: '', title: '', type: 'percentage', value: '',
    min_order_value_rs: '500', usage_limit: '100', days_valid: '30'
  });
  const [savingCoupon, setSavingCoupon] = useState(false);

  // New Campaign Form
  const [showCampaignModal, setShowCampaignModal] = useState(false);
  const [campaignForm, setCampaignForm] = useState({
    title: '', channel: 'whatsapp', template_id: 'festive_offer', segment_id: ''
  });
  const [savingCampaign, setSavingCampaign] = useState(false);

  const { show: toast } = useToast();

  useEffect(() => {
    loadData();
  }, [activeTab]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [cpnRes, cmpRes, segRes] = await Promise.all([
        api.getCoupons(),
        api.getCampaigns(),
        api.getSegments(),
      ]);
      setCoupons(cpnRes.coupons || []);
      setCampaigns(cmpRes.campaigns || []);
      setSegments(segRes.segments || []);
    } catch (err) {
      toast(err.message || 'Failed to load campaign data', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateCampaign = async (e) => {
    e.preventDefault();
    setSavingCampaign(true);
    try {
      await api.createCampaign({
        title: campaignForm.title,
        channel: campaignForm.channel,
        template_id: campaignForm.template_id,
        segment_id: campaignForm.segment_id || null,
      });
      toast('Marketing campaign launched with strict pre-dispatch consent verification', 'success');
      setShowCampaignModal(false);
      setCampaignForm({ title: '', channel: 'whatsapp', template_id: 'festive_offer', segment_id: '' });
      loadData();
    } catch (err) {
      toast(err.message || 'Campaign creation failed', 'error');
    } finally {
      setSavingCampaign(false);
    }
  };

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4 border-b border-heritage-espresso/10 pb-6">
        <div>
          <p className="text-heritage-gold font-black uppercase tracking-[0.4em] text-[10px]">Growth & Conversions</p>
          <h1 className="text-4xl font-serif italic text-heritage-espresso">Campaign <span className="text-heritage-gold">Studio</span></h1>
          <p className="text-xs text-heritage-espresso/60 mt-1 font-mono">Zero-Trust Promo Codes • Channel-Authoritative Broadcasts • Opt-Out Guard</p>
        </div>
        <div className="flex items-center gap-3">
          {activeTab === 'campaigns' ? (
            <button
              onClick={() => setShowCampaignModal(true)}
              className="flex items-center gap-2 px-4 py-2.5 bg-heritage-espresso text-white rounded-2xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all shadow-md"
            >
              <Send size={15} />
              Launch Broadcast
            </button>
          ) : (
            <button
              onClick={() => toast('Coupons can be created or updated via backend campaign administration.', 'info')}
              className="flex items-center gap-2 px-4 py-2.5 bg-heritage-espresso text-white rounded-2xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all shadow-md"
            >
              <PlusCircle size={15} />
              New Coupon Code
            </button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-heritage-espresso/10 pb-2">
        <button
          onClick={() => setActiveTab('coupons')}
          className={`px-5 py-2 rounded-2xl text-xs font-black uppercase tracking-wider transition-all ${
            activeTab === 'coupons'
              ? 'bg-heritage-espresso text-white shadow-md'
              : 'text-heritage-espresso/60 hover:bg-white'
          }`}
        >
          <span className="flex items-center gap-2">
            <Tag size={14} />
            Promo Coupons ({coupons.length})
          </span>
        </button>
        <button
          onClick={() => setActiveTab('campaigns')}
          className={`px-5 py-2 rounded-2xl text-xs font-black uppercase tracking-wider transition-all ${
            activeTab === 'campaigns'
              ? 'bg-heritage-espresso text-white shadow-md'
              : 'text-heritage-espresso/60 hover:bg-white'
          }`}
        >
          <span className="flex items-center gap-2">
            <Send size={14} />
            Marketing Broadcasts ({campaigns.length})
          </span>
        </button>
      </div>

      {/* Zero Trust Info Banner */}
      <div className="p-4 bg-white rounded-2xl border border-heritage-espresso/10 flex items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-3">
          <ShieldCheck className="text-emerald-600 shrink-0" size={20} />
          <div>
            <span className="font-bold text-heritage-espresso">Channel Consent & Zero-Trust Verification: </span>
            <span className="text-heritage-espresso/70">
              Discounts, order totals, and customer IDs are strictly server-derived. Messages undergo pre-dispatch live opt-out re-checks.
            </span>
          </div>
        </div>
      </div>

      {/* Content */}
      {loading ? (
        <div className="p-16 text-center text-heritage-espresso/60 flex items-center justify-center gap-3">
          <Loader2 className="animate-spin text-heritage-gold" size={22} />
          <span>Loading studio entities...</span>
        </div>
      ) : activeTab === 'coupons' ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {coupons.length === 0 ? (
            <div className="col-span-3 p-12 bg-white rounded-3xl border border-heritage-espresso/10 text-center text-heritage-espresso/50 text-sm">
              No active coupon codes registered in database.
            </div>
          ) : (
            coupons.map((c) => (
              <div key={c.id} className="p-5 bg-white rounded-3xl border border-heritage-espresso/10 space-y-4 hover:shadow-md transition-shadow">
                <div className="flex justify-between items-start">
                  <div>
                    <span className="px-2.5 py-1 bg-heritage-gold/15 text-heritage-espresso font-mono font-bold text-xs rounded-xl border border-heritage-gold/30">
                      {c.code}
                    </span>
                    <h3 className="text-lg font-serif italic text-heritage-espresso mt-2">{c.title || c.code}</h3>
                  </div>
                  <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase ${
                    c.active ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-600'
                  }`}>
                    {c.active ? 'Active' : 'Inactive'}
                  </span>
                </div>

                <div className="pt-2 border-t border-heritage-espresso/5 space-y-1.5 text-xs text-heritage-espresso/70">
                  <div className="flex justify-between">
                    <span>Discount:</span>
                    <span className="font-bold text-heritage-espresso">
                      {c.type === 'percentage' ? `${c.value}% Off` : `₹${(c.value / 100).toFixed(2)} Flat`}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Usage Count:</span>
                    <span className="font-mono text-heritage-espresso font-bold">
                      {c.usage_count} / {c.usage_limit || '∞'}
                    </span>
                  </div>
                  <div className="flex justify-between text-[11px] text-heritage-espresso/50">
                    <span>Valid until:</span>
                    <span>{c.end_date ? new Date(c.end_date).toLocaleDateString('en-IN') : 'No Expiry'}</span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="bg-white rounded-3xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="p-5 border-b border-heritage-espresso/10">
            <h2 className="text-sm font-black uppercase tracking-wider text-heritage-espresso">Broadcast Campaigns</h2>
          </div>
          {campaigns.length === 0 ? (
            <div className="p-12 text-center text-heritage-espresso/50 text-sm">
              No marketing broadcast campaigns launched yet.
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-espresso/[0.02] border-b border-heritage-espresso/10 text-heritage-espresso/60 font-black uppercase tracking-wider">
                <tr>
                  <th className="p-4">Campaign Title</th>
                  <th className="p-4">Channel</th>
                  <th className="p-4">Template</th>
                  <th className="p-4">Status</th>
                  <th className="p-4">Messages Dispatched</th>
                  <th className="p-4">Created At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {campaigns.map((camp) => (
                  <tr key={camp.id} className="hover:bg-heritage-gold/5 transition-colors">
                    <td className="p-4 font-bold text-heritage-espresso">{camp.title}</td>
                    <td className="p-4 font-mono uppercase text-[11px]">
                      <span className="px-2 py-0.5 rounded-lg bg-heritage-stone/40 text-heritage-espresso">
                        {camp.channel}
                      </span>
                    </td>
                    <td className="p-4 font-mono text-heritage-espresso/70">{camp.template_id}</td>
                    <td className="p-4">
                      <span className="px-2 py-0.5 bg-emerald-100 text-emerald-800 rounded-full text-[10px] font-bold">
                        {camp.status}
                      </span>
                    </td>
                    <td className="p-4 font-bold font-mono">{camp.total_sent || 0}</td>
                    <td className="p-4 text-heritage-espresso/50 font-mono text-[11px]">
                      {camp.created_at ? new Date(camp.created_at).toLocaleDateString('en-IN') : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Launch Campaign Modal */}
      {showCampaignModal && (
        <div className="fixed inset-0 bg-heritage-espresso/50 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-md w-full p-6 space-y-6 shadow-2xl border border-heritage-espresso/10">
            <div className="flex justify-between items-center">
              <div>
                <h3 className="text-lg font-serif italic text-heritage-espresso">Launch Marketing Broadcast</h3>
                <p className="text-xs text-heritage-espresso/60">Strictly respects individual channel consent & opt-outs.</p>
              </div>
              <button onClick={() => setShowCampaignModal(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateCampaign} className="space-y-4">
              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Campaign Title
                </label>
                <input
                  type="text"
                  placeholder="E.g. Diwali Biryani Special"
                  value={campaignForm.title}
                  onChange={(e) => setCampaignForm({ ...campaignForm, title: e.target.value })}
                  required
                  className="w-full p-3 bg-white border border-heritage-espresso/10 rounded-xl text-xs focus:outline-none focus:border-heritage-gold"
                />
              </div>

              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Delivery Channel
                </label>
                <select
                  value={campaignForm.channel}
                  onChange={(e) => setCampaignForm({ ...campaignForm, channel: e.target.value })}
                  className="w-full p-3 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-xl text-xs"
                >
                  <option value="whatsapp">WhatsApp (Requires whatsapp_consent)</option>
                  <option value="sms">SMS (Requires sms_consent)</option>
                  <option value="email">Email (Requires email_consent)</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-heritage-espresso/60 mb-1">
                  Template
                </label>
                <select
                  value={campaignForm.template_id}
                  onChange={(e) => setCampaignForm({ ...campaignForm, template_id: e.target.value })}
                  className="w-full p-3 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-xl text-xs"
                >
                  <option value="festive_offer">Festive Feast Invitation</option>
                  <option value="loyalty_reminder">Loyalty Points Balance Reminder</option>
                  <option value="winback_offer">We Miss You Win-back</option>
                </select>
              </div>

              <div className="p-3 bg-emerald-50 rounded-xl border border-emerald-200 text-[11px] text-emerald-800 space-y-1">
                <p className="font-bold">Consent Guarantee:</p>
                <p>• Customers who opted out of this specific channel are automatically omitted.</p>
                <p>• Pre-dispatch live re-checks ensure queued messages do not bypass subsequent opt-outs.</p>
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCampaignModal(false)}
                  className="px-4 py-2.5 rounded-xl border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingCampaign}
                  className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 flex items-center gap-2"
                >
                  {savingCampaign && <Loader2 className="animate-spin" size={14} />}
                  Launch Broadcast
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
