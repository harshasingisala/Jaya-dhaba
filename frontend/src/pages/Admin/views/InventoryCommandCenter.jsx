import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Package,
  AlertTriangle,
  Layers,
  Trash2,
  Plus,
  RefreshCw,
  Search,
  Filter,
  ArrowDownRight,
  ArrowUpRight,
  Scale,
  Calendar,
  DollarSign,
  TrendingDown,
  Clock,
  CheckCircle2,
  XCircle,
  X
} from 'lucide-react';
import api from '../../../api';

export default function InventoryCommandCenter() {
  const [activeTab, setActiveTab] = useState('materials'); // 'materials' | 'batches' | 'valuation' | 'transactions'
  const [loading, setLoading] = useState(true);
  const [materials, setMaterials] = useState([]);
  const [batches, setBatches] = useState([]);
  const [valuation, setValuation] = useState({ total_valuation: '0.0000', materials: [] });
  const [lowStock, setLowStock] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');

  // Modals
  const [showAddMaterial, setShowAddMaterial] = useState(false);
  const [showAdjustModal, setShowAdjustModal] = useState(false);
  const [showWastageModal, setShowWastageModal] = useState(false);
  const [selectedMaterial, setSelectedMaterial] = useState(null);

  // Forms
  const [materialForm, setMaterialForm] = useState({
    name: '',
    sku: '',
    category: 'Grains',
    base_unit: 'kg',
    storage_unit: 'kg',
    purchase_unit: 'kg',
    current_cost: '',
    par_level: '',
    reorder_level: '',
  });

  const [adjustForm, setAdjustForm] = useState({
    quantity: '',
    unit: 'kg',
    reason: 'Inventory count reconciliation',
  });

  const [wastageForm, setWastageForm] = useState({
    quantity: '',
    unit: 'kg',
    reason: 'Spoilage',
    notes: '',
  });

  const [actionMessage, setActionMessage] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [mats, bchs, val, low, txs] = await Promise.all([
        api.getRawMaterials().catch(() => []),
        api.getInventoryBatches().catch(() => []),
        api.getInventoryValuation().catch(() => ({ total_valuation: '0.0000', materials: [] })),
        api.getLowStockMaterials().catch(() => []),
        api.getInventoryTransactions().catch(() => []),
      ]);
      setMaterials(Array.isArray(mats) ? mats : []);
      setBatches(Array.isArray(bchs) ? bchs : []);
      setValuation(val || { total_valuation: '0.0000', materials: [] });
      setLowStock(Array.isArray(low) ? low : []);
      setTransactions(Array.isArray(txs) ? txs : []);
    } catch (err) {
      console.error('[InventoryCommandCenter] Failed to load data:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateMaterial = async (e) => {
    e.preventDefault();
    try {
      await api.createRawMaterial({
        ...materialForm,
        current_cost: Number(materialForm.current_cost || 0),
        par_level: Number(materialForm.par_level || 0),
        reorder_level: Number(materialForm.reorder_level || 0),
      });
      setShowAddMaterial(false);
      setMaterialForm({
        name: '',
        sku: '',
        category: 'Grains',
        base_unit: 'kg',
        storage_unit: 'kg',
        purchase_unit: 'kg',
        current_cost: '',
        par_level: '',
        reorder_level: '',
      });
      setActionMessage({ type: 'success', text: 'Material created successfully.' });
      loadData();
    } catch (err) {
      setActionMessage({ type: 'error', text: err.message || 'Failed to create material.' });
    }
  };

  const handleAdjustStock = async (e) => {
    e.preventDefault();
    if (!selectedMaterial) return;
    try {
      await api.recordStockAdjustment({
        raw_material_id: selectedMaterial.id,
        quantity: parseFloat(adjustForm.quantity),
        unit: adjustForm.unit || selectedMaterial.base_unit,
        reason: adjustForm.reason,
      });
      setShowAdjustModal(false);
      setAdjustForm({ quantity: '', unit: 'kg', reason: 'Inventory count reconciliation' });
      setActionMessage({ type: 'success', text: `Stock adjusted for ${selectedMaterial.name}.` });
      loadData();
    } catch (err) {
      setActionMessage({ type: 'error', text: err.message || 'Failed to adjust stock.' });
    }
  };

  const handleRecordWastage = async (e) => {
    e.preventDefault();
    if (!selectedMaterial) return;
    try {
      await api.recordWastage({
        raw_material_id: selectedMaterial.id,
        quantity: parseFloat(wastageForm.quantity),
        unit: wastageForm.unit || selectedMaterial.base_unit,
        reason: wastageForm.reason,
        notes: wastageForm.notes,
      });
      setShowWastageModal(false);
      setWastageForm({ quantity: '', unit: 'kg', reason: 'Spoilage', notes: '' });
      setActionMessage({ type: 'success', text: `Wastage recorded for ${selectedMaterial.name}.` });
      loadData();
    } catch (err) {
      setActionMessage({ type: 'error', text: err.message || 'Failed to record wastage.' });
    }
  };

  const filteredMaterials = materials.filter((m) =>
    (m.name || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    (m.sku || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    (m.category || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  const filteredBatches = batches.filter((b) =>
    (b.batch_number || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    (b.raw_material?.name || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-8 animate-fadeIn pb-12">
      {/* HEADER & METRIC TILES */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-heritage-espresso tracking-tight flex items-center gap-3">
            <Package className="text-heritage-gold" size={32} />
            Inventory & Stock Control
          </h1>
          <p className="text-xs uppercase tracking-[0.25em] text-heritage-espresso/60 font-bold mt-1">
            Authoritative FEFO / FIFO Batch Ledger • Real-time Costing & Valuation
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={loadData}
            disabled={loading}
            className="px-4 py-2.5 bg-white border border-heritage-espresso/15 rounded-xl text-heritage-espresso text-xs font-black uppercase tracking-wider hover:bg-heritage-stone/50 transition-all flex items-center gap-2 shadow-sm"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
          <button
            onClick={() => setShowAddMaterial(true)}
            className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all flex items-center gap-2 shadow-lg shadow-heritage-espresso/10"
          >
            <Plus size={16} />
            Add Material
          </button>
        </div>
      </div>

      {/* NOTIFICATION BANNER */}
      {actionMessage && (
        <div
          className={`p-4 rounded-xl flex items-center justify-between text-xs font-bold ${
            actionMessage.type === 'success'
              ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
              : 'bg-red-50 text-red-800 border border-red-200'
          }`}
        >
          <span>{actionMessage.text}</span>
          <button onClick={() => setActionMessage(null)} className="opacity-60 hover:opacity-100">
            <X size={14} />
          </button>
        </div>
      )}

      {/* KPI METRIC CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-heritage-espresso/10 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">
              Total Stock Valuation
            </span>
            <div className="text-2xl font-black text-heritage-espresso mt-1">
              ₹{Number(valuation.total_valuation || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
            <span className="text-[10px] text-heritage-espresso/60 font-medium">Weighted Batch Value</span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-heritage-gold/15 text-heritage-espresso flex items-center justify-center">
            <DollarSign size={22} />
          </div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-heritage-espresso/10 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">
              Active Stock Batches
            </span>
            <div className="text-2xl font-black text-heritage-espresso mt-1">
              {batches.filter((b) => b.status === 'ACTIVE').length}
            </div>
            <span className="text-[10px] text-emerald-600 font-medium">Authoritative FIFO/FEFO Queue</span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <Layers size={22} />
          </div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-heritage-espresso/10 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">
              Low Stock Alerts
            </span>
            <div className="text-2xl font-black text-amber-600 mt-1">{lowStock.length}</div>
            <span className="text-[10px] text-amber-700 font-medium">At or below reorder level</span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
            <AlertTriangle size={22} />
          </div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-heritage-espresso/10 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">
              Ledger Transactions
            </span>
            <div className="text-2xl font-black text-heritage-espresso mt-1">{transactions.length}</div>
            <span className="text-[10px] text-heritage-espresso/60 font-medium">Append-only audit trail</span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center">
            <Scale size={22} />
          </div>
        </div>
      </div>

      {/* NAVIGATION TABS & SEARCH */}
      <div className="bg-white rounded-2xl border border-heritage-espresso/10 p-2 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div className="flex items-center gap-1 overflow-x-auto">
          {[
            { id: 'materials', label: 'Raw Materials', icon: <Package size={14} /> },
            { id: 'batches', label: 'Stock Batches (FIFO/FEFO)', icon: <Layers size={14} /> },
            { id: 'valuation', label: 'Valuation Breakdown', icon: <DollarSign size={14} /> },
            { id: 'transactions', label: 'Audit Ledger', icon: <Scale size={14} /> },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all whitespace-nowrap ${
                activeTab === tab.id
                  ? 'bg-heritage-espresso text-white shadow-md'
                  : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>

        <div className="relative min-w-[260px]">
          <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-heritage-espresso/40" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search materials, SKU, batch #..."
            className="w-full pl-9 pr-4 py-2 bg-heritage-stone/30 border border-heritage-espresso/10 rounded-xl text-xs text-heritage-espresso placeholder-heritage-espresso/40 focus:outline-none focus:border-heritage-espresso focus:bg-white"
          />
        </div>
      </div>

      {/* TAB CONTENTS */}
      {activeTab === 'materials' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">Material / SKU</th>
                  <th className="py-3.5 px-4 font-black">Category</th>
                  <th className="py-3.5 px-4 font-black text-right">Current Stock</th>
                  <th className="py-3.5 px-4 font-black text-right">Reorder Level</th>
                  <th className="py-3.5 px-4 font-black text-right">Latest Cost</th>
                  <th className="py-3.5 px-4 font-black text-center">Status</th>
                  <th className="py-3.5 px-4 font-black text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {filteredMaterials.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No raw materials found. Add your first ingredient to begin stock tracking.
                    </td>
                  </tr>
                ) : (
                  filteredMaterials.map((mat) => {
                    const isLow = Number(mat.current_stock || 0) <= Number(mat.reorder_level || 0);
                    return (
                      <tr key={mat.id} className="hover:bg-heritage-stone/20 transition-colors">
                        <td className="py-3.5 px-4">
                          <div className="font-bold text-heritage-espresso">{mat.name}</div>
                          <div className="text-[10px] text-heritage-espresso/40 font-mono">{mat.sku || 'No SKU'}</div>
                        </td>
                        <td className="py-3.5 px-4 text-heritage-espresso/70 font-medium">{mat.category || 'General'}</td>
                        <td className="py-3.5 px-4 text-right font-black text-heritage-espresso">
                          {Number(mat.current_stock || 0).toFixed(3)} {mat.storage_unit || mat.base_unit}
                        </td>
                        <td className="py-3.5 px-4 text-right text-heritage-espresso/60 font-medium">
                          {Number(mat.reorder_level || 0).toFixed(3)} {mat.storage_unit || mat.base_unit}
                        </td>
                        <td className="py-3.5 px-4 text-right font-bold text-heritage-espresso">
                          ₹{Number(mat.current_cost || 0).toFixed(2)} / {mat.base_unit}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          {isLow ? (
                            <span className="px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wider bg-amber-100 text-amber-800 border border-amber-200">
                              Low Stock
                            </span>
                          ) : (
                            <span className="px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wider bg-emerald-100 text-emerald-800 border border-emerald-200">
                              Optimal
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="flex items-center justify-end gap-2">
                            <button
                              onClick={() => {
                                setSelectedMaterial(mat);
                                setAdjustForm({ quantity: '', unit: mat.base_unit, reason: 'Manual Adjustment' });
                                setShowAdjustModal(true);
                              }}
                              className="px-2.5 py-1 bg-heritage-stone text-heritage-espresso text-[11px] font-bold rounded-lg hover:bg-heritage-gold/20 transition-all"
                            >
                              Adjust
                            </button>
                            <button
                              onClick={() => {
                                setSelectedMaterial(mat);
                                setWastageForm({ quantity: '', unit: mat.base_unit, reason: 'Spoilage', notes: '' });
                                setShowWastageModal(true);
                              }}
                              className="px-2.5 py-1 bg-red-50 text-red-700 text-[11px] font-bold rounded-lg hover:bg-red-100 transition-all flex items-center gap-1"
                            >
                              <Trash2 size={12} />
                              Wastage
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* BATCHES TAB */}
      {activeTab === 'batches' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">Batch #</th>
                  <th className="py-3.5 px-4 font-black">Material</th>
                  <th className="py-3.5 px-4 font-black text-right">Remaining / Received</th>
                  <th className="py-3.5 px-4 font-black text-right">Unit Cost</th>
                  <th className="py-3.5 px-4 font-black">Received Date</th>
                  <th className="py-3.5 px-4 font-black">Expiry Date</th>
                  <th className="py-3.5 px-4 font-black text-center">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {filteredBatches.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No stock batches available. Post a Goods Receipt (GRN) to populate batch queues.
                    </td>
                  </tr>
                ) : (
                  filteredBatches.map((b) => (
                    <tr key={b.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3.5 px-4 font-mono font-bold text-heritage-espresso">{b.batch_number}</td>
                      <td className="py-3.5 px-4 font-bold text-heritage-espresso">
                        {b.raw_material?.name || 'Material'}
                      </td>
                      <td className="py-3.5 px-4 text-right font-black text-heritage-espresso">
                        {Number(b.remaining_quantity || 0).toFixed(3)} / {Number(b.received_quantity || 0).toFixed(3)} {b.unit}
                      </td>
                      <td className="py-3.5 px-4 text-right font-bold text-heritage-espresso">
                        ₹{Number(b.unit_cost || 0).toFixed(2)}
                      </td>
                      <td className="py-3.5 px-4 text-heritage-espresso/60 font-medium">
                        {b.received_at ? new Date(b.received_at).toLocaleDateString('en-IN') : 'N/A'}
                      </td>
                      <td className="py-3.5 px-4 text-heritage-espresso/80 font-bold">
                        {b.expiry_date ? (
                          <span className="text-amber-700">{new Date(b.expiry_date).toLocaleDateString('en-IN')} (FEFO)</span>
                        ) : (
                          <span className="text-heritage-espresso/40">None (FIFO)</span>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                            b.status === 'ACTIVE'
                              ? 'bg-emerald-100 text-emerald-800'
                              : b.status === 'DEPLETED'
                              ? 'bg-gray-100 text-gray-600'
                              : 'bg-red-100 text-red-800'
                          }`}
                        >
                          {b.status}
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

      {/* VALUATION BREAKDOWN */}
      {activeTab === 'valuation' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="p-4 border-b border-heritage-espresso/10 flex items-center justify-between">
            <span className="text-xs font-black uppercase tracking-wider text-heritage-espresso/70">
              Per-Material Valuation (Active Batches)
            </span>
            <span className="text-sm font-black text-heritage-espresso">
              Grand Total: ₹{Number(valuation.total_valuation || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">Material</th>
                  <th className="py-3.5 px-4 font-black text-right">Available Stock</th>
                  <th className="py-3.5 px-4 font-black text-right">Active Batches</th>
                  <th className="py-3.5 px-4 font-black text-right">Total Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {(valuation.materials || []).length === 0 ? (
                  <tr>
                    <td colSpan={4} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No active stock valuation available.
                    </td>
                  </tr>
                ) : (
                  (valuation.materials || []).map((vm) => (
                    <tr key={vm.raw_material_id} className="hover:bg-heritage-stone/20">
                      <td className="py-3.5 px-4 font-bold text-heritage-espresso">{vm.raw_material_name}</td>
                      <td className="py-3.5 px-4 text-right font-black">
                        {Number(vm.total_stock || 0).toFixed(3)} {vm.unit}
                      </td>
                      <td className="py-3.5 px-4 text-right text-heritage-espresso/60 font-medium">{vm.active_batches_count}</td>
                      <td className="py-3.5 px-4 text-right font-black text-heritage-espresso">
                        ₹{Number(vm.total_valuation || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TRANSACTIONS AUDIT LEDGER */}
      {activeTab === 'transactions' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">Date & Time</th>
                  <th className="py-3.5 px-4 font-black">Type</th>
                  <th className="py-3.5 px-4 font-black">Material</th>
                  <th className="py-3.5 px-4 font-black text-right">Quantity</th>
                  <th className="py-3.5 px-4 font-black text-right">Cost</th>
                  <th className="py-3.5 px-4 font-black">Ref / Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {transactions.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No stock ledger transactions recorded yet.
                    </td>
                  </tr>
                ) : (
                  transactions.map((tx) => (
                    <tr key={tx.id} className="hover:bg-heritage-stone/20">
                      <td className="py-3 px-4 text-heritage-espresso/60 font-medium">
                        {tx.created_at ? new Date(tx.created_at).toLocaleString('en-IN') : 'N/A'}
                      </td>
                      <td className="py-3 px-4 font-black">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[9px] uppercase tracking-wider ${
                            tx.transaction_type === 'RECEIPT'
                              ? 'bg-emerald-100 text-emerald-800'
                              : tx.transaction_type === 'CONSUMPTION'
                              ? 'bg-blue-100 text-blue-800'
                              : tx.transaction_type === 'WASTAGE'
                              ? 'bg-red-100 text-red-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {tx.transaction_type}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-bold text-heritage-espresso">{tx.raw_material?.name || 'Material'}</td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-heritage-espresso">
                        {Number(tx.quantity || 0) > 0 ? `+${Number(tx.quantity).toFixed(3)}` : Number(tx.quantity).toFixed(3)} {tx.unit}
                      </td>
                      <td className="py-3 px-4 text-right font-bold text-heritage-espresso">
                        ₹{Number(tx.total_cost || 0).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-heritage-espresso/70 font-medium text-[11px]">
                        {tx.notes || tx.reference_type || 'Ledger entry'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CREATE MATERIAL MODAL */}
      <AnimatePresence>
        {showAddMaterial && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-lg w-full border border-heritage-espresso/15 shadow-2xl space-y-5"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <h3 className="text-lg font-black text-heritage-espresso tracking-tight">New Raw Material</h3>
                <button onClick={() => setShowAddMaterial(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={20} />
                </button>
              </div>

              <form onSubmit={handleCreateMaterial} className="space-y-4 text-xs">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Material Name *</label>
                    <input
                      required
                      type="text"
                      value={materialForm.name}
                      onChange={(e) => setMaterialForm({ ...materialForm, name: e.target.value })}
                      placeholder="e.g. Basmati Rice"
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">SKU / Code</label>
                    <input
                      type="text"
                      value={materialForm.sku}
                      onChange={(e) => setMaterialForm({ ...materialForm, sku: e.target.value })}
                      placeholder="e.g. RM-RICE-01"
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Category</label>
                    <select
                      value={materialForm.category}
                      onChange={(e) => setMaterialForm({ ...materialForm, category: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    >
                      <option value="Grains">Grains & Rice</option>
                      <option value="Meat">Meat & Poultry</option>
                      <option value="Dairy">Dairy & Milk</option>
                      <option value="Spices">Spices & Seasoning</option>
                      <option value="Oils">Oils & Fats</option>
                      <option value="Vegetables">Produce & Vegetables</option>
                      <option value="Beverages">Beverages & Syrups</option>
                    </select>
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Base Unit</label>
                    <select
                      value={materialForm.base_unit}
                      onChange={(e) =>
                        setMaterialForm({
                          ...materialForm,
                          base_unit: e.target.value,
                          storage_unit: e.target.value,
                          purchase_unit: e.target.value,
                        })
                      }
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    >
                      <option value="kg">kg (Kilogram)</option>
                      <option value="g">g (Gram)</option>
                      <option value="l">l (Liter)</option>
                      <option value="ml">ml (Milliliter)</option>
                      <option value="pcs">pcs (Pieces)</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Latest Cost (₹)</label>
                    <input
                      type="number"
                      step="0.01"
                      value={materialForm.current_cost}
                      onChange={(e) => setMaterialForm({ ...materialForm, current_cost: e.target.value })}
                      placeholder="0.00"
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Reorder Level</label>
                    <input
                      type="number"
                      step="0.001"
                      value={materialForm.reorder_level}
                      onChange={(e) => setMaterialForm({ ...materialForm, reorder_level: e.target.value })}
                      placeholder="0.000"
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Par Level</label>
                    <input
                      type="number"
                      step="0.001"
                      value={materialForm.par_level}
                      onChange={(e) => setMaterialForm({ ...materialForm, par_level: e.target.value })}
                      placeholder="0.000"
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    />
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowAddMaterial(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold hover:bg-heritage-stone/40"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-heritage-espresso text-white rounded-xl font-black uppercase tracking-wider hover:bg-heritage-espresso/90"
                  >
                    Save Material
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* ADJUSTMENT MODAL */}
      <AnimatePresence>
        {showAdjustModal && selectedMaterial && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-md w-full border border-heritage-espresso/15 shadow-2xl space-y-4 text-xs"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <div>
                  <h3 className="text-base font-black text-heritage-espresso">Adjust Stock</h3>
                  <p className="text-[11px] text-heritage-espresso/60">{selectedMaterial.name}</p>
                </div>
                <button onClick={() => setShowAdjustModal(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={18} />
                </button>
              </div>

              <form onSubmit={handleAdjustStock} className="space-y-3">
                <div>
                  <label className="font-bold text-heritage-espresso/70">Adjustment Quantity (+ or -) *</label>
                  <input
                    required
                    type="number"
                    step="0.001"
                    value={adjustForm.quantity}
                    onChange={(e) => setAdjustForm({ ...adjustForm, quantity: e.target.value })}
                    placeholder="e.g. 2.500 or -1.000"
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                  />
                  <span className="text-[10px] text-heritage-espresso/40">Use negative value to deduct stock.</span>
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso/70">Reason</label>
                  <input
                    type="text"
                    value={adjustForm.reason}
                    onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })}
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-3">
                  <button
                    type="button"
                    onClick={() => setShowAdjustModal(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-heritage-espresso text-white rounded-xl font-black uppercase tracking-wider"
                  >
                    Post Adjustment
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* WASTAGE MODAL */}
      <AnimatePresence>
        {showWastageModal && selectedMaterial && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-md w-full border border-heritage-espresso/15 shadow-2xl space-y-4 text-xs"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <div>
                  <h3 className="text-base font-black text-heritage-espresso text-red-800">Record Wastage</h3>
                  <p className="text-[11px] text-heritage-espresso/60">{selectedMaterial.name}</p>
                </div>
                <button onClick={() => setShowWastageModal(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={18} />
                </button>
              </div>

              <form onSubmit={handleRecordWastage} className="space-y-3">
                <div>
                  <label className="font-bold text-heritage-espresso/70">Wastage Quantity *</label>
                  <input
                    required
                    type="number"
                    step="0.001"
                    min="0.001"
                    value={wastageForm.quantity}
                    onChange={(e) => setWastageForm({ ...wastageForm, quantity: e.target.value })}
                    placeholder="e.g. 1.250"
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                  />
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso/70">Reason</label>
                  <select
                    value={wastageForm.reason}
                    onChange={(e) => setWastageForm({ ...wastageForm, reason: e.target.value })}
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                  >
                    <option value="Spoilage">Spoilage / Expired</option>
                    <option value="Kitchen Preparation Waste">Kitchen Preparation Waste</option>
                    <option value="Spill / Dropped">Spill / Dropped</option>
                    <option value="Quality Rejection">Quality Rejection</option>
                  </select>
                </div>

                <div>
                  <label className="font-bold text-heritage-espresso/70">Notes</label>
                  <textarea
                    rows={2}
                    value={wastageForm.notes}
                    onChange={(e) => setWastageForm({ ...wastageForm, notes: e.target.value })}
                    placeholder="Additional details..."
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                  />
                </div>

                <div className="flex justify-end gap-2 pt-3">
                  <button
                    type="button"
                    onClick={() => setShowWastageModal(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-red-700 text-white rounded-xl font-black uppercase tracking-wider hover:bg-red-800"
                  >
                    Record Wastage
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
