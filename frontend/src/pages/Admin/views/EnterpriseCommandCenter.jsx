import React, { useEffect, useState, useRef } from 'react';
import { Building2, Store, Users, DollarSign, TrendingUp, TrendingDown, Activity, AlertCircle, RefreshCcw } from 'lucide-react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';

const COLORS = ['#2b211e', '#d4af37', '#8b7355', '#a0522d', '#cd853f'];

export default function EnterpriseCommandCenter() {
  const { activeContext } = useEnterprise();
  const [data, setData] = useState(null);
  const [pnlData, setPnlData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  
  // Stale request protection
  const activeEpochRef = useRef(activeContext?.epoch);

  useEffect(() => {
    activeEpochRef.current = activeContext?.epoch;
    let isCancelled = false;
    
    async function loadData() {
      if (!activeContext) return;
      
      try {
        setLoading(true);
        setError(null);
        
        const params = {};
        if (activeContext.type === 'group') params.group_id = activeContext.node.id;
        else if (activeContext.type === 'brand') params.brand_id = activeContext.node.id;
        else if (activeContext.type === 'outlet') params.outlet_id = activeContext.node.id;

        const [cmdData, pnlResponse] = await Promise.all([
          api.getEnterpriseCommandCenter(params).catch(e => { throw e; }),
          api.getEnterpriseGroupPnl(params).catch(e => { throw e; })
        ]);
        
        // Prevent stale updates if context switched during fetch
        if (isCancelled || activeContext.epoch !== activeEpochRef.current) {
          console.warn('Aborting stale response render for Command Center');
          return;
        }

        setData(cmdData);
        setPnlData(pnlResponse?.financial_summary || null);
      } catch (err) {
        if (!isCancelled && activeContext.epoch === activeEpochRef.current) {
          console.error('Failed to load enterprise data:', err);
          setError(err.message || 'Failed to load command center data');
        }
      } finally {
        if (!isCancelled && activeContext.epoch === activeEpochRef.current) {
          setLoading(false);
        }
      }
    }
    
    loadData();
    
    return () => {
      isCancelled = true;
    };
  }, [activeContext]);

  if (!activeContext) {
    return (
      <div className="flex-1 flex items-center justify-center min-h-[500px]">
        <p className="text-heritage-espresso/60 font-medium">Initializing enterprise context...</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="p-8 max-w-7xl mx-auto space-y-8 animate-fade-in pb-32">
        <div className="flex flex-col gap-2 mb-8">
          <div className="h-10 w-1/3 bg-gray-200 animate-pulse rounded-lg"></div>
          <div className="h-4 w-1/4 bg-gray-200 animate-pulse rounded-lg"></div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="bg-white p-6 rounded-[2rem] h-32 animate-pulse border border-gray-100"></div>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
          <div className="bg-white p-6 rounded-[2rem] h-96 animate-pulse border border-gray-100"></div>
          <div className="bg-white p-6 rounded-[2rem] h-96 animate-pulse border border-gray-100"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center min-h-[500px] text-red-500">
        <AlertCircle size={48} className="mb-4" />
        <h2 className="text-xl font-bold mb-2">Error Loading Dashboard</h2>
        <p>{error}</p>
        <button 
          onClick={() => window.location.reload()}
          className="mt-6 flex items-center gap-2 px-6 py-3 bg-heritage-espresso text-white rounded-xl hover:bg-heritage-espresso/90"
        >
          <RefreshCcw size={18} />
          Retry
        </button>
      </div>
    );
  }

  if (!data || !pnlData) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center min-h-[500px]">
        <Store size={48} className="text-heritage-espresso/30 mb-4" />
        <h2 className="text-xl font-bold text-heritage-espresso">No Data Available</h2>
        <p className="text-heritage-espresso/60">No financial or operational data found for this context.</p>
      </div>
    );
  }

  // Format data for charts
  const channelData = data.channel_distribution ? Object.entries(data.channel_distribution).map(([name, value]) => ({
    name: name.replace('_', ' ').toUpperCase(),
    value
  })) : [];

  const kpis = [
    { label: "Active Outlets", value: data.active_outlets_count || 0, icon: <Store size={24}/> },
    { label: "Gross Revenue", value: `₹${(pnlData.gross_sales || 0).toLocaleString()}`, icon: <DollarSign size={24}/> },
    { label: "Orders", value: (data.consolidated_orders_count || 0).toLocaleString(), icon: <Activity size={24}/> },
    { label: "Net Margin", value: `${pnlData.net_margin_pct || 0}%`, icon: (pnlData.net_margin_pct >= 0 ? <TrendingUp size={24}/> : <TrendingDown size={24}/>) }
  ];

  return (
    <div className="p-8 max-w-7xl mx-auto space-y-8 animate-fade-in pb-32">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div>
          <h1 className="text-4xl md:text-5xl font-serif italic text-heritage-espresso leading-tight">
            Enterprise Command
          </h1>
          <p className="text-heritage-espresso/60 font-medium mt-2 max-w-2xl text-sm uppercase tracking-widest">
            {activeContext.type} SCOPE &middot; {activeContext.node.name}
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

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* P&L Snapshot */}
        <div className="bg-white p-8 rounded-[2rem] shadow-sm border border-heritage-espresso/10 lg:col-span-2">
          <h3 className="text-xl font-bold text-heritage-espresso mb-6">P&L Snapshot (Month to Date)</h3>
          
          <div className="space-y-4">
            <div className="flex justify-between items-center p-4 bg-gray-50 rounded-xl">
              <span className="font-medium text-gray-600">Net Sales</span>
              <span className="font-bold text-lg text-heritage-espresso">₹{pnlData.net_sales?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-4 bg-gray-50 rounded-xl">
              <span className="font-medium text-gray-600">Cost of Goods Sold (COGS)</span>
              <span className="font-bold text-lg text-red-600">- ₹{pnlData.cost_of_goods_sold?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-4 bg-gray-50 rounded-xl">
              <span className="font-medium text-gray-600">Labor Cost</span>
              <span className="font-bold text-lg text-red-600">- ₹{pnlData.labor_cost?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-4 bg-gray-50 rounded-xl">
              <span className="font-medium text-gray-600">Operating Overheads</span>
              <span className="font-bold text-lg text-red-600">- ₹{pnlData.operating_overheads?.total_overheads?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-4 bg-heritage-espresso text-white rounded-xl shadow-md">
              <span className="font-medium">Net Operating Profit</span>
              <div className="text-right">
                <span className="font-bold text-xl block">₹{pnlData.net_operating_profit?.toLocaleString()}</span>
                <span className="text-xs text-white/70">{pnlData.net_margin_pct}% margin</span>
              </div>
            </div>
          </div>
        </div>

        {/* Channel Distribution */}
        <div className="bg-white p-8 rounded-[2rem] shadow-sm border border-heritage-espresso/10 flex flex-col">
          <h3 className="text-xl font-bold text-heritage-espresso mb-6">Channel Distribution</h3>
          {channelData.length > 0 ? (
            <div className="flex-1 flex items-center justify-center min-h-[250px]">
              <ResponsiveContainer width="100%" height={250}>
                <PieChart>
                  <Pie
                    data={channelData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="value"
                  >
                    {channelData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip 
                    contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center">
              <p className="text-gray-400">No channel data</p>
            </div>
          )}
          <div className="grid grid-cols-2 gap-2 mt-4">
            {channelData.map((entry, i) => (
              <div key={i} className="flex items-center gap-2 text-xs font-medium text-gray-600">
                <div className="w-3 h-3 rounded-full" style={{ backgroundColor: COLORS[i % COLORS.length] }}></div>
                {entry.name}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Outlet Rankings */}
      {data.outlet_rankings && data.outlet_rankings.length > 0 && (
        <div className="bg-white rounded-[2rem] shadow-sm border border-heritage-espresso/10 overflow-hidden">
          <div className="p-8 border-b border-gray-100">
            <h3 className="text-xl font-bold text-heritage-espresso">Outlet Performance Rankings</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-gray-50/50">
                  <th className="px-8 py-4 text-xs font-black uppercase tracking-wider text-gray-500">Rank</th>
                  <th className="px-8 py-4 text-xs font-black uppercase tracking-wider text-gray-500">Outlet</th>
                  <th className="px-8 py-4 text-xs font-black uppercase tracking-wider text-gray-500 text-right">Revenue</th>
                  <th className="px-8 py-4 text-xs font-black uppercase tracking-wider text-gray-500 text-right">Orders</th>
                  <th className="px-8 py-4 text-xs font-black uppercase tracking-wider text-gray-500 text-right">Avg Prep Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.outlet_rankings.map((outlet, index) => (
                  <tr key={outlet.outlet_id} className="hover:bg-gray-50/50 transition-colors">
                    <td className="px-8 py-4 font-bold text-heritage-espresso">#{index + 1}</td>
                    <td className="px-8 py-4">
                      <div className="font-bold text-heritage-espresso">{outlet.outlet_name}</div>
                      <div className="text-xs text-gray-500">{outlet.code}</div>
                    </td>
                    <td className="px-8 py-4 text-right font-medium">₹{outlet.revenue.toLocaleString()}</td>
                    <td className="px-8 py-4 text-right font-medium">{outlet.orders_count}</td>
                    <td className="px-8 py-4 text-right font-medium">
                      <span className={`px-2 py-1 rounded-lg text-xs ${outlet.average_prep_time_mins > 20 ? 'bg-red-100 text-red-700' : 'bg-green-100 text-green-700'}`}>
                        {outlet.average_prep_time_mins} min
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
