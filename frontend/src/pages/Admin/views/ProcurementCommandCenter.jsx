import React, { useState, useEffect } from 'react';
import { PackageOpen, TrendingDown, Clock, ShieldAlert, ArrowRightLeft, Activity } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';
import { useToast } from '../../../context/ToastContext';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function ProcurementCommandCenter() {
  const { activeContext } = useEnterprise();
  const { showToast } = useToast();
  
  const [loading, setLoading] = useState(true);
  const [metrics, setMetrics] = useState({
    openPOs: 0,
    expectedReceipts: 0,
    pendingTransfers: 0,
    activeBatches: 0,
    totalSpend: 0
  });
  
  // We'll mock a simple spend chart for the dashboard
  const spendData = [
    { name: 'Mon', spend: 12000 },
    { name: 'Tue', spend: 8000 },
    { name: 'Wed', spend: 24000 },
    { name: 'Thu', spend: 18000 },
    { name: 'Fri', spend: 32000 },
    { name: 'Sat', spend: 41000 },
    { name: 'Sun', spend: 28000 },
  ];

  useEffect(() => {
    fetchDashboardData();
  }, [activeContext]);

  const fetchDashboardData = async () => {
    setLoading(true);
    try {
      // In a real implementation we'd hit a `/api/v1/enterprise/procurement-dashboard`
      // Or we derive from standard list APIs as per the plan
      const [pos, batches] = await Promise.all([
        api.listPurchaseOrders(),
        api.listCKBatches()
      ]);
      
      const purchaseOrders = pos.data || [];
      const openPOs = purchaseOrders.filter(po => ['draft', 'submitted', 'approved', 'partially_received'].includes(po.status.toLowerCase())).length;
      const expectedReceipts = purchaseOrders.filter(po => po.status.toLowerCase() === 'approved' || po.status.toLowerCase() === 'partially_received').length;
      const totalSpend = purchaseOrders
        .filter(po => po.status !== 'cancelled')
        .reduce((sum, po) => sum + parseFloat(po.total_amount || 0), 0);
        
      const activeBatches = (batches.batches || []).filter(b => b.status === 'in_progress').length;

      setMetrics({
        openPOs,
        expectedReceipts,
        pendingTransfers: 0, // Would derive from transfers API
        activeBatches,
        totalSpend
      });

    } catch (err) {
      showToast('Failed to load procurement dashboard', 'error');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-amber-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
          <PackageOpen className="w-6 h-6 text-amber-600" />
          Procurement Command Center
        </h2>
        <p className="text-gray-500 mt-1">Executive KPIs for supply chain, inventory, and central kitchen operations.</p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-gray-500">Open Purchase Orders</h3>
            <div className="w-10 h-10 rounded-full bg-blue-50 flex items-center justify-center">
              <Clock className="w-5 h-5 text-blue-600" />
            </div>
          </div>
          <div className="text-3xl font-bold text-gray-900">{metrics.openPOs}</div>
          <p className="text-sm text-gray-500 mt-2">Requires attention</p>
        </div>

        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-gray-500">Expected Receipts</h3>
            <div className="w-10 h-10 rounded-full bg-amber-50 flex items-center justify-center">
              <ShieldAlert className="w-5 h-5 text-amber-600" />
            </div>
          </div>
          <div className="text-3xl font-bold text-gray-900">{metrics.expectedReceipts}</div>
          <p className="text-sm text-gray-500 mt-2">Approved POs pending GRN</p>
        </div>

        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-gray-500">Active CK Batches</h3>
            <div className="w-10 h-10 rounded-full bg-purple-50 flex items-center justify-center">
              <Activity className="w-5 h-5 text-purple-600" />
            </div>
          </div>
          <div className="text-3xl font-bold text-gray-900">{metrics.activeBatches}</div>
          <p className="text-sm text-gray-500 mt-2">In production</p>
        </div>

        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-gray-500">Total Purchase Spend</h3>
            <div className="w-10 h-10 rounded-full bg-green-50 flex items-center justify-center">
              <TrendingDown className="w-5 h-5 text-green-600" />
            </div>
          </div>
          <div className="text-3xl font-bold text-gray-900">₹{metrics.totalSpend.toLocaleString()}</div>
          <p className="text-sm text-gray-500 mt-2">Month to date</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Spend Chart */}
        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <h3 className="text-lg font-bold text-gray-900 mb-6">Weekly Purchase Spend</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={spendData}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E5E7EB" />
                <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{fill: '#6B7280'}} dy={10} />
                <YAxis axisLine={false} tickLine={false} tick={{fill: '#6B7280'}} tickFormatter={(v) => `₹${v/1000}k`} />
                <Tooltip 
                  contentStyle={{borderRadius: '8px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'}}
                  formatter={(value) => [`₹${value}`, 'Spend']}
                />
                <Area 
                  type="monotone" 
                  dataKey="spend" 
                  stroke="#D97706" 
                  strokeWidth={3}
                  fillOpacity={1} 
                  fill="url(#colorSpend)" 
                />
                <defs>
                  <linearGradient id="colorSpend" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F59E0B" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#F59E0B" stopOpacity={0}/>
                  </linearGradient>
                </defs>
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Quick Links */}
        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
          <h3 className="text-lg font-bold text-gray-900 mb-6">Procurement Workflows</h3>
          <div className="grid grid-cols-2 gap-4">
            <a href="/admin/procurement/purchase-orders" className="flex flex-col p-4 rounded-xl border border-gray-100 bg-gray-50 hover:bg-amber-50 hover:border-amber-200 transition-colors group">
              <ShoppingCart className="w-6 h-6 text-gray-400 group-hover:text-amber-600 mb-3" />
              <span className="font-semibold text-gray-900">Purchase Orders</span>
              <span className="text-xs text-gray-500 mt-1">Create & approve POs</span>
            </a>
            <a href="/admin/procurement/goods-receipts" className="flex flex-col p-4 rounded-xl border border-gray-100 bg-gray-50 hover:bg-amber-50 hover:border-amber-200 transition-colors group">
              <PackageOpen className="w-6 h-6 text-gray-400 group-hover:text-amber-600 mb-3" />
              <span className="font-semibold text-gray-900">Goods Receipts</span>
              <span className="text-xs text-gray-500 mt-1">Record incoming GRNs</span>
            </a>
            <a href="/admin/procurement/transfers" className="flex flex-col p-4 rounded-xl border border-gray-100 bg-gray-50 hover:bg-amber-50 hover:border-amber-200 transition-colors group">
              <ArrowRightLeft className="w-6 h-6 text-gray-400 group-hover:text-amber-600 mb-3" />
              <span className="font-semibold text-gray-900">Inter-Outlet Transfers</span>
              <span className="text-xs text-gray-500 mt-1">Move stock between outlets</span>
            </a>
            <a href="/admin/procurement/central-kitchen" className="flex flex-col p-4 rounded-xl border border-gray-100 bg-gray-50 hover:bg-amber-50 hover:border-amber-200 transition-colors group">
              <ChefHat className="w-6 h-6 text-gray-400 group-hover:text-amber-600 mb-3" />
              <span className="font-semibold text-gray-900">Central Kitchen</span>
              <span className="text-xs text-gray-500 mt-1">Plan & yield batches</span>
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
