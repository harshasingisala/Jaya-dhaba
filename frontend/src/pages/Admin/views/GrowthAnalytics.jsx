import React, { useState, useEffect } from 'react';
import {
  TrendingUp, Award, Tag, Users, BarChart3, PieChart,
  ShieldCheck, RefreshCw, Loader2, ArrowUpRight
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

export default function GrowthAnalytics() {
  const [overview, setOverview] = useState(null);
  const [loyalty, setLoyalty] = useState(null);
  const [coupons, setCoupons] = useState(null);
  const [rfm, setRfm] = useState({});
  const [loading, setLoading] = useState(true);
  const { show: toast } = useToast();

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [ovRes, loyRes, cpnRes, rfmRes] = await Promise.all([
        api.getGrowthOverview(),
        api.getGrowthLoyalty(),
        api.getGrowthCoupons(),
        api.getGrowthRfm(),
      ]);
      setOverview(ovRes);
      setLoyalty(loyRes);
      setCoupons(cpnRes);
      setRfm(rfmRes.tier_distribution || {});
    } catch (err) {
      toast(err.message || 'Failed to load growth intelligence', 'error');
    } finally {
      setLoading(false);
    }
  };

  const RFM_DESCRIPTIONS = {
    champions: 'High recency, high frequency, top spenders. Best advocates for loyalty & referrals.',
    loyal: 'Consistent regulars who dine frequently and have high lifetime value.',
    at_risk: 'High spenders who have not visited recently. Prime target for win-back campaigns.',
    hibernating: 'Low spenders with long inactivity. Low engagement risk.',
    promising: 'Recent visitors with potential for frequent dining.',
    need_attention: 'Above average frequency but slipping recency.',
  };

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4 border-b border-heritage-espresso/10 pb-6">
        <div>
          <p className="text-heritage-gold font-black uppercase tracking-[0.4em] text-[10px]">Growth Intelligence Suite</p>
          <h1 className="text-4xl font-serif italic text-heritage-espresso">Growth <span className="text-heritage-gold">& RFM Analytics</span></h1>
          <p className="text-xs text-heritage-espresso/60 mt-1 font-mono">
            Deterministic RFM Engine • IST Calendar Boundaries • Authoritative Settlement Attribution
          </p>
        </div>
        <button
          onClick={loadData}
          className="flex items-center gap-2 px-4 py-2.5 border border-heritage-espresso/10 bg-white rounded-2xl text-xs font-bold text-heritage-espresso hover:bg-heritage-gold/10 transition-all shadow-sm"
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          Refresh Stats
        </button>
      </div>

      {loading ? (
        <div className="p-20 text-center text-heritage-espresso/60 flex items-center justify-center gap-3">
          <Loader2 className="animate-spin text-heritage-gold" size={24} />
          <span>Computing growth intelligence metrics...</span>
        </div>
      ) : (
        <>
          {/* Top KPI Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="p-5 bg-white rounded-3xl border border-heritage-espresso/10 space-y-2 shadow-sm">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">Active Customers</span>
                <Users className="text-heritage-gold" size={18} />
              </div>
              <p className="text-3xl font-bold text-heritage-espresso font-mono">
                {overview?.total_customers || 0}
              </p>
              <p className="text-[10px] text-heritage-espresso/50 font-mono">Deduplicated customer profiles</p>
            </div>

            <div className="p-5 bg-white rounded-3xl border border-heritage-espresso/10 space-y-2 shadow-sm">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">Points Issued</span>
                <Award className="text-emerald-600" size={18} />
              </div>
              <p className="text-3xl font-bold text-emerald-600 font-mono">
                {loyalty?.points_issued || 0}
              </p>
              <p className="text-[10px] text-heritage-espresso/50 font-mono">
                Authoritative EARN transactions
              </p>
            </div>

            <div className="p-5 bg-white rounded-3xl border border-heritage-espresso/10 space-y-2 shadow-sm">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">Points Redeemed</span>
                <ArrowUpRight className="text-rose-600" size={18} />
              </div>
              <p className="text-3xl font-bold text-rose-600 font-mono">
                {loyalty?.points_redeemed || 0}
              </p>
              <p className="text-[10px] text-heritage-espresso/50 font-mono">
                Converted into POS billing discounts
              </p>
            </div>

            <div className="p-5 bg-white rounded-3xl border border-heritage-espresso/10 space-y-2 shadow-sm">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">Outstanding Liability</span>
                <TrendingUp className="text-heritage-gold" size={18} />
              </div>
              <p className="text-3xl font-bold text-heritage-gold font-mono">
                ₹{((loyalty?.points_outstanding || 0) * 0.25).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </p>
              <p className="text-[10px] text-heritage-espresso/50 font-mono">
                {loyalty?.points_outstanding || 0} pts @ ₹0.25 valuation
              </p>
            </div>
          </div>

          {/* RFM Tier Breakdown */}
          <div className="bg-white rounded-3xl border border-heritage-espresso/10 p-6 space-y-6 shadow-sm">
            <div className="flex justify-between items-center border-b border-heritage-espresso/10 pb-4">
              <div>
                <h2 className="text-base font-serif italic text-heritage-espresso">RFM Loyalty & Customer Distribution</h2>
                <p className="text-xs text-heritage-espresso/60 font-mono">
                  Calculated strictly over settled orders; adjusted for partial/full refunds in Asia/Kolkata (IST)
                </p>
              </div>
              <span className="px-3 py-1 bg-heritage-gold/10 text-heritage-espresso font-mono text-xs font-bold rounded-full">
                Deterministic
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              {Object.entries(rfm).map(([tier, count]) => (
                <div key={tier} className="p-4 rounded-2xl bg-heritage-espresso/[0.02] border border-heritage-espresso/10 space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="text-xs font-black uppercase tracking-wider text-heritage-espresso capitalize">
                      {tier}
                    </span>
                    <span className="text-sm font-bold text-heritage-gold font-mono">
                      {count} customers
                    </span>
                  </div>
                  <div className="w-full bg-heritage-espresso/10 h-1.5 rounded-full overflow-hidden">
                    <div
                      className="bg-heritage-gold h-full rounded-full"
                      style={{ width: `${Math.min(100, ((count || 0) / Math.max(1, overview?.total_customers || 1)) * 100)}%` }}
                    />
                  </div>
                  <p className="text-[11px] text-heritage-espresso/60 leading-relaxed">
                    {RFM_DESCRIPTIONS[tier.toLowerCase()] || 'Customer cohort segmented by recency, frequency, and monetary spend.'}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Coupon Redemptions & Campaign Stats */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-6 bg-white rounded-3xl border border-heritage-espresso/10 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <h3 className="text-sm font-black uppercase tracking-wider text-heritage-espresso">Coupon Performance</h3>
                <Tag className="text-heritage-gold" size={18} />
              </div>
              <div className="grid grid-cols-2 gap-4 pt-2">
                <div className="p-4 bg-heritage-espresso/[0.02] rounded-2xl border border-heritage-espresso/5">
                  <p className="text-[10px] uppercase font-bold text-heritage-espresso/50">Total Active Codes</p>
                  <p className="text-2xl font-bold text-heritage-espresso font-mono mt-1">{coupons?.total_coupons || 0}</p>
                </div>
                <div className="p-4 bg-heritage-espresso/[0.02] rounded-2xl border border-heritage-espresso/5">
                  <p className="text-[10px] uppercase font-bold text-heritage-espresso/50">Total Redemptions</p>
                  <p className="text-2xl font-bold text-heritage-gold font-mono mt-1">{coupons?.total_redemptions || 0}</p>
                </div>
              </div>
            </div>

            <div className="p-6 bg-white rounded-3xl border border-heritage-espresso/10 space-y-4 shadow-sm">
              <div className="flex justify-between items-center">
                <h3 className="text-sm font-black uppercase tracking-wider text-heritage-espresso">Deterministic Attribution</h3>
                <BarChart3 className="text-heritage-gold" size={18} />
              </div>
              <div className="text-xs text-heritage-espresso/70 space-y-2 pt-2">
                <p>
                  • <strong>Trigger:</strong> Settled orders with explicit coupon anchor or 7-day marketing click window.
                </p>
                <p>
                  • <strong>Conflict Resolution:</strong> Last-Touch attribution guarantees exactly one attributed campaign.
                </p>
                <p>
                  • <strong>Financial Integrity:</strong> Deductions and refunds automatically reverse attribution credit.
                </p>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
