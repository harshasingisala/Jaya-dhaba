import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRightLeft,
  CheckCircle2,
  Clock,
  ExternalLink,
  Layers,
  LayoutGrid,
  Loader2,
  Merge,
  Plus,
  QrCode,
  RefreshCw,
  Search,
  Sparkles,
  Split,
  User,
  Utensils,
  X,
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';
import { playTapSound } from '../../../utils/adminAudio';
import QRTableManager from './QRTableManager';

const STATUS_CONFIG = {
  AVAILABLE: {
    label: 'Available',
    badge: 'bg-emerald-50 text-emerald-700 border-emerald-200 font-bold',
    card: 'border-emerald-500/30 bg-white hover:border-emerald-500 hover:shadow-xl hover:shadow-emerald-900/5',
    dot: 'bg-emerald-500',
  },
  OCCUPIED: {
    label: 'Occupied',
    badge: 'bg-amber-100 text-amber-800 border-amber-300 font-bold',
    card: 'border-amber-500/40 bg-amber-50/40 hover:border-amber-500 hover:shadow-xl hover:shadow-amber-900/5',
    dot: 'bg-amber-500 animate-pulse',
  },
  BILLED: {
    label: 'Billed',
    badge: 'bg-indigo-100 text-indigo-800 border-indigo-300 font-bold',
    card: 'border-indigo-500/40 bg-indigo-50/40 hover:border-indigo-500 hover:shadow-xl',
    dot: 'bg-indigo-500',
  },
  RESERVED: {
    label: 'Reserved',
    badge: 'bg-sky-100 text-sky-800 border-sky-300 font-bold',
    card: 'border-sky-500/30 bg-sky-50/30 hover:border-sky-500 hover:shadow-xl',
    dot: 'bg-sky-500',
  },
  CLEANING: {
    label: 'Cleaning',
    badge: 'bg-orange-100 text-orange-800 border-orange-300 font-bold',
    card: 'border-orange-500/30 bg-orange-50/30 opacity-90',
    dot: 'bg-orange-500',
  },
  BLOCKED: {
    label: 'Blocked',
    badge: 'bg-rose-100 text-rose-800 border-rose-300 font-bold',
    card: 'border-rose-500/20 bg-rose-50/20 opacity-60',
    dot: 'bg-rose-500',
  },
};

export default function FloorLayoutView() {
  const navigate = useNavigate();
  const { show: toast } = useToast();

  const [viewTab, setViewTab] = useState('floor'); // 'floor' | 'qr'
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [layoutData, setLayoutData] = useState({ floors: [], sections: [], tables: [], metrics: {} });
  
  const [selectedSectionId, setSelectedSectionId] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedTable, setSelectedTable] = useState(null);

  // Modals
  const [transferModalOpen, setTransferModalOpen] = useState(false);
  const [targetTableId, setTargetTableId] = useState('');
  const [transferReason, setTransferReason] = useState('');
  const [transferSubmitting, setTransferSubmitting] = useState(false);

  const [mergeModalOpen, setMergeModalOpen] = useState(false);
  const [secondaryTableIds, setSecondaryTableIds] = useState([]);
  const [mergeSubmitting, setMergeSubmitting] = useState(false);

  // Status Change Modal
  const [statusModalOpen, setStatusModalOpen] = useState(false);
  const [newStatusValue, setNewStatusValue] = useState('AVAILABLE');
  const [statusSubmitting, setStatusSubmitting] = useState(false);

  const fetchLayout = useCallback(async (isSilent = false) => {
    if (!isSilent) setLoading(true);
    else setRefreshing(true);
    try {
      const res = await api.get('/api/tables/layout');
      if (res.data?.success) {
        setLayoutData({
          floors: res.data.floors || [],
          sections: res.data.sections || [],
          tables: res.data.tables || [],
          metrics: res.data.metrics || {},
        });
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to load restaurant floor layout', 'error');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [toast]);

  useEffect(() => {
    fetchLayout();
  }, [fetchLayout]);

  // Realtime updates
  useEffect(() => {
    const handleRtEvent = () => fetchLayout(true);
    window.addEventListener('rt:orders', handleRtEvent);
    window.addEventListener('rt:tables', handleRtEvent);
    return () => {
      window.removeEventListener('rt:orders', handleRtEvent);
      window.removeEventListener('rt:tables', handleRtEvent);
    };
  }, [fetchLayout]);

  // Sync selected table if layout refreshed
  useEffect(() => {
    if (selectedTable) {
      const updated = layoutData.tables.find((t) => t.id === selectedTable.id);
      if (updated) setSelectedTable(updated);
    }
  }, [layoutData.tables]);

  // Filtered tables
  const filteredTables = useMemo(() => {
    return layoutData.tables.filter((table) => {
      if (selectedSectionId !== 'all' && table.section_id !== selectedSectionId) {
        return false;
      }
      if (statusFilter !== 'all' && (table.status || 'AVAILABLE').toUpperCase() !== statusFilter) {
        return false;
      }
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        const matchLabel = String(table.label || '').toLowerCase().includes(query);
        const matchOrder = String(table.active_order?.order_number || '').includes(query);
        const matchWaiter = String(table.active_order?.waiter_name || '').toLowerCase().includes(query);
        if (!matchLabel && !matchOrder && !matchWaiter) return false;
      }
      return true;
    });
  }, [layoutData.tables, selectedSectionId, statusFilter, searchQuery]);

  // Handle Transfer
  const handleTransfer = async () => {
    if (!selectedTable || !targetTableId) return;
    setTransferSubmitting(true);
    try {
      const res = await api.post(`/api/tables/${selectedTable.id}/transfer`, {
        target_table_id: targetTableId,
        reason: transferReason || 'Customer requested table transfer',
      });
      if (res.data?.success) {
        toast(res.data.message || 'Table transferred successfully', 'success');
        setTransferModalOpen(false);
        setTargetTableId('');
        setTransferReason('');
        setSelectedTable(null);
        fetchLayout(true);
      }
    } catch (err) {
      if (err.response?.status === 409) {
        toast(`Transfer Conflict: ${err.response.data?.message || 'Target table is already occupied'}`, 'error');
      } else {
        toast(err.response?.data?.message || 'Failed to transfer table', 'error');
      }
    } finally {
      setTransferSubmitting(false);
    }
  };

  // Handle Merge
  const handleMerge = async () => {
    if (!selectedTable || secondaryTableIds.length === 0) return;
    setMergeSubmitting(true);
    try {
      const res = await api.post('/api/tables/merge', {
        primary_table_id: selectedTable.id,
        secondary_table_ids: secondaryTableIds,
        reason: 'Combined dining party',
      });
      if (res.data?.success) {
        toast(res.data.message || 'Tables merged successfully', 'success');
        setMergeModalOpen(false);
        setSecondaryTableIds([]);
        fetchLayout(true);
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to merge tables', 'error');
    } finally {
      setMergeSubmitting(false);
    }
  };

  // Handle Unmerge
  const handleUnmerge = async (tableId) => {
    try {
      const res = await api.post(`/api/tables/${tableId}/unmerge`);
      if (res.data?.success) {
        toast('Table unmerged successfully', 'success');
        fetchLayout(true);
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to unmerge table', 'error');
    }
  };

  // Handle Status Update
  const handleStatusChange = async (newStatus) => {
    if (!selectedTable) return;
    setStatusSubmitting(true);
    try {
      const res = await api.patch(`/api/tables/${selectedTable.id}/status`, {
        status: newStatus,
      });
      if (res.data?.success) {
        toast(`Table ${selectedTable.label} status changed to ${newStatus}`, 'success');
        const updatedTable = res.data.table || res.data.data || { ...selectedTable, status: newStatus };
        setSelectedTable(updatedTable);
        setLayoutData((prev) => ({
          ...prev,
          tables: (prev.tables || []).map((t) => (t.id === selectedTable.id ? { ...t, ...updatedTable, status: newStatus } : t)),
        }));
        setStatusModalOpen(false);
        fetchLayout(true);
      }
    } catch (err) {
      toast(err.response?.data?.message || 'Failed to update table status', 'error');
    } finally {
      setStatusSubmitting(false);
    }
  };

  // Open POS attached to this table
  const handleOpenPOS = (table) => {
    navigate(`/admin/pos?table_id=${table.id}`);
  };

  if (viewTab === 'qr') {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-4">
          <div>
            <h1 className="text-2xl font-black tracking-tight text-slate-900 dark:text-white">Table Management</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">Manage QR tokens, print table cards, and batch operations.</p>
          </div>
          <button
            onClick={() => setViewTab('floor')}
            className="flex items-center gap-2 px-4 py-2 text-xs font-black uppercase tracking-wider rounded-xl bg-amber-500 text-slate-950 hover:bg-amber-400 transition-colors shadow-sm"
          >
            <LayoutGrid size={15} />
            Visual Floor Map
          </button>
        </div>
        <QRTableManager />
      </div>
    );
  }

  const metrics = layoutData.metrics || {};
  const occupancyRate = metrics.total > 0 ? Math.round(((metrics.occupied || 0) / metrics.total) * 100) : 0;

  return (
    <div className="space-y-8 pb-20">
      {/* Top Header & View Switcher */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-heritage-espresso/10 pb-6">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-serif italic text-heritage-espresso">Floor & Table Operating System</h1>
            <span className="px-3 py-1 text-[9px] font-black uppercase tracking-[0.2em] rounded-full bg-heritage-gold/10 text-heritage-gold border border-heritage-gold/20">
              Live Floor
            </span>
          </div>
          <p className="text-[10px] font-black uppercase tracking-[0.3em] text-heritage-espresso/40 mt-1">
            Realtime dining room management, live order tracking, and table coordination.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => fetchLayout(true)}
            disabled={refreshing}
            className="flex items-center gap-2 px-4 py-2.5 text-xs font-bold rounded-2xl bg-white border border-heritage-espresso/10 text-heritage-espresso hover:bg-heritage-stone/40 transition-all shadow-sm"
            title="Refresh floor state"
          >
            <RefreshCw size={14} className={refreshing ? 'animate-spin' : ''} />
            Refresh
          </button>

          <button
            onClick={() => setViewTab('qr')}
            className="flex items-center gap-2 px-4 py-2.5 text-xs font-bold rounded-2xl bg-white border border-heritage-espresso/10 text-heritage-espresso hover:bg-heritage-stone/40 transition-all shadow-sm"
          >
            <QrCode size={15} />
            QR Generator & Codes
          </button>

          <button
            onClick={() => navigate('/admin/pos')}
            className="flex items-center gap-2 px-5 py-2.5 text-[10px] font-black uppercase tracking-widest rounded-2xl bg-heritage-terracotta text-white hover:bg-heritage-espresso transition-all shadow-lg"
          >
            <Sparkles size={15} />
            Fast Counter POS
          </button>
        </div>
      </div>

      {/* Metrics Ribbon */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        <div className="p-5 rounded-[2rem] bg-white border border-heritage-espresso/5 shadow-[0_10px_30px_rgba(74,55,40,0.04)]">
          <p className="text-[9px] font-black uppercase tracking-widest text-heritage-espresso/40">Total Tables</p>
          <p className="text-2xl font-serif italic text-heritage-espresso mt-1">{metrics.total || 0}</p>
        </div>
        <div className="p-5 rounded-[2rem] bg-amber-50/60 border border-amber-300 shadow-sm">
          <p className="text-[9px] font-black uppercase tracking-widest text-amber-800">Occupied ({occupancyRate}%)</p>
          <p className="text-2xl font-serif italic text-amber-900 mt-1">{metrics.occupied || 0}</p>
        </div>
        <div className="p-5 rounded-[2rem] bg-emerald-50/60 border border-emerald-300 shadow-sm">
          <p className="text-[9px] font-black uppercase tracking-widest text-emerald-800">Available</p>
          <p className="text-2xl font-serif italic text-emerald-900 mt-1">{metrics.available || 0}</p>
        </div>
        <div className="p-5 rounded-[2rem] bg-sky-50/60 border border-sky-300 shadow-sm">
          <p className="text-[9px] font-black uppercase tracking-widest text-sky-800">Reserved</p>
          <p className="text-2xl font-serif italic text-sky-900 mt-1">{metrics.reserved || 0}</p>
        </div>
        <div className="p-5 rounded-[2rem] bg-orange-50/60 border border-orange-300 shadow-sm">
          <p className="text-[9px] font-black uppercase tracking-widest text-orange-800">Cleaning</p>
          <p className="text-2xl font-serif italic text-orange-900 mt-1">{metrics.cleaning || 0}</p>
        </div>
        <div className="p-5 rounded-[2rem] bg-indigo-50/60 border border-indigo-300 shadow-sm">
          <p className="text-[9px] font-black uppercase tracking-widest text-indigo-800">Floor Running Total</p>
          <p className="text-2xl font-serif italic text-indigo-900 mt-1">₹{Number(metrics.active_revenue || 0).toLocaleString('en-IN')}</p>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4 bg-white p-5 rounded-[2.5rem] border border-heritage-espresso/5 shadow-[0_20px_40px_rgba(74,55,40,0.04)]">
        {/* Section Tabs */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setSelectedSectionId('all')}
            className={`px-4 py-2 text-[10px] font-black uppercase tracking-widest rounded-full transition-all ${
              selectedSectionId === 'all'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'bg-heritage-stone/40 text-heritage-espresso/70 hover:bg-white hover:text-heritage-espresso border border-heritage-espresso/5'
            }`}
          >
            All Sections
          </button>
          {layoutData.sections.map((sec) => (
            <button
              key={sec.id}
              onClick={() => setSelectedSectionId(sec.id)}
              className={`px-4 py-2 text-[10px] font-black uppercase tracking-widest rounded-full transition-all ${
                selectedSectionId === sec.id
                  ? 'bg-heritage-espresso text-white shadow-md'
                  : 'bg-heritage-stone/40 text-heritage-espresso/70 hover:bg-white hover:text-heritage-espresso border border-heritage-espresso/5'
              }`}
            >
              {sec.name}
            </button>
          ))}
        </div>

        {/* Status Filters & Search */}
        <div className="flex flex-wrap items-center gap-3 w-full lg:w-auto">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2 text-xs font-bold rounded-2xl border border-heritage-espresso/10 bg-white text-heritage-espresso outline-none focus:border-heritage-gold"
          >
            <option value="all">All Statuses</option>
            <option value="AVAILABLE">Available</option>
            <option value="OCCUPIED">Occupied</option>
            <option value="RESERVED">Reserved</option>
            <option value="BILLED">Billed</option>
            <option value="CLEANING">Cleaning</option>
            <option value="BLOCKED">Blocked</option>
          </select>

          <div className="relative flex-1 sm:w-60">
            <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-heritage-espresso/40" />
            <input
              type="text"
              placeholder="Search table, order, waiter..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 text-xs font-bold rounded-2xl border border-heritage-espresso/10 bg-white text-heritage-espresso placeholder:text-heritage-espresso/30 outline-none focus:border-heritage-gold"
            />
          </div>
        </div>
      </div>

      {/* Main Floor Layout Grid + Selected Table Drawer */}
      <div className="relative flex items-start gap-6">
        {/* Tables Floor Grid */}
        <div className="flex-1 min-w-0">
          {loading ? (
            <div className="flex items-center justify-center py-24 text-slate-400">
              <Loader2 className="animate-spin mr-2" size={24} />
              Loading floor map...
            </div>
          ) : filteredTables.length === 0 ? (
            <div className="text-center py-24 border border-dashed border-slate-200 dark:border-slate-800 rounded-2xl">
              <Utensils className="mx-auto text-slate-400 mb-2 opacity-40" size={36} />
              <p className="text-sm font-bold text-slate-600 dark:text-slate-400">No tables matching criteria</p>
              <p className="text-xs text-slate-400 mt-1">Try resetting the section or status filter.</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6 gap-3.5">
              {filteredTables.map((table) => {
                const rawStatus = (table.status || 'AVAILABLE').toUpperCase();
                const statusMeta = STATUS_CONFIG[rawStatus] || STATUS_CONFIG.AVAILABLE;
                const isSelected = selectedTable?.id === table.id;
                const order = table.active_order;
                const isMergedSecondary = Boolean(table.merged_into_table_id);

                const elapsedMins = order?.elapsed_minutes ?? (table.occupied_at ? Math.max(1, Math.floor((Date.now() - new Date(table.occupied_at).getTime()) / 60000)) : 0);
                const timerTone = elapsedMins > 60
                  ? 'bg-rose-100 text-rose-900 border-rose-300 animate-pulse'
                  : elapsedMins > 30
                  ? 'bg-amber-100 text-amber-900 border-amber-300'
                  : 'bg-emerald-100 text-emerald-900 border-emerald-300';

                return (
                  <div
                    key={table.id}
                    onClick={() => {
                      playTapSound();
                      setSelectedTable(table);
                    }}
                    className={`relative cursor-pointer rounded-[2rem] p-5 border transition-all duration-300 select-none ${
                      statusMeta.card
                    } ${isSelected ? 'ring-2 ring-heritage-gold shadow-2xl scale-[1.02]' : 'shadow-[0_10px_30px_rgba(74,55,40,0.03)]'}`}
                  >
                    {/* Header: Table Number & Status Badge */}
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className={`w-2.5 h-2.5 rounded-full ${statusMeta.dot}`} />
                        <span className="font-serif italic text-lg font-bold text-heritage-espresso">
                          {table.label || `T${table.table_number}`}
                        </span>
                      </div>
                      <span className={`text-[9px] font-black uppercase px-2.5 py-0.5 rounded-full border ${statusMeta.badge}`}>
                        {statusMeta.label}
                      </span>
                    </div>

                    {/* Capacity & Merged Indicator */}
                    <div className="mt-3 flex items-center justify-between text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">
                      <span>{table.capacity} Seats</span>
                      {isMergedSecondary && (
                        <span className="flex items-center gap-1 text-[10px] font-bold text-heritage-gold">
                          <Merge size={10} /> Merged
                        </span>
                      )}
                    </div>

                    {/* Active Order Details */}
                    {order ? (
                      <div className="mt-4 pt-3 border-t border-heritage-espresso/10 space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-serif italic text-heritage-espresso">
                            ₹{Number(order.total || 0).toLocaleString('en-IN')}
                          </span>
                          <span className="text-[9px] font-black uppercase tracking-widest text-heritage-espresso/40">
                            #{order.order_number}
                          </span>
                        </div>

                        <div className="flex items-center justify-between text-[10px] text-heritage-espresso/60 pt-1">
                          <span className="flex items-center gap-1 truncate max-w-[90px]" title={order.waiter_name}>
                            <User size={10} />
                            {order.waiter_name || 'Staff'}
                          </span>
                          <span className={`flex items-center gap-1 font-mono text-[9px] px-2 py-0.5 rounded-full border ${timerTone}`}>
                            <Clock size={10} />
                            {elapsedMins}m
                          </span>
                        </div>
                      </div>
                    ) : (
                      <div className="mt-4 pt-3 border-t border-heritage-espresso/5 text-[10px] font-black uppercase tracking-widest text-heritage-espresso/30 italic">
                        {rawStatus === 'CLEANING' ? 'Awaiting staff wipe' : 'Ready for guests'}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Selected Table Drawer / Inspector */}
        {selectedTable && (
          <aside className="w-80 sm:w-96 shrink-0 bg-white rounded-[2.5rem] border border-heritage-espresso/10 shadow-[0_40px_80px_rgba(74,55,40,0.12)] p-6 sticky top-6 space-y-6 animate-in slide-in-from-right-4 duration-300">
            {/* Drawer Header */}
            <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-4">
              <div>
                <div className="flex items-center gap-3">
                  <h2 className="text-2xl font-serif italic text-heritage-espresso">
                    {selectedTable.label || `Table ${selectedTable.table_number}`}
                  </h2>
                  <span className={`text-[9px] font-black uppercase px-2.5 py-0.5 rounded-full border ${STATUS_CONFIG[selectedTable.status]?.badge || ''}`}>
                    {selectedTable.status}
                  </span>
                </div>
                <p className="text-[10px] font-black uppercase tracking-widest text-heritage-espresso/40 mt-1">Capacity: {selectedTable.capacity} guests</p>
              </div>
              <button
                onClick={() => setSelectedTable(null)}
                className="w-8 h-8 rounded-full bg-heritage-stone/50 grid place-items-center text-heritage-espresso/40 hover:text-heritage-espresso hover:bg-heritage-stone transition-colors"
              >
                <X size={16} />
              </button>
            </div>

            {/* Active Order Card */}
            {selectedTable.active_order ? (
              <div className="space-y-4">
                <div className="p-5 rounded-[2rem] bg-amber-50/80 border border-amber-200 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-black uppercase tracking-widest text-amber-900">
                      Active Order #{selectedTable.active_order.order_number}
                    </span>
                    <span className="text-lg font-serif italic text-amber-950">
                      ₹{Number(selectedTable.active_order.total || 0).toLocaleString('en-IN')}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs text-amber-900/80 pt-2 border-t border-amber-200">
                    <div>
                      <span className="text-[9px] font-black uppercase tracking-widest text-amber-900/50 block">Waiter</span>
                      <span className="font-bold">{selectedTable.active_order.waiter_name || 'Staff'}</span>
                    </div>
                    <div>
                      <span className="text-[9px] font-black uppercase tracking-widest text-amber-900/50 block">Occupied Since</span>
                      <span className="font-bold">{selectedTable.active_order.elapsed_minutes} mins ago</span>
                    </div>
                  </div>
                </div>

                {/* Primary Table Actions */}
                <div className="space-y-3">
                  <button
                    onClick={() => handleOpenPOS(selectedTable)}
                    className="w-full flex items-center justify-center gap-2 py-3 px-5 rounded-full bg-heritage-terracotta text-white font-black text-[10px] uppercase tracking-widest hover:bg-heritage-espresso transition-all shadow-lg"
                  >
                    <Sparkles size={15} />
                    Open Order in FastPOS
                  </button>

                  <div className="grid grid-cols-2 gap-3">
                    <button
                      onClick={() => {
                        setTargetTableId('');
                        setTransferReason('');
                        setTransferModalOpen(true);
                      }}
                      className="flex items-center justify-center gap-2 py-2.5 px-4 rounded-2xl border border-heritage-espresso/10 bg-white text-heritage-espresso font-black text-[10px] uppercase tracking-widest hover:bg-heritage-stone/40 transition-colors"
                    >
                      <ArrowRightLeft size={13} />
                      Transfer
                    </button>

                    <button
                      onClick={() => {
                        setSecondaryTableIds([]);
                        setMergeModalOpen(true);
                      }}
                      className="flex items-center justify-center gap-2 py-2.5 px-4 rounded-2xl border border-heritage-espresso/10 bg-white text-heritage-espresso font-black text-[10px] uppercase tracking-widest hover:bg-heritage-stone/40 transition-colors"
                    >
                      <Merge size={13} />
                      Merge
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="text-center py-8 border border-dashed border-heritage-espresso/15 rounded-[2rem] text-heritage-espresso/40 space-y-1">
                  <p className="text-xs font-serif italic text-heritage-espresso/70">Table is currently {selectedTable.status?.toLowerCase()}</p>
                  <p className="text-[10px] font-black uppercase tracking-widest">Ready to seat guests or take orders.</p>
                </div>

                <button
                  onClick={() => handleOpenPOS(selectedTable)}
                  className="w-full flex items-center justify-center gap-2 py-3.5 px-5 rounded-full bg-heritage-gold text-white font-black text-[10px] uppercase tracking-widest hover:bg-heritage-espresso transition-all shadow-lg"
                >
                  <Plus size={15} />
                  Open New Order
                </button>
              </div>
            )}

            {/* Quick Status Toggles */}
            <div className="pt-4 border-t border-heritage-espresso/10 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-[9px] font-black uppercase tracking-widest text-heritage-espresso/40 block">
                  Quick State Control
                </span>
                {statusSubmitting && <Loader2 size={12} className="animate-spin text-heritage-gold" />}
              </div>
              <div className="grid grid-cols-3 gap-2">
                <button
                  disabled={statusSubmitting}
                  onClick={() => handleStatusChange('AVAILABLE')}
                  className={`py-2 text-[10px] font-black uppercase tracking-widest rounded-xl transition-all disabled:opacity-50 ${
                    selectedTable.status === 'AVAILABLE'
                      ? 'bg-emerald-600 text-white shadow-md ring-2 ring-emerald-600/30'
                      : 'bg-emerald-50 text-emerald-800 border border-emerald-200 hover:bg-emerald-100'
                  }`}
                >
                  Available
                </button>
                <button
                  disabled={statusSubmitting}
                  onClick={() => handleStatusChange('CLEANING')}
                  className={`py-2 text-[10px] font-black uppercase tracking-widest rounded-xl transition-all disabled:opacity-50 ${
                    selectedTable.status === 'CLEANING'
                      ? 'bg-amber-600 text-white shadow-md ring-2 ring-amber-600/30'
                      : 'bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100'
                  }`}
                >
                  Cleaning
                </button>
                <button
                  disabled={statusSubmitting}
                  onClick={() => handleStatusChange('RESERVED')}
                  className={`py-2 text-[10px] font-black uppercase tracking-widest rounded-xl transition-all disabled:opacity-50 ${
                    selectedTable.status === 'RESERVED'
                      ? 'bg-sky-600 text-white shadow-md ring-2 ring-sky-600/30'
                      : 'bg-sky-50 text-sky-800 border border-sky-200 hover:bg-sky-100'
                  }`}
                >
                  Reserved
                </button>
              </div>
            </div>

            {/* Merged Party Unmerge */}
            {selectedTable.merged_into_table_id && (
              <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs flex items-center justify-between">
                <span className="font-bold text-amber-900">Merged into another table</span>
                <button
                  onClick={() => handleUnmerge(selectedTable.id)}
                  className="px-3 py-1.5 rounded-full bg-heritage-gold text-white font-black text-[9px] uppercase tracking-widest"
                >
                  Unmerge
                </button>
              </div>
            )}
          </aside>
        )}
      </div>

      {/* Table Transfer Modal */}
      {transferModalOpen && selectedTable && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-heritage-espresso/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md bg-white rounded-[2.5rem] p-6 border border-heritage-espresso/10 shadow-2xl space-y-4 animate-in zoom-in-95">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-serif italic font-bold text-lg text-heritage-espresso">Transfer Order</h3>
                <p className="text-xs text-heritage-espresso/50">Move running order from {selectedTable.label} to an available table.</p>
              </div>
              <button onClick={() => setTransferModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="text-xs font-bold text-heritage-espresso/70 block mb-1">Target Table</label>
                <select
                  value={targetTableId}
                  onChange={(e) => setTargetTableId(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-xs font-bold rounded-2xl border border-heritage-espresso/10 bg-heritage-stone/20 text-heritage-espresso outline-none focus:border-heritage-gold"
                >
                  <option value="">Select target table...</option>
                  {layoutData.tables
                    .filter((t) => t.id !== selectedTable.id && (t.status === 'AVAILABLE' || !t.active_order))
                    .map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.label} ({t.capacity} Seats) - {t.status}
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-bold text-heritage-espresso/70 block mb-1">Reason (Optional)</label>
                <input
                  type="text"
                  placeholder="e.g. VIP guest, AC request..."
                  value={transferReason}
                  onChange={(e) => setTransferReason(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-xs font-bold rounded-2xl border border-heritage-espresso/10 bg-heritage-stone/20 text-heritage-espresso outline-none focus:border-heritage-gold"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setTransferModalOpen(false)}
                className="px-4 py-2 text-xs font-bold text-heritage-espresso/50 hover:text-heritage-espresso"
              >
                Cancel
              </button>
              <button
                onClick={handleTransfer}
                disabled={!targetTableId || transferSubmitting}
                className="px-5 py-2.5 text-xs font-black uppercase tracking-wider rounded-2xl bg-heritage-gold text-white hover:bg-heritage-gold/90 disabled:opacity-50 flex items-center gap-2 shadow-md"
              >
                {transferSubmitting && <Loader2 size={14} className="animate-spin" />}
                Confirm Transfer
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Table Merge Modal */}
      {mergeModalOpen && selectedTable && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-heritage-espresso/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md bg-white rounded-[2.5rem] p-6 border border-heritage-espresso/10 shadow-2xl space-y-4 animate-in zoom-in-95">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-serif italic font-bold text-lg text-heritage-espresso">Merge Tables</h3>
                <p className="text-xs text-heritage-espresso/50">Combine tables into party with {selectedTable.label} as primary.</p>
              </div>
              <button onClick={() => setMergeModalOpen(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                <X size={18} />
              </button>
            </div>

            <div>
              <label className="text-xs font-bold text-heritage-espresso/70 block mb-2">
                Select Secondary Table(s) to Merge
              </label>
              <div className="max-h-56 overflow-y-auto space-y-1.5 border border-heritage-espresso/10 rounded-2xl p-2 bg-heritage-stone/20">
                {layoutData.tables
                  .filter((t) => t.id !== selectedTable.id)
                  .map((t) => {
                    const isChecked = secondaryTableIds.includes(t.id);
                    return (
                      <label
                        key={t.id}
                        className={`flex items-center justify-between p-2.5 rounded-xl border text-xs cursor-pointer transition-colors ${
                          isChecked
                            ? 'bg-heritage-gold/10 border-heritage-gold/40 text-heritage-espresso font-bold'
                            : 'bg-white border-heritage-espresso/5 text-heritage-espresso hover:bg-white/80'
                        }`}
                      >
                        <div className="flex items-center gap-2">
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={(e) => {
                              if (e.target.checked) {
                                setSecondaryTableIds([...secondaryTableIds, t.id]);
                              } else {
                                setSecondaryTableIds(secondaryTableIds.filter((id) => id !== t.id));
                              }
                            }}
                            className="rounded border-heritage-espresso/20 text-heritage-gold focus:ring-0"
                          />
                          <span>{t.label} ({t.capacity} Seats)</span>
                        </div>
                        <span className="text-[10px] font-black uppercase text-heritage-espresso/40">{t.status}</span>
                      </label>
                    );
                  })}
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setMergeModalOpen(false)}
                className="px-4 py-2 text-xs font-bold text-heritage-espresso/50 hover:text-heritage-espresso"
              >
                Cancel
              </button>
              <button
                onClick={handleMerge}
                disabled={secondaryTableIds.length === 0 || mergeSubmitting}
                className="px-5 py-2.5 text-xs font-black uppercase tracking-wider rounded-2xl bg-heritage-terracotta text-white hover:bg-heritage-terracotta/90 disabled:opacity-50 flex items-center gap-2 shadow-md"
              >
                {mergeSubmitting && <Loader2 size={14} className="animate-spin" />}
                Merge Tables
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
