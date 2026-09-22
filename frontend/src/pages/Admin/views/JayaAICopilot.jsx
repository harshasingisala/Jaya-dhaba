import React, { useState, useEffect, useRef } from 'react';
import {
  Sparkles,
  Search,
  CheckCircle2,
  AlertTriangle,
  RotateCcw,
  TrendingUp,
  PieChart,
  ShieldCheck,
  Clock,
  ArrowRight,
  Info,
  DollarSign,
  ChevronRight,
  Send,
  HelpCircle,
  BarChart2,
  Package,
  Layers,
  UtensilsCrossed,
  X,
  FileText
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  Cell
} from 'recharts';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

const QUICK_CHIPS = [
  { label: "Today's Sales", query: "What were today's sales?" },
  { label: "Peak Hours", query: "What are our peak rush hours?" },
  { label: "Payment Breakdown", query: "Show me our payment tender breakdown" },
  { label: "Food Cost & COGS", query: "What is our current food cost percentage?" },
  { label: "Low Stock Alert", query: "Which ingredients may stock out soon?" },
  { label: "Category Performance", query: "What are our top menu categories?" },
  { label: "Top Selling Dishes", query: "Which dishes are our top selling items?" },
  { label: "Delivery Channels", query: "How did Swiggy and Zomato perform?" },
  { label: "Customer Churn Risk", query: "Which customers have not returned recently?" },
];

export default function JayaAICopilot() {
  const { show: toast } = useToast();
  const [activeTab, setActiveTab] = useState('copilot'); // 'copilot' | 'forecast' | 'matrix' | 'churn' | 'upsell' | 'logs'

  // Copilot Chat State
  const [queryInput, setQueryInput] = useState('');
  const [isQuerying, setIsQuerying] = useState(false);
  const [chatHistory, setChatHistory] = useState([
    {
      id: 'welcome',
      type: 'ai',
      text: "Namaste! I am JayaAI, your enterprise restaurant copilot. I provide schema-grounded operational analytics and human-in-the-loop action workflows. What would you like to inspect?",
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }
  ]);
  const chatBottomRef = useRef(null);

  // Active Explanations State
  const [explainingItem, setExplainingItem] = useState(null);
  const [explanationData, setExplanationData] = useState(null);
  const [loadingExplain, setLoadingExplain] = useState(false);

  // Action Preview & Confirm Modal State
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const [activePreview, setActivePreview] = useState(null);
  const [isConfirmingAction, setIsConfirmingAction] = useState(false);

  // Action Forms State
  const [actionFormType, setActionFormType] = useState('ITEM_86'); // 'ITEM_86' | 'PRICE_UPDATE' | 'COUPON_CREATE'
  const [formItemName, setFormItemName] = useState('');
  const [formNewPrice, setFormNewPrice] = useState('');
  const [formCouponCode, setFormCouponCode] = useState('');
  const [formDiscountVal, setFormDiscountVal] = useState('50');
  const [formMinSpend, setFormMinSpend] = useState('299');
  const [formReason, setFormReason] = useState('');
  const [isSubmittingPreview, setIsSubmittingPreview] = useState(false);

  // Dashboard Data State
  const [forecastData, setForecastData] = useState(null);
  const [menuMatrixData, setMenuMatrixData] = useState(null);
  const [churnData, setChurnData] = useState(null);
  const [upsellData, setUpsellData] = useState(null);
  const [actionLogs, setActionLogs] = useState([]);
  const [isLoadingTab, setIsLoadingTab] = useState(false);

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView?.({ behavior: 'smooth' });
  }, [chatHistory, explanationData]);

  // Load secondary tab data when switching
  useEffect(() => {
    if (activeTab === 'forecast' && !forecastData) loadForecast();
    if (activeTab === 'matrix' && !menuMatrixData) loadMenuMatrix();
    if (activeTab === 'churn' && !churnData) loadChurnRisks();
    if (activeTab === 'upsell' && !upsellData) loadUpsellRules();
    if (activeTab === 'logs') loadActionLogs();
  }, [activeTab]);

  const loadForecast = async () => {
    try {
      setIsLoadingTab(true);
      const res = await api.getAiForecast(7);
      setForecastData(res);
    } catch (e) {
      toast('Failed to load demand forecasts', 'error');
    } finally {
      setIsLoadingTab(false);
    }
  };

  const loadMenuMatrix = async () => {
    try {
      setIsLoadingTab(true);
      const res = await api.getAiMenuMatrix();
      setMenuMatrixData(res);
    } catch (e) {
      toast('Failed to load menu engineering matrix', 'error');
    } finally {
      setIsLoadingTab(false);
    }
  };

  const loadChurnRisks = async () => {
    try {
      setIsLoadingTab(true);
      const res = await api.getAiChurnRisks();
      setChurnData(res);
    } catch (e) {
      toast('Failed to load churn risk intelligence', 'error');
    } finally {
      setIsLoadingTab(false);
    }
  };

  const loadUpsellRules = async () => {
    try {
      setIsLoadingTab(true);
      const res = await api.getAiUpsellRules();
      setUpsellData(res);
    } catch (e) {
      toast('Failed to load upsell association rules', 'error');
    } finally {
      setIsLoadingTab(false);
    }
  };

  const loadActionLogs = async () => {
    try {
      setIsLoadingTab(true);
      const res = await api.getAiActionLogs('', 30);
      setActionLogs(res.action_logs || []);
    } catch (e) {
      toast('Failed to load action audit logs', 'error');
    } finally {
      setIsLoadingTab(false);
    }
  };

  // Submit Natural Language Query (READ mode)
  const handleSendQuery = async (queryText) => {
    const q = (queryText || queryInput).trim();
    if (!q) return;

    const userMsg = {
      id: Date.now().toString(),
      type: 'user',
      text: q,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setChatHistory((prev) => [...prev, userMsg]);
    setQueryInput('');
    setIsQuerying(true);

    try {
      const result = await api.executeAiQuery(q);
      const aiMsg = {
        id: (Date.now() + 1).toString(),
        type: 'ai',
        data: result,
        query: q,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setChatHistory((prev) => [...prev, aiMsg]);
    } catch (err) {
      const errMsg = {
        id: (Date.now() + 1).toString(),
        type: 'ai',
        isError: true,
        text: err.message || 'Analytical query failed or was blocked by SQL safety filters.',
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setChatHistory((prev) => [...prev, errMsg]);
    } finally {
      setIsQuerying(false);
    }
  };

  // Request Explanation (EXPLAIN mode)
  const handleExplain = async (topic) => {
    try {
      setLoadingExplain(true);
      setExplainingItem(topic);
      const res = await api.explainAiMetric(topic);
      setExplanationData(res);
    } catch (err) {
      toast(err.message || 'Failed to generate explanation', 'error');
    } finally {
      setLoadingExplain(false);
    }
  };

  // Generate Action Preview (PREVIEW mode)
  const handleCreatePreview = async (e) => {
    e.preventDefault();
    setIsSubmittingPreview(true);

    let params = {};
    if (actionFormType === 'ITEM_86') {
      if (!formItemName.trim()) {
        toast('Item name is required', 'error');
        setIsSubmittingPreview(false);
        return;
      }
      params = { item_name: formItemName.trim() };
    } else if (actionFormType === 'PRICE_UPDATE') {
      if (!formItemName.trim() || !formNewPrice) {
        toast('Item name and new price are required', 'error');
        setIsSubmittingPreview(false);
        return;
      }
      params = { item_name: formItemName.trim(), new_price: Number(formNewPrice) };
    } else if (actionFormType === 'COUPON_CREATE') {
      params = {
        code: formCouponCode.trim() || undefined,
        discount_value: Number(formDiscountVal) || 50,
        min_spend: Number(formMinSpend) || 299,
        discount_type: 'fixed',
      };
    }

    try {
      const res = await api.previewAiAction(actionFormType, params, formReason);
      setActivePreview(res);
      setPreviewModalOpen(true);
      toast('Action previewed! Verify before confirming execution.', 'info');
    } catch (err) {
      toast(err.message || 'Failed to generate action preview', 'error');
    } finally {
      setIsSubmittingPreview(false);
    }
  };

  // Confirm and Execute Action (CONFIRM -> EXECUTE mode)
  const handleConfirmAction = async () => {
    if (!activePreview?.action_id) return;
    setIsConfirmingAction(true);

    try {
      const res = await api.confirmAiAction(activePreview.action_id);
      toast(`Action #${res.action_id} executed successfully!`, 'success');
      setPreviewModalOpen(false);
      setActivePreview(null);
      // Refresh chat & logs
      setChatHistory((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          type: 'ai',
          text: `Action ${res.action_id} (${res.action_type}) confirmed and executed by manager. System state has been updated. Rollback snapshot preserved.`,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        }
      ]);
      if (activeTab === 'logs') loadActionLogs();
    } catch (err) {
      toast(err.message || 'Execution rejected: Verify role authorization.', 'error');
    } finally {
      setIsConfirmingAction(false);
    }
  };

  // Rollback Action
  const handleRollbackAction = async (actionId) => {
    if (!window.confirm(`Are you sure you want to rollback AI Action #${actionId}?`)) return;

    try {
      const res = await api.rollbackAiAction(actionId);
      toast(`Action #${res.action_id} successfully rolled back!`, 'success');
      loadActionLogs();
    } catch (err) {
      toast(err.message || 'Rollback failed', 'error');
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12 animate-fade-in">
      {/* HEADER COMMAND BAR */}
      <div className="bg-heritage-espresso text-heritage-cream p-6 rounded-3xl shadow-xl border border-heritage-espresso/20 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-heritage-gold/20 text-heritage-gold border border-heritage-gold/30 flex items-center justify-center shadow-inner">
            <Sparkles size={24} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-serif font-bold text-2xl text-heritage-cream">JayaAI Copilot</h2>
              <span className="bg-heritage-gold/20 text-heritage-gold border border-heritage-gold/30 text-[9px] font-black uppercase px-2 py-0.5 rounded-full tracking-wider">
                Enterprise v4.11
              </span>
            </div>
            <p className="text-xs text-heritage-cream/70 mt-0.5">
              Schema-Grounded Analytics • NL-to-SQL Safety Guardrails • Human-in-the-Loop Governance
            </p>
          </div>
        </div>

        {/* Pipeline Invariant Badges */}
        <div className="flex items-center gap-1.5 bg-white/5 border border-white/10 p-1.5 rounded-2xl text-[10px] font-black uppercase tracking-wider">
          <span className="px-2.5 py-1 rounded-xl bg-blue-500/20 text-blue-300">1. READ</span>
          <span className="text-white/20">→</span>
          <span className="px-2.5 py-1 rounded-xl bg-purple-500/20 text-purple-300">2. EXPLAIN</span>
          <span className="text-white/20">→</span>
          <span className="px-2.5 py-1 rounded-xl bg-amber-500/20 text-amber-300">3. PREVIEW</span>
          <span className="text-white/20">→</span>
          <span className="px-2.5 py-1 rounded-xl bg-emerald-500/20 text-emerald-300">4. CONFIRM</span>
          <span className="text-white/20">→</span>
          <span className="px-2.5 py-1 rounded-xl bg-heritage-gold/20 text-heritage-gold">5. EXECUTE</span>
        </div>
      </div>

      {/* NAVIGATION TABS */}
      <div className="flex items-center gap-2 border-b border-heritage-espresso/10 pb-2 overflow-x-auto">
        {[
          { id: 'copilot', label: 'Copilot Assistant', icon: Sparkles },
          { id: 'forecast', label: 'Demand Forecasting', icon: TrendingUp },
          { id: 'matrix', label: 'BCG Menu Matrix', icon: PieChart },
          { id: 'churn', label: 'Predictive Churn', icon: AlertTriangle },
          { id: 'upsell', label: 'Market Basket Upsell', icon: Package },
          { id: 'logs', label: 'Action Audit Ledger', icon: ShieldCheck },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-2xl text-xs font-bold transition-all shrink-0 ${
                active
                  ? 'bg-heritage-espresso text-white shadow-md'
                  : 'bg-white text-heritage-espresso/60 hover:bg-heritage-stone/40 border border-heritage-espresso/10'
              }`}
            >
              <Icon size={14} className={active ? 'text-heritage-gold' : ''} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* TAB 1: COPILOT ASSISTANT & GROUNDED ANALYTICS */}
      {activeTab === 'copilot' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Chat & Results Stream (Left 2 cols) */}
          <div className="lg:col-span-2 space-y-4">
            {/* Quick Chips */}
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
              {QUICK_CHIPS.map((chip, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSendQuery(chip.query)}
                  className="px-3 py-1.5 rounded-xl bg-white border border-heritage-espresso/15 text-[11px] font-bold text-heritage-espresso hover:bg-heritage-stone/40 transition-colors shrink-0 shadow-2xs"
                >
                  {chip.label}
                </button>
              ))}
            </div>

            {/* Chat Box */}
            <div className="bg-heritage-stone/20 border border-heritage-espresso/10 rounded-3xl p-5 min-h-[500px] max-h-[650px] overflow-y-auto space-y-4 flex flex-col">
              {chatHistory.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex ${msg.type === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-3xl p-4 shadow-sm ${
                      msg.type === 'user'
                        ? 'bg-heritage-espresso text-heritage-cream rounded-tr-xs'
                        : msg.isError
                        ? 'bg-red-50 border border-red-200 text-red-900 rounded-tl-xs'
                        : 'bg-white border border-heritage-espresso/10 text-heritage-espresso rounded-tl-xs'
                    }`}
                  >
                    {msg.text && <p className="text-sm font-medium leading-relaxed">{msg.text}</p>}

                    {/* Grounded Analytics Result Card */}
                    {msg.data && (
                      <div className="space-y-3.5 mt-1">
                        <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-2">
                          <h4 className="font-serif font-bold text-base text-heritage-espresso">
                            {msg.data.query_title || 'Analytics Insight'}
                          </h4>
                          <span
                            className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase tracking-wider ${
                              msg.data.is_estimated
                                ? 'bg-amber-100 text-amber-800 border border-amber-300'
                                : 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                            }`}
                          >
                            {msg.data.is_estimated ? 'Estimated Data' : 'Audited Exact'}
                          </span>
                        </div>

                        {/* Explanation text */}
                        <p className="text-xs text-heritage-espresso/80 leading-relaxed font-sans">
                          {msg.data.explanation}
                        </p>

                        {/* Metrics Grid */}
                        {msg.data.metrics && (
                          <div className="grid grid-cols-2 md:grid-cols-3 gap-2 py-1">
                            {Object.entries(msg.data.metrics).map(([k, v]) => (
                              <div key={k} className="bg-heritage-stone/30 p-2.5 rounded-xl text-center">
                                <p className="text-[9px] font-black uppercase tracking-wider text-heritage-espresso/60">
                                  {k.replace(/_/g, ' ')}
                                </p>
                                <p className="font-bold text-sm text-heritage-espresso mt-0.5">
                                  {typeof v === 'number' && k.includes('revenue') || k.includes('cogs') || k.includes('value')
                                    ? `₹${Number(v).toLocaleString('en-IN')}`
                                    : typeof v === 'number' && k.includes('percentage')
                                    ? `${v}%`
                                    : String(v)}
                                </p>
                              </div>
                            ))}
                          </div>
                        )}

                        {/* Peak Hour or Breakdown details */}
                        {msg.data.breakdown && (
                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 py-1">
                            {Object.entries(msg.data.breakdown).map(([k, item]) => (
                              <div key={k} className="bg-white p-2 rounded-xl border border-heritage-espresso/10 text-center">
                                <p className="text-[9px] font-black uppercase tracking-wider text-heritage-espresso/60">{k}</p>
                                <p className="font-bold text-xs text-heritage-espresso">₹{item.amount.toLocaleString('en-IN')}</p>
                                <p className="text-[10px] text-heritage-espresso/50">{item.percentage}%</p>
                              </div>
                            ))}
                          </div>
                        )}

                        {/* Estimated Disclaimer Alert */}
                        {msg.data.is_estimated && msg.data.disclaimer && (
                          <div className="bg-amber-50 border border-amber-300 p-2.5 rounded-xl text-amber-900 text-xs flex items-center gap-2">
                            <AlertTriangle size={14} className="shrink-0 text-amber-600" />
                            <span>{msg.data.disclaimer}</span>
                          </div>
                        )}

                        {/* Provenance & Citation Footnote */}
                        <div className="pt-2 border-t border-heritage-espresso/5 flex items-center justify-between text-[10px] text-heritage-espresso/50">
                          <span className="truncate max-w-[70%]">
                            Source: {msg.data.source_data_references}
                          </span>
                          <button
                            onClick={() => handleExplain(msg.query || msg.data.query_title)}
                            className="font-bold text-heritage-terracotta hover:underline flex items-center gap-1"
                          >
                            <Info size={11} /> Explain Calculation
                          </button>
                        </div>
                      </div>
                    )}

                    <span className="block text-[8px] text-right mt-1 opacity-40">{msg.time}</span>
                  </div>
                </div>
              ))}

              {isQuerying && (
                <div className="flex justify-start">
                  <div className="bg-white border border-heritage-espresso/10 rounded-2xl p-4 flex items-center gap-3">
                    <div className="w-4 h-4 border-2 border-heritage-gold border-t-transparent rounded-full animate-spin" />
                    <span className="text-xs text-heritage-espresso/70 italic">
                      Querying database ledger with SQL injection filters...
                    </span>
                  </div>
                </div>
              )}
              <div ref={chatBottomRef} />
            </div>

            {/* Input Bar */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendQuery();
              }}
              className="flex items-center gap-2 bg-white border border-heritage-espresso/20 p-2 rounded-2xl shadow-sm focus-within:border-heritage-terracotta"
            >
              <input
                type="text"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
                placeholder="Ask JayaAI a question (e.g., 'What were today's sales?' or 'Show peak hours')..."
                className="flex-1 bg-transparent px-3 py-1.5 text-sm outline-hidden text-heritage-espresso placeholder:text-heritage-espresso/40"
              />
              <button
                type="submit"
                disabled={isQuerying || !queryInput.trim()}
                className="px-4 py-2 bg-heritage-espresso text-white rounded-xl text-xs font-bold hover:bg-heritage-espresso/90 transition-colors disabled:opacity-40 flex items-center gap-1.5"
              >
                <span>Ask</span>
                <Send size={13} />
              </button>
            </form>
          </div>

          {/* Right Panel: Action Staging & Explainability */}
          <div className="space-y-6">
            {/* EXPLAINABILITY PANEL */}
            {explanationData && (
              <div className="bg-white p-5 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-3 animate-fade-in">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-purple-700">
                    <HelpCircle size={16} />
                    <h4 className="font-bold text-xs uppercase tracking-wider">Explainability Dossier</h4>
                  </div>
                  <button onClick={() => setExplanationData(null)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                    <X size={14} />
                  </button>
                </div>
                <div className="space-y-2 text-xs">
                  <div>
                    <span className="font-bold text-heritage-espresso">Metric: </span>
                    <span className="text-heritage-espresso/80">{explanationData.metric}</span>
                  </div>
                  <div className="bg-purple-50/50 p-2.5 rounded-xl border border-purple-100 font-mono text-[11px] text-purple-900">
                    {explanationData.formula}
                  </div>
                  <div>
                    <span className="font-bold text-heritage-espresso">Tables: </span>
                    <span className="text-heritage-espresso/70">{explanationData.tables_queried?.join(', ')}</span>
                  </div>
                  <div>
                    <span className="font-bold text-heritage-espresso">Confidence: </span>
                    <span className="font-bold text-emerald-700">{explanationData.confidence_score}</span>
                  </div>
                  <p className="text-[11px] text-heritage-espresso/70 italic">{explanationData.explanation}</p>
                </div>
              </div>
            )}

            {/* ACTION STAGING DRAWER (HUMAN-IN-THE-LOOP) */}
            <div className="bg-white p-6 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-4">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-heritage-terracotta/10 text-heritage-terracotta">
                  <UtensilsCrossed size={18} />
                </div>
                <div>
                  <h3 className="font-serif font-bold text-base text-heritage-espresso">Action Stage & Preview</h3>
                  <p className="text-[11px] text-heritage-espresso/60">Generate preview before confirming mutations</p>
                </div>
              </div>

              {/* Action Type Selector */}
              <div className="grid grid-cols-3 gap-1.5 bg-heritage-stone/30 p-1 rounded-2xl">
                {[
                  { id: 'ITEM_86', label: '86 Dish' },
                  { id: 'PRICE_UPDATE', label: 'Price' },
                  { id: 'COUPON_CREATE', label: 'Coupon' },
                ].map((act) => (
                  <button
                    key={act.id}
                    type="button"
                    onClick={() => setActionFormType(act.id)}
                    className={`py-1.5 text-[10px] font-black uppercase tracking-wider rounded-xl transition-all ${
                      actionFormType === act.id
                        ? 'bg-white text-heritage-espresso shadow-xs'
                        : 'text-heritage-espresso/50 hover:text-heritage-espresso'
                    }`}
                  >
                    {act.label}
                  </button>
                ))}
              </div>

              {/* Action Form */}
              <form onSubmit={handleCreatePreview} className="space-y-3 text-xs">
                {actionFormType === 'ITEM_86' && (
                  <div>
                    <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">
                      Dish Name to 86 (Out-of-Stock)
                    </label>
                    <input
                      type="text"
                      value={formItemName}
                      onChange={(e) => setFormItemName(e.target.value)}
                      placeholder="e.g. Heritage Chicken Biryani"
                      className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta"
                      required
                    />
                  </div>
                )}

                {actionFormType === 'PRICE_UPDATE' && (
                  <>
                    <div>
                      <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">
                        Dish Name
                      </label>
                      <input
                        type="text"
                        value={formItemName}
                        onChange={(e) => setFormItemName(e.target.value)}
                        placeholder="e.g. Mutton Rogan Josh"
                        className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">
                        New Selling Price (₹)
                      </label>
                      <input
                        type="number"
                        value={formNewPrice}
                        onChange={(e) => setFormNewPrice(e.target.value)}
                        placeholder="e.g. 420"
                        className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta"
                        required
                      />
                    </div>
                  </>
                )}

                {actionFormType === 'COUPON_CREATE' && (
                  <>
                    <div>
                      <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">
                        Coupon Code
                      </label>
                      <input
                        type="text"
                        value={formCouponCode}
                        onChange={(e) => setFormCouponCode(e.target.value.toUpperCase())}
                        placeholder="e.g. FESTIVE50 (Leave blank for auto)"
                        className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta uppercase"
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">Discount (₹)</label>
                        <input
                          type="number"
                          value={formDiscountVal}
                          onChange={(e) => setFormDiscountVal(e.target.value)}
                          className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta"
                          required
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">Min Spend (₹)</label>
                        <input
                          type="number"
                          value={formMinSpend}
                          onChange={(e) => setFormMinSpend(e.target.value)}
                          className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta"
                          required
                        />
                      </div>
                    </div>
                  </>
                )}

                <div>
                  <label className="block text-[10px] font-black uppercase text-heritage-espresso/60 mb-1">
                    Operational Reason / Memo
                  </label>
                  <input
                    type="text"
                    value={formReason}
                    onChange={(e) => setFormReason(e.target.value)}
                    placeholder="e.g. Raw material stock delayed"
                    className="w-full px-3 py-2 rounded-xl border border-heritage-espresso/15 outline-hidden focus:border-heritage-terracotta"
                  />
                </div>

                <button
                  type="submit"
                  disabled={isSubmittingPreview}
                  className="w-full py-2.5 bg-heritage-terracotta text-white rounded-xl font-bold hover:bg-heritage-terracotta/90 transition-colors shadow-sm mt-2 disabled:opacity-50"
                >
                  {isSubmittingPreview ? 'Generating Preview...' : 'Stage Action Preview'}
                </button>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: DEMAND FORECASTING */}
      {activeTab === 'forecast' && (
        <div className="bg-white p-6 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-serif font-bold text-xl text-heritage-espresso">7-Day Order Volume Forecast</h3>
              <p className="text-xs text-heritage-espresso/60">Holt's Double Exponential Smoothing (ETS) with confidence envelopes</p>
            </div>
            <button onClick={loadForecast} className="px-3 py-1.5 border rounded-xl text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/30">
              Refresh Forecast
            </button>
          </div>

          {forecastData?.forecasts ? (
            <>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={forecastData.forecasts}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.15} />
                    <XAxis dataKey="forecast_date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area type="monotone" dataKey="confidence_upper" stroke="#93c5fd" fill="#dbeafe" fillOpacity={0.4} name="Upper Bound" />
                    <Area type="monotone" dataKey="predicted_order_volume" stroke="#d97706" fill="#fde68a" fillOpacity={0.6} name="Predicted Orders" />
                    <Area type="monotone" dataKey="confidence_lower" stroke="#93c5fd" fill="#dbeafe" fillOpacity={0.4} name="Lower Bound" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-heritage-stone/30 text-[10px] font-black uppercase text-heritage-espresso/60">
                    <tr>
                      <th className="p-3">Forecast Date</th>
                      <th className="p-3">Predicted Volume</th>
                      <th className="p-3">Lower Bound</th>
                      <th className="p-3">Upper Bound</th>
                      <th className="p-3">Model</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-heritage-espresso/5">
                    {forecastData.forecasts.map((f, i) => (
                      <tr key={i} className="hover:bg-heritage-stone/10">
                        <td className="p-3 font-bold">{f.forecast_date}</td>
                        <td className="p-3 font-mono font-bold text-amber-700">{Math.round(f.predicted_order_volume)} orders</td>
                        <td className="p-3 font-mono text-heritage-espresso/60">{Math.round(f.confidence_lower)}</td>
                        <td className="p-3 font-mono text-heritage-espresso/60">{Math.round(f.confidence_upper)}</td>
                        <td className="p-3 text-[10px] font-mono">{f.model}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <div className="p-12 text-center text-heritage-espresso/40">Loading forecast data...</div>
          )}
        </div>
      )}

      {/* TAB 3: BCG MENU MATRIX */}
      {activeTab === 'matrix' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-emerald-50 border border-emerald-200 p-4 rounded-3xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-emerald-800">STARS</span>
              <p className="text-xl font-bold text-emerald-950 mt-1">{menuMatrixData?.quadrant_breakdown?.stars?.length || 0} Dishes</p>
              <p className="text-[11px] text-emerald-800/80 mt-1">High Popularity & High Margin. Maintain consistency and protect recipe specs.</p>
            </div>
            <div className="bg-blue-50 border border-blue-200 p-4 rounded-3xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-blue-800">PLOWHORSES</span>
              <p className="text-xl font-bold text-blue-950 mt-1">{menuMatrixData?.quadrant_breakdown?.plowhorses?.length || 0} Dishes</p>
              <p className="text-[11px] text-blue-800/80 mt-1">High Popularity & Low Margin. Candidates for modest price adjustment or ingredient optimization.</p>
            </div>
            <div className="bg-amber-50 border border-amber-200 p-4 rounded-3xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-amber-800">PUZZLES</span>
              <p className="text-xl font-bold text-amber-950 mt-1">{menuMatrixData?.quadrant_breakdown?.puzzles?.length || 0} Dishes</p>
              <p className="text-[11px] text-amber-800/80 mt-1">Low Popularity & High Margin. Boost menu visibility and waiter recommendations.</p>
            </div>
            <div className="bg-red-50 border border-red-200 p-4 rounded-3xl">
              <span className="text-[10px] font-black uppercase tracking-wider text-red-800">DOGS</span>
              <p className="text-xl font-bold text-red-950 mt-1">{menuMatrixData?.quadrant_breakdown?.dogs?.length || 0} Dishes</p>
              <p className="text-[11px] text-red-800/80 mt-1">Low Popularity & Low Margin. Re-engineer recipe or consider menu rationalization.</p>
            </div>
          </div>

          <div className="bg-white p-6 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-4">
            <h3 className="font-serif font-bold text-lg text-heritage-espresso">Full Kasavana & Smith BCG Matrix</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-heritage-stone/30 text-[10px] font-black uppercase text-heritage-espresso/60">
                  <tr>
                    <th className="p-3">Dish</th>
                    <th className="p-3">Quadrant</th>
                    <th className="p-3">Units Sold</th>
                    <th className="p-3">Gross Revenue</th>
                    <th className="p-3">Gross Profit</th>
                    <th className="p-3">Recommended Strategy</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-heritage-espresso/5">
                  {menuMatrixData?.matrix?.map((m, i) => (
                    <tr key={i} className="hover:bg-heritage-stone/10">
                      <td className="p-3 font-bold text-heritage-espresso">{m.item_name}</td>
                      <td className="p-3">
                        <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase ${
                          m.quadrant === 'STAR' ? 'bg-emerald-100 text-emerald-800' :
                          m.quadrant === 'PLOWHORSE' ? 'bg-blue-100 text-blue-800' :
                          m.quadrant === 'PUZZLE' ? 'bg-amber-100 text-amber-800' : 'bg-red-100 text-red-800'
                        }`}>
                          {m.quadrant}
                        </span>
                      </td>
                      <td className="p-3 font-mono">{m.sales_volume}</td>
                      <td className="p-3 font-mono font-bold">₹{m.total_revenue.toLocaleString('en-IN')}</td>
                      <td className="p-3 font-mono text-emerald-700 font-bold">₹{m.gross_profit.toLocaleString('en-IN')}</td>
                      <td className="p-3 text-[11px] text-heritage-espresso/80">{m.recommended_action}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: PREDICTIVE CHURN */}
      {activeTab === 'churn' && (
        <div className="bg-white p-6 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-serif font-bold text-xl text-heritage-espresso">Predictive Churn Radar</h3>
              <p className="text-xs text-heritage-espresso/60">
                {churnData?.high_risk_count || 0} high-risk customers identified out of {churnData?.evaluated_customers || 0} patrons
              </p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-heritage-stone/30 text-[10px] font-black uppercase text-heritage-espresso/60">
                <tr>
                  <th className="p-3">Customer ID</th>
                  <th className="p-3">Risk Tier</th>
                  <th className="p-3">Churn Probability</th>
                  <th className="p-3">Days Inactive</th>
                  <th className="p-3">Suggested Win-Back Voucher</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {churnData?.risks?.map((r, i) => (
                  <tr key={i} className="hover:bg-heritage-stone/10">
                    <td className="p-3 font-mono text-heritage-espresso/70">{r.customer_id.slice(0, 8)}...</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase ${
                        r.risk_tier === 'CRITICAL' ? 'bg-red-100 text-red-800' :
                        r.risk_tier === 'HIGH' ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
                      }`}>
                        {r.risk_tier}
                      </span>
                    </td>
                    <td className="p-3 font-mono font-bold">{(r.churn_probability * 100).toFixed(0)}%</td>
                    <td className="p-3 font-mono">{r.days_inactive} days</td>
                    <td className="p-3 font-mono text-heritage-terracotta font-bold">{r.suggested_voucher || 'WELCOMEBACK'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 5: MARKET BASKET UPSELL */}
      {activeTab === 'upsell' && (
        <div className="bg-white p-6 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-serif font-bold text-xl text-heritage-espresso">Market Basket Association Rules</h3>
              <p className="text-xs text-heritage-espresso/60">Apriori frequent itemset mining for server and counter upselling</p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {upsellData?.upsell_rules?.map((rule, i) => (
              <div key={i} className="bg-heritage-stone/20 p-4 rounded-2xl border border-heritage-espresso/10 space-y-2">
                <div className="flex items-center justify-between text-[10px] font-black uppercase text-heritage-espresso/60">
                  <span>Lift: {rule.lift.toFixed(2)}x</span>
                  <span>Confidence: {(rule.confidence * 100).toFixed(0)}%</span>
                </div>
                <div className="flex items-center gap-2 text-sm font-bold text-heritage-espresso">
                  <span className="text-heritage-terracotta">{rule.antecedent?.join(', ')}</span>
                  <span>→</span>
                  <span className="text-emerald-700">{rule.consequent?.join(', ')}</span>
                </div>
                <p className="text-xs text-heritage-espresso/80 italic bg-white p-2.5 rounded-xl border border-heritage-espresso/10">
                  "{rule.suggestion_phrase}"
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 6: ACTION AUDIT LOGS */}
      {activeTab === 'logs' && (
        <div className="bg-white p-6 rounded-3xl border border-heritage-espresso/15 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-serif font-bold text-xl text-heritage-espresso">AI Action Audit Trail</h3>
              <p className="text-xs text-heritage-espresso/60">Immutable record of all AI previews, executions, and rollbacks</p>
            </div>
            <button onClick={loadActionLogs} className="px-3 py-1.5 border rounded-xl text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/30">
              Refresh Logs
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-heritage-stone/30 text-[10px] font-black uppercase text-heritage-espresso/60">
                <tr>
                  <th className="p-3">Action ID</th>
                  <th className="p-3">Type</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Actor Role</th>
                  <th className="p-3">Created</th>
                  <th className="p-3">Executed</th>
                  <th className="p-3 text-right">Rollback</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {actionLogs.map((log) => (
                  <tr key={log.action_id} className="hover:bg-heritage-stone/10">
                    <td className="p-3 font-mono font-bold text-heritage-espresso">{log.action_id}</td>
                    <td className="p-3 font-bold">{log.action_type}</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full text-[9px] font-black uppercase ${
                        log.status === 'EXECUTED' ? 'bg-emerald-100 text-emerald-800' :
                        log.status === 'PREVIEWED' ? 'bg-blue-100 text-blue-800' : 'bg-gray-100 text-gray-800'
                      }`}>
                        {log.status}
                      </span>
                    </td>
                    <td className="p-3 text-[10px] uppercase font-bold text-heritage-espresso/60">{log.actor_role || 'manager'}</td>
                    <td className="p-3 text-[10px] text-heritage-espresso/60">{log.created_at ? new Date(log.created_at).toLocaleTimeString() : 'N/A'}</td>
                    <td className="p-3 text-[10px] text-heritage-espresso/60">{log.executed_at ? new Date(log.executed_at).toLocaleTimeString() : 'N/A'}</td>
                    <td className="p-3 text-right">
                      {log.status === 'EXECUTED' && (
                        <button
                          onClick={() => handleRollbackAction(log.action_id)}
                          className="px-2.5 py-1 rounded-lg bg-heritage-stone/40 hover:bg-red-50 hover:text-red-700 text-heritage-espresso text-[10px] font-bold border border-heritage-espresso/15 transition-colors"
                        >
                          Rollback
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* PREVIEW & CONFIRM MODAL (CRITICAL STEP 3 & 4) */}
      {previewModalOpen && activePreview && (
        <div className="fixed inset-0 bg-heritage-espresso/70 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-fade-in">
          <div className="bg-heritage-cream w-full max-w-xl rounded-3xl border border-heritage-espresso/20 shadow-2xl overflow-hidden flex flex-col">
            <div className="bg-heritage-espresso text-heritage-cream p-5 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-xl bg-amber-500/20 text-amber-400">
                  <AlertTriangle size={20} />
                </div>
                <div>
                  <h3 className="font-serif font-bold text-lg">Confirm AI Mutation</h3>
                  <p className="text-xs text-heritage-cream/60">ID: {activePreview.action_id}</p>
                </div>
              </div>
              <button onClick={() => setPreviewModalOpen(false)} className="text-heritage-cream/60 hover:text-white">
                <X size={20} />
              </button>
            </div>

            <div className="p-6 space-y-4 text-xs">
              <div className="bg-amber-50 border border-amber-300 p-3.5 rounded-2xl text-amber-900 leading-relaxed">
                <span className="font-bold">HUMAN GOVERNANCE REQUIRED: </span>
                AI cannot execute financial or operational changes autonomously. Please review the planned impact before confirming.
              </div>

              <div className="bg-white p-4 rounded-2xl border border-heritage-espresso/10 space-y-2">
                <p className="font-bold text-heritage-espresso text-sm">Action: {activePreview.action_type}</p>
                <p className="text-heritage-espresso/80">{activePreview.preview_data?.effect}</p>
                {activePreview.preview_data?.affected_channels && (
                  <p className="text-[11px] text-heritage-espresso/60">
                    Affected Channels: {activePreview.preview_data.affected_channels.join(', ')}
                  </p>
                )}
                {activePreview.preview_data?.reversibility && (
                  <p className="text-[11px] text-emerald-700 font-medium">
                    Reversibility: {activePreview.preview_data.reversibility}
                  </p>
                )}
              </div>
            </div>

            <div className="bg-white border-t border-heritage-espresso/10 p-4 px-6 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setPreviewModalOpen(false)}
                className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/30 transition-colors"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmAction}
                disabled={isConfirmingAction}
                className="px-5 py-2 rounded-xl bg-heritage-terracotta text-white text-xs font-bold hover:bg-heritage-terracotta/90 transition-colors shadow-md disabled:opacity-50"
              >
                {isConfirmingAction ? 'Executing...' : 'Confirm & Authorize Execution'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
