import React, { useEffect, useState, useRef } from 'react';
import { 
  Building2, Store, Users, DollarSign, TrendingUp, TrendingDown, 
  Activity, AlertCircle, RefreshCcw, FileText, Plus, CheckCircle2, 
  Calendar, CreditCard, ShieldAlert, Sparkles, Clock, X, Layers
} from 'lucide-react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';

const COLORS = ['#2b211e', '#d4af37', '#8b7355', '#a0522d', '#cd853f'];

export default function EnterpriseCommandCenter() {
  const { activeContext } = useEnterprise();
  const [activeTab, setActiveTab] = useState('overview'); // 'overview' | 'franchise' | 'brands' | 'briefing'
  
  // Overview Data
  const [data, setData] = useState(null);
  const [pnlData, setPnlData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  
  // Franchise Data
  const [agreements, setAgreements] = useState([]);
  const [royaltyLedgers, setRoyaltyLedgers] = useState([]);
  const [franchiseLoading, setFranchiseLoading] = useState(false);
  const [agreementModalOpen, setAgreementModalOpen] = useState(false);
  const [calculateModalOpen, setCalculateModalOpen] = useState(false);
  const [paymentModalOpen, setPaymentModalOpen] = useState(false);
  const [selectedLedger, setSelectedLedger] = useState(null);
  const [feedback, setFeedback] = useState(null);

  // Franchise Form State
  const [franchiseeName, setFranchiseeName] = useState('');
  const [franchiseeContact, setFranchiseeContact] = useState('');
  const [royaltyPct, setRoyaltyPct] = useState('5.0');
  const [flatFee, setFlatFee] = useState('0');
  const [targetOutletId, setTargetOutletId] = useState('');
  const [billingPeriod, setBillingPeriod] = useState(() => new Date().toISOString().slice(0, 7));
  const [settlementAmount, setSettlementAmount] = useState('');

  // Briefing & Alerts Data
  const [briefing, setBriefing] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [briefingLoading, setBriefingLoading] = useState(false);

  // Virtual Brands Data (Phase 4.5D)
  const [brands, setBrands] = useState([]);
  const [brandsLoading, setBrandsLoading] = useState(false);
  const [brandModalOpen, setBrandModalOpen] = useState(false);
  const [brandName, setBrandName] = useState('');
  const [brandCode, setBrandCode] = useState('');
  const [brandCuisine, setBrandCuisine] = useState('');
  const [brandPackaging, setBrandPackaging] = useState('');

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

  // Load Franchise Data when Franchise tab is active
  const loadFranchiseData = async () => {
    try {
      setFranchiseLoading(true);
      const params = {};
      if (activeContext?.type === 'outlet') params.outlet_id = activeContext.node.id;
      
      const [agrRes, ledRes] = await Promise.all([
        api.getFranchiseAgreements ? api.getFranchiseAgreements(params).catch(() => ({ agreements: [] })) : { agreements: [] },
        api.getFranchiseRoyaltyLedgers ? api.getFranchiseRoyaltyLedgers(params).catch(() => ({ ledgers: [] })) : { ledgers: [] },
      ]);
      setAgreements(agrRes?.agreements || []);
      setRoyaltyLedgers(ledRes?.ledgers || []);
    } catch (err) {
      console.error('Failed to load franchise data:', err);
    } finally {
      setFranchiseLoading(false);
    }
  };

  // Load Briefing & Alerts when Briefing tab is active
  const loadBriefingData = async () => {
    try {
      setBriefingLoading(true);
      const [bRes, aRes] = await Promise.all([
        api.getExecutiveDailyBriefing ? api.getExecutiveDailyBriefing().catch(() => null) : null,
        api.getEnterpriseAlerts ? api.getEnterpriseAlerts().catch(() => []) : [],
      ]);
      setBriefing(bRes);
      setAlerts(aRes?.alerts || (Array.isArray(aRes) ? aRes : []));
    } catch (err) {
      console.error('Failed to load briefing data:', err);
    } finally {
      setBriefingLoading(false);
    }
  };

  // Load Virtual Brands when Brands tab is active
  const loadBrandsData = async () => {
    try {
      setBrandsLoading(true);
      const res = await (api.getBrands ? api.getBrands() : Promise.resolve({ brands: [] }));
      setBrands(res?.brands || []);
    } catch (err) {
      console.error('Failed to load brands:', err);
    } finally {
      setBrandsLoading(false);
    }
  };

  const handleCreateBrand = async (e) => {
    e.preventDefault();
    try {
      await api.createBrand({
        name: brandName,
        code: brandCode,
        cuisine_type: brandCuisine,
        packaging_guidelines: brandPackaging,
      });
      setFeedback({ type: 'success', text: `Virtual brand "${brandName}" registered successfully.` });
      setBrandModalOpen(false);
      setBrandName('');
      setBrandCode('');
      setBrandCuisine('');
      setBrandPackaging('');
      loadBrandsData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to create virtual brand.' });
    }
  };

  useEffect(() => {
    if (activeTab === 'franchise') {
      loadFranchiseData();
    } else if (activeTab === 'briefing') {
      loadBriefingData();
    } else if (activeTab === 'brands') {
      loadBrandsData();
    }
  }, [activeTab, activeContext]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleCreateAgreement = async (e) => {
    e.preventDefault();
    try {
      await api.createFranchiseAgreement({
        outlet_id: targetOutletId || (activeContext?.type === 'outlet' ? activeContext.node.id : undefined),
        franchisee_name: franchiseeName,
        franchisee_contact: franchiseeContact,
        royalty_percentage: parseFloat(royaltyPct),
        flat_monthly_fee: parseFloat(flatFee),
      });
      setFeedback({ type: 'success', text: 'Franchise agreement registered successfully.' });
      setAgreementModalOpen(false);
      setFranchiseeName('');
      setFranchiseeContact('');
      loadFranchiseData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Failed to create franchise agreement.' });
    }
  };

  const handleCalculateRoyalty = async (e) => {
    e.preventDefault();
    try {
      const res = await api.calculateFranchiseRoyalty({
        outlet_id: targetOutletId || (activeContext?.type === 'outlet' ? activeContext.node.id : undefined),
        billing_period: billingPeriod,
      });
      setFeedback({ type: 'success', text: `Royalty calculated: ₹${res?.ledger?.total_due || 0}` });
      setCalculateModalOpen(false);
      loadFranchiseData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Royalty calculation failed.' });
    }
  };

  const handleRecordPayment = async (e) => {
    e.preventDefault();
    if (!selectedLedger) return;
    try {
      await api.recordFranchiseRoyaltyPayment({
        ledger_id: selectedLedger.id,
        amount: parseFloat(settlementAmount),
      });
      setFeedback({ type: 'success', text: 'Royalty payment recorded successfully.' });
      setPaymentModalOpen(false);
      setSelectedLedger(null);
      loadFranchiseData();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message || 'Payment recording failed.' });
    }
  };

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
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div>
          <h1 className="text-4xl md:text-5xl font-serif italic text-heritage-espresso leading-tight">
            Enterprise Command
          </h1>
          <p className="text-heritage-espresso/60 font-medium mt-2 max-w-2xl text-sm uppercase tracking-widest">
            {activeContext.type} SCOPE &middot; {activeContext.node.name}
          </p>
        </div>

        {/* Tab Navigation */}
        <div className="flex bg-heritage-stone/40 p-1.5 rounded-2xl border border-heritage-espresso/10">
          <button
            onClick={() => setActiveTab('overview')}
            className={`px-5 py-2.5 rounded-xl text-xs font-black uppercase tracking-wider transition-all ${
              activeTab === 'overview'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso'
            }`}
          >
            Overview & P&L
          </button>
          <button
            onClick={() => setActiveTab('franchise')}
            className={`px-5 py-2.5 rounded-xl text-xs font-black uppercase tracking-wider transition-all flex items-center gap-1.5 ${
              activeTab === 'franchise'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso'
            }`}
          >
            <FileText size={14} />
            Franchise & Royalty
          </button>
          <button
            onClick={() => setActiveTab('brands')}
            className={`px-5 py-2.5 rounded-xl text-xs font-black uppercase tracking-wider transition-all flex items-center gap-1.5 ${
              activeTab === 'brands'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso'
            }`}
          >
            <Layers size={14} />
            Virtual Brands
          </button>
          <button
            onClick={() => setActiveTab('briefing')}
            className={`px-5 py-2.5 rounded-xl text-xs font-black uppercase tracking-wider transition-all flex items-center gap-1.5 ${
              activeTab === 'briefing'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso'
            }`}
          >
            <Sparkles size={14} className="text-amber-500" />
            Briefing & Alerts
          </button>
        </div>
      </div>

      {feedback && (
        <div className={`p-4 rounded-xl text-sm font-medium flex items-center justify-between ${
          feedback.type === 'success' ? 'bg-emerald-50 text-emerald-800 border border-emerald-200' : 'bg-rose-50 text-rose-800 border border-rose-200'
        }`}>
          <span>{feedback.text}</span>
          <button onClick={() => setFeedback(null)} className="text-xs underline ml-4">Dismiss</button>
        </div>
      )}

      {/* TAB 1: EXECUTIVE OVERVIEW */}
      {activeTab === 'overview' && (
        <>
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
        </>
      )}

      {/* TAB 2: FRANCHISE & ROYALTY LEDGER */}
      {activeTab === 'franchise' && (
        <div className="space-y-8 animate-fade-in">
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-white p-6 rounded-3xl border border-heritage-espresso/10">
            <div>
              <h2 className="text-2xl font-bold text-heritage-espresso">Franchise Agreements & Royalty</h2>
              <p className="text-sm text-heritage-espresso/60">Manage commercial terms, revenue share, and monthly settlement invoices.</p>
            </div>
            <div className="flex gap-3">
              <button
                onClick={() => setCalculateModalOpen(true)}
                className="px-4 py-2.5 rounded-xl border border-heritage-espresso/20 text-heritage-espresso hover:bg-heritage-stone/30 font-bold text-xs flex items-center gap-2 transition-all"
              >
                <CalculatorIcon size={14} />
                Calculate Monthly Royalty
              </button>
              <button
                onClick={() => setAgreementModalOpen(true)}
                className="px-4 py-2.5 rounded-xl bg-heritage-espresso text-white hover:bg-heritage-espresso/90 font-bold text-xs flex items-center gap-2 transition-all shadow-md"
              >
                <Plus size={14} />
                New Agreement
              </button>
            </div>
          </div>

          {/* Agreements Table */}
          <div className="bg-white rounded-[2rem] shadow-sm border border-heritage-espresso/10 overflow-hidden">
            <div className="p-6 border-b border-gray-100">
              <h3 className="text-lg font-bold text-heritage-espresso">Active Franchise Agreements ({agreements.length})</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-gray-50/50 text-[11px] font-black uppercase tracking-wider text-gray-500">
                    <th className="px-6 py-3.5">Franchisee</th>
                    <th className="px-6 py-3.5">Contact</th>
                    <th className="px-6 py-3.5 text-right">Royalty %</th>
                    <th className="px-6 py-3.5 text-right">Flat Monthly Fee</th>
                    <th className="px-6 py-3.5">Start Date</th>
                    <th className="px-6 py-3.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100 text-sm">
                  {agreements.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-6 py-8 text-center text-gray-400">
                        {franchiseLoading ? 'Loading agreements...' : 'No franchise agreements registered.'}
                      </td>
                    </tr>
                  ) : (
                    agreements.map((agr) => (
                      <tr key={agr.id} className="hover:bg-gray-50/50 transition-colors">
                        <td className="px-6 py-4 font-bold text-heritage-espresso">{agr.franchisee_name}</td>
                        <td className="px-6 py-4 text-gray-600">{agr.franchisee_contact || 'N/A'}</td>
                        <td className="px-6 py-4 text-right font-semibold text-heritage-espresso">{agr.royalty_percentage}%</td>
                        <td className="px-6 py-4 text-right font-semibold text-heritage-espresso">₹{(agr.flat_monthly_fee || 0).toLocaleString()}</td>
                        <td className="px-6 py-4 text-gray-500 text-xs">{agr.agreement_start_date ? new Date(agr.agreement_start_date).toLocaleDateString() : 'N/A'}</td>
                        <td className="px-6 py-4">
                          <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                            agr.status === 'active' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-gray-100 text-gray-600'
                          }`}>
                            {agr.status.toUpperCase()}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Royalty Billing Ledgers Table */}
          <div className="bg-white rounded-[2rem] shadow-sm border border-heritage-espresso/10 overflow-hidden">
            <div className="p-6 border-b border-gray-100">
              <h3 className="text-lg font-bold text-heritage-espresso">Royalty Settlement Invoices ({royaltyLedgers.length})</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-gray-50/50 text-[11px] font-black uppercase tracking-wider text-gray-500">
                    <th className="px-6 py-3.5">Period</th>
                    <th className="px-6 py-3.5 text-right">Net Sales</th>
                    <th className="px-6 py-3.5 text-right">Calculated Royalty</th>
                    <th className="px-6 py-3.5 text-right">Flat Fee</th>
                    <th className="px-6 py-3.5 text-right font-black">Total Due</th>
                    <th className="px-6 py-3.5 text-right">Paid</th>
                    <th className="px-6 py-3.5">Status</th>
                    <th className="px-6 py-3.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100 text-sm">
                  {royaltyLedgers.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-6 py-8 text-center text-gray-400">
                        {franchiseLoading ? 'Loading invoices...' : 'No royalty invoices generated yet.'}
                      </td>
                    </tr>
                  ) : (
                    royaltyLedgers.map((l) => (
                      <tr key={l.id} className="hover:bg-gray-50/50 transition-colors">
                        <td className="px-6 py-4 font-mono font-bold text-heritage-espresso">{l.billing_period}</td>
                        <td className="px-6 py-4 text-right font-medium">₹{(l.net_sales || 0).toLocaleString()}</td>
                        <td className="px-6 py-4 text-right font-medium">₹{(l.calculated_royalty || 0).toLocaleString()}</td>
                        <td className="px-6 py-4 text-right font-medium">₹{(l.flat_fee || 0).toLocaleString()}</td>
                        <td className="px-6 py-4 text-right font-bold text-heritage-espresso">₹{(l.total_due || 0).toLocaleString()}</td>
                        <td className="px-6 py-4 text-right font-semibold text-emerald-700">₹{(l.paid_amount || 0).toLocaleString()}</td>
                        <td className="px-6 py-4">
                          <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                            l.status === 'paid' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' :
                            l.status === 'invoiced' ? 'bg-amber-50 text-amber-700 border border-amber-200' : 'bg-gray-100 text-gray-600'
                          }`}>
                            {l.status.toUpperCase()}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-right">
                          {l.status !== 'paid' && (
                            <button
                              onClick={() => {
                                setSelectedLedger(l);
                                setSettlementAmount(String(l.total_due - (l.paid_amount || 0)));
                                setPaymentModalOpen(true);
                              }}
                              className="px-3 py-1.5 rounded-lg bg-heritage-espresso text-white text-xs font-bold hover:bg-heritage-espresso/90 shadow-2xs"
                            >
                              Settle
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
        </div>
      )}

      {/* TAB 3: EXECUTIVE BRIEFING & ALERTS */}
      {activeTab === 'briefing' && (
        <div className="space-y-8 animate-fade-in">
          {/* Autonomous Morning Briefing Card */}
          <div className="bg-gradient-to-br from-heritage-espresso to-[#16213e] text-white p-8 rounded-[2.5rem] shadow-xl relative overflow-hidden">
            <div className="absolute top-0 right-0 translate-x-12 -translate-y-12 w-64 h-64 bg-amber-500/10 rounded-full blur-3xl pointer-events-none" />
            <div className="relative z-10">
              <div className="flex items-center gap-3 mb-4">
                <div className="p-2.5 bg-amber-500/20 text-amber-400 rounded-xl">
                  <Sparkles size={22} />
                </div>
                <div>
                  <h2 className="text-2xl font-serif italic text-white">Morning Executive Briefing</h2>
                  <p className="text-white/50 text-xs uppercase tracking-wider">Autonomous AI Business Intelligence</p>
                </div>
              </div>

              {briefingLoading ? (
                <div className="py-12 text-center text-white/50 animate-pulse">
                  Generating executive briefing...
                </div>
              ) : briefing ? (
                <div className="space-y-6 mt-6">
                  <div className="bg-white/10 p-5 rounded-2xl border border-white/15">
                    <h4 className="text-xs font-black uppercase tracking-wider text-amber-400 mb-2">Executive Summary</h4>
                    <p className="text-white/90 text-sm leading-relaxed">{briefing.summary || 'Operations normal across all active outlet clusters.'}</p>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="bg-white/5 p-4 rounded-xl border border-white/10">
                      <span className="text-[10px] font-black uppercase tracking-wider text-white/50">Yesterday Revenue</span>
                      <p className="text-xl font-bold text-white mt-1">₹{(briefing.yesterday_revenue || 0).toLocaleString()}</p>
                    </div>
                    <div className="bg-white/5 p-4 rounded-xl border border-white/10">
                      <span className="text-[10px] font-black uppercase tracking-wider text-white/50">Total Orders</span>
                      <p className="text-xl font-bold text-white mt-1">{briefing.total_orders || 0}</p>
                    </div>
                    <div className="bg-white/5 p-4 rounded-xl border border-white/10">
                      <span className="text-[10px] font-black uppercase tracking-wider text-white/50">Efficiency Score</span>
                      <p className="text-xl font-bold text-amber-400 mt-1">{briefing.efficiency_score || '94%'} / 100</p>
                    </div>
                  </div>

                  {briefing.recommendations && briefing.recommendations.length > 0 && (
                    <div className="bg-white/5 p-5 rounded-2xl border border-white/10">
                      <h4 className="text-xs font-black uppercase tracking-wider text-white/70 mb-3">Actionable Recommendations</h4>
                      <ul className="space-y-2 text-xs text-white/80">
                        {briefing.recommendations.map((rec, idx) => (
                          <li key={idx} className="flex items-start gap-2">
                            <span className="text-amber-400 font-bold">•</span>
                            <span>{rec}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-white/60 text-sm mt-4">Briefing will update automatically at 06:00 AM local time.</p>
              )}
            </div>
          </div>

          {/* Operational & Loss Prevention Alerts */}
          <div className="bg-white rounded-[2rem] shadow-sm border border-heritage-espresso/10 p-8">
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-3">
                <div className="p-2.5 bg-rose-50 text-rose-600 rounded-xl">
                  <ShieldAlert size={22} />
                </div>
                <div>
                  <h3 className="text-xl font-bold text-heritage-espresso">Operational & Loss Prevention Alerts</h3>
                  <p className="text-xs text-heritage-espresso/50">Live anomalous events flagged across the estate.</p>
                </div>
              </div>
              <span className="px-3 py-1 bg-rose-100 text-rose-800 rounded-full text-xs font-bold">
                {alerts.length} Active
              </span>
            </div>

            <div className="space-y-3">
              {alerts.length === 0 ? (
                <div className="py-8 text-center text-gray-400">
                  <CheckCircle2 size={32} className="mx-auto text-emerald-500 mb-2" />
                  <p className="text-sm font-medium text-gray-600">No active operational alerts. All stores operating within security tolerances.</p>
                </div>
              ) : (
                alerts.map((al) => (
                  <div key={al.id} className="p-4 rounded-xl border border-rose-200 bg-rose-50/50 flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <span className="px-2 py-0.5 rounded text-[10px] font-black uppercase tracking-wider bg-rose-600 text-white">
                          {al.severity || 'HIGH'}
                        </span>
                        <h4 className="font-bold text-sm text-heritage-espresso">{al.title}</h4>
                      </div>
                      <p className="text-xs text-gray-600">{al.description}</p>
                    </div>
                    <span className="text-[10px] text-gray-400 whitespace-nowrap ml-4">
                      {al.created_at ? new Date(al.created_at).toLocaleTimeString() : 'Recent'}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: VIRTUAL BRANDS / GHOST KITCHENS */}
      {activeTab === 'brands' && (
        <div className="space-y-8 animate-fade-in">
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-white p-6 rounded-[2rem] border border-heritage-espresso/10">
            <div>
              <h3 className="text-xl font-bold text-heritage-espresso flex items-center gap-2">
                <Layers className="text-amber-600" size={20} />
                Virtual Brands & Ghost Kitchens
              </h3>
              <p className="text-xs text-heritage-espresso/60 mt-1">
                Centrally deploy digital restaurant concepts across multi-outlet cloud infrastructure.
              </p>
            </div>
            <button
              onClick={() => setBrandModalOpen(true)}
              className="px-5 py-2.5 bg-heritage-espresso text-white text-xs font-bold rounded-xl shadow-md hover:bg-heritage-espresso/90 flex items-center gap-2"
            >
              <Plus size={16} />
              New Virtual Brand
            </button>
          </div>

          {brandsLoading ? (
            <div className="py-16 text-center text-heritage-espresso/50 animate-pulse">
              Loading enterprise brand portfolio...
            </div>
          ) : brands.length === 0 ? (
            <div className="bg-white rounded-[2rem] border border-heritage-espresso/10 p-16 text-center text-heritage-espresso/50">
              <Layers size={48} className="mx-auto text-heritage-espresso/20 mb-3" />
              <p className="font-bold text-base text-heritage-espresso">No Virtual Brands Created</p>
              <p className="text-xs mt-1">Launch your first delivery-only or virtual concept to expand your menu footprint.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {brands.map((b) => (
                <div key={b.id} className="bg-white rounded-[2rem] border border-heritage-espresso/10 p-6 hover:shadow-lg transition-all">
                  <div className="flex justify-between items-start mb-4">
                    <div>
                      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-amber-100 text-amber-900 border border-amber-200 font-mono">
                        {b.code || 'BRAND'}
                      </span>
                      <h4 className="font-bold text-lg text-heritage-espresso mt-2">{b.name}</h4>
                    </div>
                    <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded-full bg-emerald-100 text-emerald-800">
                      {b.status || 'Active'}
                    </span>
                  </div>

                  <div className="space-y-2 text-xs text-gray-600 mb-4 border-t border-b border-gray-100 py-3">
                    <div className="flex justify-between">
                      <span className="text-gray-400">Cuisine:</span>
                      <span className="font-medium text-heritage-espresso">{b.cuisine_type || 'Multi-Cuisine'}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-400">Operating Outlets:</span>
                      <span className="font-bold text-heritage-espresso">{b.outlets_count || 0}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-400">Orders Fulfilled:</span>
                      <span className="font-bold text-heritage-espresso">{b.total_orders || 0}</span>
                    </div>
                  </div>

                  {b.packaging_guidelines && (
                    <div className="bg-stone-50 p-3 rounded-xl text-[11px] text-stone-600 italic">
                      "{b.packaging_guidelines}"
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* MODAL: CREATE VIRTUAL BRAND */}
      {brandModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-heritage-espresso/60 backdrop-blur-xs animate-fade-in">
          <div className="bg-white rounded-3xl p-8 max-w-md w-full shadow-2xl border border-heritage-espresso/20">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-xl font-bold text-heritage-espresso">Register Virtual Brand</h3>
              <button onClick={() => setBrandModalOpen(false)} className="text-gray-400 hover:text-gray-600">
                <X size={20} />
              </button>
            </div>
            <form onSubmit={handleCreateBrand} className="space-y-4">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-heritage-espresso/60 mb-1">Brand Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Biryani Junction"
                  value={brandName}
                  onChange={(e) => setBrandName(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-heritage-espresso/60 mb-1">Code / Prefix</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. BJ"
                    value={brandCode}
                    onChange={(e) => setBrandCode(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-heritage-espresso/60 mb-1">Cuisine Type</label>
                  <input
                    type="text"
                    placeholder="e.g. Mughlai / Dum Biryani"
                    value={brandCuisine}
                    onChange={(e) => setBrandCuisine(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-heritage-espresso/60 mb-1">Packaging Guidelines</label>
                <textarea
                  rows="2"
                  placeholder="e.g. Tamper-evident kraft box with brand sticker #4"
                  value={brandPackaging}
                  onChange={(e) => setBrandPackaging(e.target.value)}
                  className="w-full px-4 py-2 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                ></textarea>
              </div>
              <div className="pt-4 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setBrandModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-bold text-gray-500 hover:text-gray-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl bg-heritage-espresso text-white text-xs font-bold shadow-md hover:bg-heritage-espresso/90"
                >
                  Create Concept
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: CREATE FRANCHISE AGREEMENT */}
      {agreementModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-heritage-espresso/60 backdrop-blur-xs animate-fade-in">
          <div className="bg-white rounded-3xl p-8 max-w-md w-full shadow-2xl border border-heritage-espresso/20">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-xl font-bold text-heritage-espresso">Register Franchise Agreement</h3>
              <button onClick={() => setAgreementModalOpen(false)} className="text-gray-400 hover:text-gray-600">
                <X size={20} />
              </button>
            </div>
            <form onSubmit={handleCreateAgreement} className="space-y-4">
              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-gray-500 mb-1">Franchisee Name / Entity</label>
                <input
                  type="text"
                  required
                  value={franchiseeName}
                  onChange={(e) => setFranchiseeName(e.target.value)}
                  placeholder="e.g. Royal Foods Hospitality LLP"
                  className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                />
              </div>
              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-gray-500 mb-1">Contact Email / Phone</label>
                <input
                  type="text"
                  value={franchiseeContact}
                  onChange={(e) => setFranchiseeContact(e.target.value)}
                  placeholder="partner@royalfoods.in"
                  className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-black uppercase tracking-wider text-gray-500 mb-1">Royalty %</label>
                  <input
                    type="number"
                    step="0.1"
                    required
                    value={royaltyPct}
                    onChange={(e) => setRoyaltyPct(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                  />
                </div>
                <div>
                  <label className="block text-xs font-black uppercase tracking-wider text-gray-500 mb-1">Flat Monthly Fee (₹)</label>
                  <input
                    type="number"
                    step="1"
                    required
                    value={flatFee}
                    onChange={(e) => setFlatFee(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                  />
                </div>
              </div>
              <div className="pt-4 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setAgreementModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-bold text-gray-500 hover:text-gray-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl bg-heritage-espresso text-white text-xs font-bold shadow-md hover:bg-heritage-espresso/90"
                >
                  Save Agreement
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: CALCULATE ROYALTY */}
      {calculateModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-heritage-espresso/60 backdrop-blur-xs animate-fade-in">
          <div className="bg-white rounded-3xl p-8 max-w-sm w-full shadow-2xl border border-heritage-espresso/20">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-xl font-bold text-heritage-espresso">Calculate Royalty</h3>
              <button onClick={() => setCalculateModalOpen(false)} className="text-gray-400 hover:text-gray-600">
                <X size={20} />
              </button>
            </div>
            <form onSubmit={handleCalculateRoyalty} className="space-y-4">
              <div>
                <label className="block text-xs font-black uppercase tracking-wider text-gray-500 mb-1">Billing Month (YYYY-MM)</label>
                <input
                  type="month"
                  required
                  value={billingPeriod}
                  onChange={(e) => setBillingPeriod(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                />
              </div>
              <div className="pt-4 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setCalculateModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-bold text-gray-500 hover:text-gray-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl bg-heritage-espresso text-white text-xs font-bold shadow-md hover:bg-heritage-espresso/90"
                >
                  Calculate
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: RECORD SETTLEMENT */}
      {paymentModalOpen && selectedLedger && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-heritage-espresso/60 backdrop-blur-xs animate-fade-in">
          <div className="bg-white rounded-3xl p-8 max-w-sm w-full shadow-2xl border border-heritage-espresso/20">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-xl font-bold text-heritage-espresso">Record Settlement</h3>
              <button onClick={() => setPaymentModalOpen(false)} className="text-gray-400 hover:text-gray-600">
                <X size={20} />
              </button>
            </div>
            <form onSubmit={handleRecordPayment} className="space-y-4">
              <div>
                <span className="text-xs text-gray-500 block mb-1">Period: {selectedLedger.billing_period}</span>
                <span className="text-sm font-bold text-heritage-espresso block mb-4">Total Due: ₹{(selectedLedger.total_due || 0).toLocaleString()}</span>
                <label className="block text-xs font-black uppercase tracking-wider text-gray-500 mb-1">Settlement Amount (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={settlementAmount}
                  onChange={(e) => setSettlementAmount(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm font-medium outline-none focus:border-heritage-espresso"
                />
              </div>
              <div className="pt-4 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setPaymentModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-bold text-gray-500 hover:text-gray-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-6 py-2.5 rounded-xl bg-heritage-espresso text-white text-xs font-bold shadow-md hover:bg-heritage-espresso/90"
                >
                  Confirm Settlement
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function CalculatorIcon({ size = 16, className = '' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <rect x="4" y="2" width="16" height="20" rx="2"/>
      <line x1="8" x2="16" y1="6" y2="6"/>
      <line x1="16" x2="16" y1="14"/>
      <path d="M16 10h.01"/>
      <path d="M12 10h.01"/>
      <path d="M8 10h.01"/>
      <path d="M12 14h.01"/>
      <path d="M8 14h.01"/>
      <path d="M12 18h.01"/>
      <path d="M8 18h.01"/>
    </svg>
  );
}
