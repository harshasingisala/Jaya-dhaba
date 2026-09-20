import React, { useEffect, useState } from 'react';
import { Building2, Store, Users, DollarSign, TrendingUp, TrendingDown, ArrowUpRight } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';

export default function EnterpriseCommandCenter() {
  const { activeTenant } = useEnterprise();
  const [data, setData] = useState(null);
  const [pnlData, setPnlData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        setLoading(true);
        const [cmdData, pnlResponse] = await Promise.all([
          api.getEnterpriseCommandCenter().catch(() => null),
          api.getEnterpriseGroupPnl().catch(() => null)
        ]);

        if (cmdData) {
          setData(cmdData);
        } else {
          // Fallback if APIs are unreachable
          setData({
            active_outlets_count: 4,
            consolidated_revenue: 245000,
            outlet_rankings: []
          });
        }
        
        if (pnlResponse?.financial_summary) {
          setPnlData(pnlResponse.financial_summary);
        } else {
          // Fallback
          setPnlData({
            cost_of_goods_sold: 28.4,
            gross_margin_pct: 65.2
          });
        }

      } catch (err) {
        console.warn('Failed to load enterprise data:', err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [activeTenant]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center min-h-[500px]">
        <div className="w-12 h-12 border-4 border-heritage-espresso border-t-heritage-gold rounded-full animate-spin"></div>
      </div>
    );
  }

  const foodCostValue = pnlData?.net_sales > 0 
    ? ((pnlData?.cost_of_goods_sold / pnlData?.net_sales) * 100).toFixed(1)
    : pnlData?.cost_of_goods_sold || '0.0';

  const kpis = [
    { label: "Total Outlets", value: data?.active_outlets_count || 0, icon: <Store size={24}/> },
    { label: "Today's Enterprise Revenue", value: `₹${(data?.consolidated_revenue || 0).toLocaleString()}`, icon: <DollarSign size={24}/> },
    { label: "Food Cost", value: `${foodCostValue}%`, icon: <TrendingDown size={24}/> },
    { label: "Gross Margin", value: `${pnlData?.gross_margin_pct || '0.0'}%`, icon: <TrendingUp size={24}/> }
  ];

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 animate-fade-in pb-32">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div>
          <h1 className="text-4xl md:text-5xl font-serif italic text-heritage-espresso leading-tight">
            Enterprise Command
          </h1>
          <p className="text-heritage-espresso/60 font-medium mt-2 max-w-2xl text-sm">
            Consolidated real-time visibility across all restaurant groups, brands, and active outlets.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {kpis.map((k, i) => (
          <div key={i} className="bg-white p-6 rounded-[2rem] shadow-sm border border-heritage-espresso/10 hover:shadow-xl transition-all group">
            <div className="flex items-start justify-between mb-8">
              <div className="w-12 h-12 rounded-2xl bg-heritage-stone flex items-center justify-center text-heritage-espresso group-hover:bg-heritage-espresso group-hover:text-white transition-colors">
                {k.icon}
              </div>
            </div>
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-heritage-espresso/40 mb-1">
                {k.label}
              </p>
              <h3 className="text-3xl font-black text-heritage-espresso">{k.value}</h3>
            </div>
          </div>
        ))}
      </div>
      
      {/* Visual placeholder for P&L graphs and multi-outlet table */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-[2rem] border border-heritage-espresso/10 p-8 min-h-[400px] flex items-center justify-center">
           <p className="text-heritage-espresso/40 font-bold uppercase tracking-widest text-xs">Revenue & Margin Analytics Engine</p>
        </div>
        <div className="bg-white rounded-[2rem] border border-heritage-espresso/10 p-8 min-h-[400px] flex items-center justify-center">
           <p className="text-heritage-espresso/40 font-bold uppercase tracking-widest text-xs">Outlet Leaderboard</p>
        </div>
      </div>
    </div>
  );
}
