import React, { useState, useMemo, useEffect } from 'react';
import { 
  X, 
  Users, 
  Layers, 
  Percent, 
  Coins, 
  Utensils, 
  CheckCircle2, 
  AlertTriangle, 
  Plus, 
  Trash2, 
  CreditCard, 
  RotateCcw,
  Receipt
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

function formatRupee(amount) {
  return `₹${Number(amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function SplitBillModal({
  order,
  isOpen,
  onClose,
  onOpenPaymentForSplit,
  onOrderUpdated,
}) {
  const { show: toast } = useToast();

  const [activeMode, setActiveMode] = useState('equal'); // equal, item, quantity, percentage, custom, seat
  const [existingSplits, setExistingSplits] = useState([]);
  const [loadingSplits, setLoadingSplits] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Equal Mode State
  const [numPeople, setNumPeople] = useState(2);

  // Item Mode State: { [itemId]: splitIndex }
  const [itemAssignments, setItemAssignments] = useState({});
  const [itemSplitCount, setItemSplitCount] = useState(2);

  // Quantity Mode State: { [itemId]: { [splitIndex]: qty } }
  const [quantityAllocations, setQuantityAllocations] = useState({});
  const [quantitySplitCount, setQuantitySplitCount] = useState(2);

  // Percentage Mode State: [{ label: string, percent: number }]
  const [percentageSplits, setPercentageSplits] = useState([
    { label: 'Person 1', percent: 50 },
    { label: 'Person 2', percent: 50 },
  ]);

  // Custom Amount Mode State: [{ label: string, amount: number }]
  const [customSplits, setCustomSplits] = useState([
    { label: 'Person 1', amount: '' },
    { label: 'Person 2', amount: '' },
  ]);

  // Seat / Person Mode State: { [seatNumber]: [itemIds] }
  const [seatAssignments, setSeatAssignments] = useState({});
  const [seatCount, setSeatCount] = useState(4);

  const billTotal = useMemo(() => {
    return Number(order?.total || 0);
  }, [order]);

  const orderItems = useMemo(() => {
    return order?.items || [];
  }, [order]);

  // Fetch existing committed splits on mount or order change
  useEffect(() => {
    if (isOpen && order?.id) {
      loadSplits();
    }
  }, [isOpen, order?.id]);

  const loadSplits = async () => {
    try {
      setLoadingSplits(true);
      const res = await api.getPosOrderSplits(order.id);
      if (res?.success) {
        setExistingSplits(res.splits || []);
      }
    } catch (err) {
      console.warn('Could not load splits:', err);
    } finally {
      setLoadingSplits(false);
    }
  };

  // Reset custom splits default when billTotal changes
  useEffect(() => {
    if (billTotal > 0 && customSplits.every((s) => !s.amount)) {
      const half = (billTotal / 2).toFixed(2);
      setCustomSplits([
        { label: 'Person 1', amount: String(half) },
        { label: 'Person 2', amount: String((billTotal - Number(half)).toFixed(2)) },
      ]);
    }
  }, [billTotal]);

  // -------------------------------------------------------------
  // ALLOCATION PREVIEWS
  // -------------------------------------------------------------

  // Equal split preview
  const equalPreview = useMemo(() => {
    const n = Math.max(2, numPeople);
    const base = Math.floor((billTotal / n) * 100) / 100;
    const remainder = Math.round((billTotal - base * n) * 100) / 100;
    const splits = [];
    for (let i = 0; i < n; i++) {
      const amt = i === 0 ? Math.round((base + remainder) * 100) / 100 : base;
      splits.push({
        label: `Person ${i + 1}`,
        amount: amt,
      });
    }
    return splits;
  }, [numPeople, billTotal]);

  // Item split preview
  const itemPreview = useMemo(() => {
    const splits = Array.from({ length: itemSplitCount }, (_, i) => ({
      label: `Person ${i + 1}`,
      items: [],
      rawSubtotal: 0,
    }));

    orderItems.forEach((item) => {
      const assignedIdx = itemAssignments[item.id] ?? 0;
      if (splits[assignedIdx]) {
        splits[assignedIdx].items.push(item);
        splits[assignedIdx].rawSubtotal += Number(item.unit_price || 0) * (item.qty || 1);
      }
    });

    const totalRawSubtotal = splits.reduce((acc, s) => acc + s.rawSubtotal, 0);
    const ratio = totalRawSubtotal > 0 ? billTotal / totalRawSubtotal : 0;

    let allocatedTotal = 0;
    const finalized = splits.map((s, idx) => {
      let amt = 0;
      if (idx === splits.length - 1) {
        amt = Math.max(0, Math.round((billTotal - allocatedTotal) * 100) / 100);
      } else {
        amt = Math.round(s.rawSubtotal * ratio * 100) / 100;
        allocatedTotal += amt;
      }
      return {
        ...s,
        allocatedAmount: amt,
      };
    });

    return finalized;
  }, [orderItems, itemAssignments, itemSplitCount, billTotal]);

  // Quantity split preview
  const quantityPreview = useMemo(() => {
    const splits = Array.from({ length: quantitySplitCount }, (_, i) => ({
      label: `Person ${i + 1}`,
      items: [],
      rawSubtotal: 0,
    }));

    orderItems.forEach((item) => {
      const allocs = quantityAllocations[item.id] || {};
      splits.forEach((s, sIdx) => {
        const q = Number(allocs[sIdx] || 0);
        if (q > 0) {
          s.items.push({ ...item, qty: q });
          s.rawSubtotal += Number(item.unit_price || 0) * q;
        }
      });
    });

    const totalRawSubtotal = splits.reduce((acc, s) => acc + s.rawSubtotal, 0);
    const ratio = totalRawSubtotal > 0 ? billTotal / totalRawSubtotal : 0;

    let allocatedTotal = 0;
    return splits.map((s, idx) => {
      let amt = 0;
      if (idx === splits.length - 1) {
        amt = Math.max(0, Math.round((billTotal - allocatedTotal) * 100) / 100);
      } else {
        amt = Math.round(s.rawSubtotal * ratio * 100) / 100;
        allocatedTotal += amt;
      }
      return { ...s, allocatedAmount: amt };
    });
  }, [orderItems, quantityAllocations, quantitySplitCount, billTotal]);

  // Percentage split preview
  const percentageTotal = useMemo(() => {
    return percentageSplits.reduce((acc, s) => acc + (Number(s.percent) || 0), 0);
  }, [percentageSplits]);

  const percentagePreview = useMemo(() => {
    let allocatedTotal = 0;
    return percentageSplits.map((s, idx) => {
      let amt = 0;
      if (idx === percentageSplits.length - 1 && Math.abs(percentageTotal - 100) < 0.01) {
        amt = Math.max(0, Math.round((billTotal - allocatedTotal) * 100) / 100);
      } else {
        amt = Math.round((billTotal * (Number(s.percent) || 0)) / 100 * 100) / 100;
        allocatedTotal += amt;
      }
      return { ...s, allocatedAmount: amt };
    });
  }, [percentageSplits, percentageTotal, billTotal]);

  // Custom split preview
  const customTotal = useMemo(() => {
    return customSplits.reduce((acc, s) => acc + (Number(s.amount) || 0), 0);
  }, [customSplits]);

  // Seat preview
  const seatPreview = useMemo(() => {
    const seats = Array.from({ length: seatCount }, (_, i) => ({
      seatNumber: i + 1,
      label: `Seat ${i + 1}`,
      items: [],
      rawSubtotal: 0,
    }));

    orderItems.forEach((item) => {
      const assignedSeat = seatAssignments[item.id];
      if (assignedSeat && seats[assignedSeat - 1]) {
        seats[assignedSeat - 1].items.push(item);
        seats[assignedSeat - 1].rawSubtotal += Number(item.unit_price || 0) * (item.qty || 1);
      }
    });

    const totalRawSubtotal = seats.reduce((acc, s) => acc + s.rawSubtotal, 0);
    const ratio = totalRawSubtotal > 0 ? billTotal / totalRawSubtotal : 0;

    let allocatedTotal = 0;
    return seats.map((s, idx) => {
      let amt = 0;
      if (idx === seats.length - 1) {
        amt = Math.max(0, Math.round((billTotal - allocatedTotal) * 100) / 100);
      } else {
        amt = Math.round(s.rawSubtotal * ratio * 100) / 100;
        allocatedTotal += amt;
      }
      return { ...s, allocatedAmount: amt };
    });
  }, [seatCount, seatAssignments, orderItems, billTotal]);

  // Determine current active mode total allocated and validity
  const currentAllocation = useMemo(() => {
    if (activeMode === 'equal') {
      const total = equalPreview.reduce((acc, s) => acc + s.amount, 0);
      return { total, valid: Math.abs(total - billTotal) < 0.01 };
    }
    if (activeMode === 'item') {
      const total = itemPreview.reduce((acc, s) => acc + s.allocatedAmount, 0);
      const allAssigned = orderItems.every((item) => itemAssignments[item.id] !== undefined);
      return { total, valid: allAssigned && Math.abs(total - billTotal) < 0.01 };
    }
    if (activeMode === 'quantity') {
      const total = quantityPreview.reduce((acc, s) => acc + s.allocatedAmount, 0);
      const allFullyAllocated = orderItems.every((item) => {
        const allocs = quantityAllocations[item.id] || {};
        const sumQ = Object.values(allocs).reduce((acc, q) => acc + (Number(q) || 0), 0);
        return sumQ === item.qty;
      });
      return { total, valid: allFullyAllocated && Math.abs(total - billTotal) < 0.01 };
    }
    if (activeMode === 'percentage') {
      const total = percentagePreview.reduce((acc, s) => acc + s.allocatedAmount, 0);
      return { total, valid: Math.abs(percentageTotal - 100) < 0.01 };
    }
    if (activeMode === 'custom') {
      return { total: customTotal, valid: Math.abs(customTotal - billTotal) < 0.01 };
    }
    if (activeMode === 'seat') {
      const total = seatPreview.reduce((acc, s) => acc + s.allocatedAmount, 0);
      return { total, valid: Math.abs(total - billTotal) < 0.01 };
    }
    return { total: 0, valid: false };
  }, [
    activeMode, 
    equalPreview, 
    itemPreview, 
    quantityPreview, 
    percentagePreview, 
    percentageTotal, 
    customTotal, 
    seatPreview, 
    billTotal, 
    orderItems, 
    itemAssignments, 
    quantityAllocations
  ]);

  // -------------------------------------------------------------
  // SUBMIT SPLITS TO SERVER
  // -------------------------------------------------------------
  const handleCommitSplits = async () => {
    if (!currentAllocation.valid) {
      toast('Cannot commit: Allocation total does not match bill exactly', 'error');
      return;
    }

    try {
      setIsSubmitting(true);
      let payload = {
        split_mode: activeMode,
        idempotency_key: `split-${order.id}-${activeMode}-${Date.now()}`,
      };

      if (activeMode === 'equal') {
        payload.num_splits = numPeople;
      } else if (activeMode === 'item') {
        payload.splits = itemPreview.map((s) => ({
          label: s.label,
          items: s.items.map((it) => ({
            order_item_id: it.id,
            allocated_qty: it.qty,
          })),
        }));
      } else if (activeMode === 'quantity') {
        payload.splits = quantityPreview.map((s) => ({
          label: s.label,
          items: s.items.map((it) => ({
            order_item_id: it.id,
            allocated_qty: it.qty,
          })),
        }));
      } else if (activeMode === 'percentage') {
        payload.splits = percentageSplits.map((s) => ({
          label: s.label,
          percentage: Number(s.percent),
        }));
      } else if (activeMode === 'custom') {
        payload.splits = customSplits.map((s) => ({
          label: s.label,
          amount: Number(s.amount),
        }));
      } else if (activeMode === 'seat') {
        payload.splits = seatPreview.map((s) => ({
          seat_number: s.seatNumber,
          label: s.label,
          items: s.items.map((it) => ({
            order_item_id: it.id,
            allocated_qty: it.qty,
          })),
        }));
      }

      const res = await api.createPosOrderSplits(order.id, payload);
      if (res?.success) {
        toast(`Bill split into ${res.splits?.length || 0} parts successfully!`, 'success');
        setExistingSplits(res.splits || []);
        if (onOrderUpdated) onOrderUpdated();
      }
    } catch (err) {
      console.error('Split creation failed:', err);
      toast(err.message || 'Failed to split bill', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResetSplits = async () => {
    if (!window.confirm('Are you sure you want to cancel and remove all unpaid splits?')) return;
    try {
      setIsSubmitting(true);
      const res = await api.deletePosOrderSplits(order.id);
      if (res?.success) {
        toast('Splits cleared successfully', 'success');
        setExistingSplits([]);
        if (onOrderUpdated) onOrderUpdated();
      }
    } catch (err) {
      toast(err.message || 'Could not clear splits', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-4xl overflow-hidden shadow-2xl flex flex-col max-h-[90vh]">
        
        {/* HEADER */}
        <div className="p-6 border-b border-heritage-espresso/10 flex items-center justify-between bg-heritage-stone/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-heritage-espresso text-heritage-gold flex items-center justify-center shadow-md">
              <Receipt size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-serif italic font-black text-xl text-heritage-espresso">
                  6-Mode Bill Splitter
                </h3>
                <span className="px-2.5 py-0.5 rounded-full bg-heritage-gold/20 text-heritage-espresso font-bold text-xs">
                  Order #{order?.order_number || String(order?.id || '').slice(0, 6)}
                </span>
              </div>
              <p className="text-xs text-heritage-espresso/60 font-medium">
                Authoritative server-side financial allocations • Zero rounding drift
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <span className="text-[10px] uppercase tracking-wider font-bold text-heritage-espresso/60 block">Bill Total</span>
              <span className="font-serif italic font-black text-2xl text-heritage-terracotta">
                {formatRupee(billTotal)}
              </span>
            </div>
            <button 
              onClick={onClose}
              className="p-2 rounded-xl text-heritage-espresso/40 hover:text-heritage-espresso hover:bg-heritage-stone/40 transition-colors"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* BODY */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">

          {/* COMMITTED SPLITS ACTIVE VIEW (If splits already exist) */}
          {existingSplits.length > 0 ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="font-serif italic font-bold text-base text-heritage-espresso flex items-center gap-2">
                    <CheckCircle2 size={16} className="text-emerald-700" />
                    <span>Active Committed Splits ({existingSplits.length})</span>
                  </h4>
                  <p className="text-xs text-heritage-espresso/60">
                    Mode: <strong className="uppercase">{existingSplits[0]?.split_mode}</strong> • Pay each split individually or clear.
                  </p>
                </div>
                <button
                  onClick={handleResetSplits}
                  disabled={isSubmitting}
                  className="px-3 py-1.5 rounded-xl border border-rose-200 text-rose-700 bg-rose-50 hover:bg-rose-100 text-xs font-bold flex items-center gap-1.5 transition-colors"
                >
                  <RotateCcw size={12} />
                  <span>Reset / Clear Splits</span>
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {existingSplits.map((split) => {
                  const isPaid = split.status === 'PAID';
                  return (
                    <div 
                      key={split.id}
                      className={`p-4 rounded-2xl border transition-all ${
                        isPaid 
                          ? 'bg-emerald-50/60 border-emerald-300' 
                          : 'bg-white border-heritage-espresso/15 shadow-sm'
                      }`}
                    >
                      <div className="flex justify-between items-start mb-2">
                        <div>
                          <span className="font-bold text-sm text-heritage-espresso">
                            {split.label || `Split #${split.split_number}`}
                          </span>
                          {split.seat_number && (
                            <span className="ml-2 text-[10px] px-2 py-0.5 rounded-full bg-heritage-stone/60 font-bold text-heritage-espresso/70">
                              Seat {split.seat_number}
                            </span>
                          )}
                        </div>
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                          isPaid ? 'bg-emerald-200 text-emerald-900' : 'bg-amber-100 text-amber-900'
                        }`}>
                          {split.status}
                        </span>
                      </div>

                      <div className="grid grid-cols-3 gap-2 py-2 border-y border-heritage-espresso/10 text-center my-2">
                        <div>
                          <span className="text-[9px] uppercase font-bold text-heritage-espresso/50 block">Allocated</span>
                          <span className="font-bold text-xs text-heritage-espresso">{formatRupee(split.allocated_amount)}</span>
                        </div>
                        <div>
                          <span className="text-[9px] uppercase font-bold text-heritage-espresso/50 block">Paid</span>
                          <span className="font-bold text-xs text-emerald-800">{formatRupee(split.paid_amount)}</span>
                        </div>
                        <div>
                          <span className="text-[9px] uppercase font-bold text-heritage-espresso/50 block">Remaining</span>
                          <span className="font-black text-xs text-heritage-terracotta">{formatRupee(split.remaining_amount)}</span>
                        </div>
                      </div>

                      {!isPaid && onOpenPaymentForSplit && (
                        <button
                          onClick={() => onOpenPaymentForSplit(split)}
                          className="w-full mt-2 py-2 rounded-xl bg-heritage-espresso hover:bg-heritage-espresso/90 text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-colors"
                        >
                          <CreditCard size={14} />
                          <span>Pay This Split ({formatRupee(split.remaining_amount)})</span>
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            /* CONFIGURATION TABS & FORM (When splits not committed yet) */
            <div className="space-y-6">
              {/* 6-MODE SELECTOR TABS */}
              <div className="grid grid-cols-3 sm:grid-cols-6 gap-1 bg-heritage-stone/30 p-1.5 rounded-2xl border border-heritage-espresso/10">
                {[
                  { id: 'equal', label: '1. Equal', icon: Users },
                  { id: 'item', label: '2. By Item', icon: Utensils },
                  { id: 'quantity', label: '3. By Qty', icon: Layers },
                  { id: 'percentage', label: '4. By %', icon: Percent },
                  { id: 'custom', label: '5. Custom ₹', icon: Coins },
                  { id: 'seat', label: '6. By Seat', icon: Users },
                ].map((m) => {
                  const Icon = m.icon;
                  const isActive = activeMode === m.id;
                  return (
                    <button
                      key={m.id}
                      onClick={() => setActiveMode(m.id)}
                      className={`py-2 px-2 rounded-xl text-xs font-bold flex flex-col sm:flex-row items-center justify-center gap-1.5 transition-all ${
                        isActive
                          ? 'bg-heritage-espresso text-white shadow-md'
                          : 'text-heritage-espresso/70 hover:text-heritage-espresso hover:bg-white'
                      }`}
                    >
                      <Icon size={14} className={isActive ? 'text-heritage-gold' : 'text-heritage-espresso/50'} />
                      <span>{m.label}</span>
                    </button>
                  );
                })}
              </div>

              {/* MODE DETAILS */}
              <div className="bg-heritage-stone/10 p-5 rounded-3xl border border-heritage-espresso/10">
                {/* 1. EQUAL SPLIT */}
                {activeMode === 'equal' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-serif italic font-bold text-base text-heritage-espresso">
                          Split Bill into Equal Parts
                        </h4>
                        <p className="text-xs text-heritage-espresso/60">
                          Exact division with deterministic 1-paise remainder allocation.
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-heritage-espresso">Parts:</span>
                        <div className="flex items-center gap-1">
                          {[2, 3, 4, 5, 6].map((n) => (
                            <button
                              key={n}
                              onClick={() => setNumPeople(n)}
                              className={`w-8 h-8 rounded-xl text-xs font-bold transition-all ${
                                numPeople === n
                                  ? 'bg-heritage-espresso text-white shadow-sm'
                                  : 'bg-white border border-heritage-espresso/10 text-heritage-espresso hover:bg-heritage-stone/40'
                              }`}
                            >
                              {n}
                            </button>
                          ))}
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
                      {equalPreview.map((s, idx) => (
                        <div key={idx} className="p-3 bg-white rounded-xl border border-heritage-espresso/10 flex justify-between items-center shadow-sm">
                          <span className="font-bold text-xs text-heritage-espresso">{s.label}</span>
                          <span className="font-mono font-black text-sm text-heritage-terracotta">{formatRupee(s.amount)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* 2. ITEM SPLIT */}
                {activeMode === 'item' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-serif italic font-bold text-base text-heritage-espresso">
                          Split Bill by Item Selection
                        </h4>
                        <p className="text-xs text-heritage-espresso/60">
                          Assign whole ordered lines. Taxes and discounts allocate proportionally.
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-heritage-espresso">People:</span>
                        <button
                          onClick={() => setItemSplitCount(Math.max(2, itemSplitCount - 1))}
                          className="w-7 h-7 rounded-lg bg-white border border-heritage-espresso/10 font-bold text-xs"
                        >-</button>
                        <span className="font-bold text-xs px-2">{itemSplitCount}</span>
                        <button
                          onClick={() => setItemSplitCount(Math.min(6, itemSplitCount + 1))}
                          className="w-7 h-7 rounded-lg bg-white border border-heritage-espresso/10 font-bold text-xs"
                        >+</button>
                      </div>
                    </div>

                    <div className="space-y-2">
                      {orderItems.map((item) => {
                        const currentAssigned = itemAssignments[item.id] ?? 0;
                        return (
                          <div key={item.id} className="p-3 bg-white rounded-xl border border-heritage-espresso/10 flex items-center justify-between shadow-sm">
                            <div>
                              <span className="font-bold text-xs text-heritage-espresso block">
                                {item.name} {item.portion ? `(${item.portion})` : ''} × {item.qty}
                              </span>
                              <span className="text-[10px] text-heritage-espresso/60">
                                Line: {formatRupee(Number(item.unit_price || 0) * (item.qty || 1))}
                              </span>
                            </div>
                            <div className="flex items-center gap-1">
                              {Array.from({ length: itemSplitCount }).map((_, idx) => (
                                <button
                                  key={idx}
                                  onClick={() => setItemAssignments((prev) => ({ ...prev, [item.id]: idx }))}
                                  className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-all ${
                                    currentAssigned === idx
                                      ? 'bg-heritage-espresso text-white'
                                      : 'bg-heritage-stone/30 hover:bg-heritage-stone/60 text-heritage-espresso/70'
                                  }`}
                                >
                                  P{idx + 1}
                                </button>
                              ))}
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    {/* Breakdown per person */}
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-2 pt-2 border-t border-heritage-espresso/10">
                      {itemPreview.map((s, idx) => (
                        <div key={idx} className="p-2.5 bg-white/80 rounded-xl border border-heritage-espresso/10">
                          <span className="font-bold text-[11px] text-heritage-espresso block">{s.label} ({s.items.length} items)</span>
                          <span className="font-mono font-black text-xs text-heritage-terracotta">{formatRupee(s.allocatedAmount)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* 3. QUANTITY SPLIT */}
                {activeMode === 'quantity' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-serif italic font-bold text-base text-heritage-espresso">
                          Split Bill by Item Quantities
                        </h4>
                        <p className="text-xs text-heritage-espresso/60">
                          Allocate units across splits. Sum of split quantities must match item quantity.
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-heritage-espresso">Splits:</span>
                        <button
                          onClick={() => setQuantitySplitCount(Math.max(2, quantitySplitCount - 1))}
                          className="w-7 h-7 rounded-lg bg-white border border-heritage-espresso/10 font-bold text-xs"
                        >-</button>
                        <span className="font-bold text-xs px-2">{quantitySplitCount}</span>
                        <button
                          onClick={() => setQuantitySplitCount(Math.min(6, quantitySplitCount + 1))}
                          className="w-7 h-7 rounded-lg bg-white border border-heritage-espresso/10 font-bold text-xs"
                        >+</button>
                      </div>
                    </div>

                    <div className="space-y-2">
                      {orderItems.map((item) => {
                        const allocs = quantityAllocations[item.id] || {};
                        const allocatedSum = Object.values(allocs).reduce((a, b) => a + (Number(b) || 0), 0);
                        const isQtyValid = allocatedSum === item.qty;

                        return (
                          <div key={item.id} className="p-3 bg-white rounded-xl border border-heritage-espresso/10 space-y-2 shadow-sm">
                            <div className="flex justify-between items-center">
                              <div>
                                <span className="font-bold text-xs text-heritage-espresso">{item.name}</span>
                                <span className="text-[10px] text-heritage-espresso/60 ml-2">Total ordered: <strong>{item.qty}</strong></span>
                              </div>
                              <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${isQtyValid ? 'bg-emerald-100 text-emerald-900' : 'bg-rose-100 text-rose-900'}`}>
                                {allocatedSum} / {item.qty} allocated
                              </span>
                            </div>

                            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                              {Array.from({ length: quantitySplitCount }).map((_, idx) => (
                                <div key={idx} className="flex items-center gap-1.5">
                                  <span className="text-[10px] font-bold text-heritage-espresso/70 w-8">P{idx + 1}:</span>
                                  <input
                                    type="number"
                                    min="0"
                                    max={item.qty}
                                    value={allocs[idx] ?? ''}
                                    onChange={(e) => {
                                      const val = parseInt(e.target.value, 10) || 0;
                                      setQuantityAllocations((prev) => ({
                                        ...prev,
                                        [item.id]: {
                                          ...(prev[item.id] || {}),
                                          [idx]: val,
                                        },
                                      }));
                                    }}
                                    placeholder="0"
                                    className="w-full bg-heritage-stone/20 border border-heritage-espresso/10 rounded-lg px-2 py-1 text-xs font-bold text-center"
                                  />
                                </div>
                              ))}
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    <div className="grid grid-cols-2 md:grid-cols-4 gap-2 pt-2 border-t border-heritage-espresso/10">
                      {quantityPreview.map((s, idx) => (
                        <div key={idx} className="p-2.5 bg-white/80 rounded-xl border border-heritage-espresso/10">
                          <span className="font-bold text-[11px] text-heritage-espresso block">{s.label}</span>
                          <span className="font-mono font-black text-xs text-heritage-terracotta">{formatRupee(s.allocatedAmount)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* 4. PERCENTAGE SPLIT */}
                {activeMode === 'percentage' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-serif italic font-bold text-base text-heritage-espresso">
                          Split Bill by Percentages
                        </h4>
                        <p className="text-xs text-heritage-espresso/60">
                          Total percentage must equal exactly 100%.
                        </p>
                      </div>
                      <button
                        onClick={() => setPercentageSplits((prev) => [...prev, { label: `Person ${prev.length + 1}`, percent: 0 }])}
                        className="px-2.5 py-1 rounded-xl bg-white border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/40 flex items-center gap-1"
                      >
                        <Plus size={12} />
                        <span>Add Split</span>
                      </button>
                    </div>

                    <div className="space-y-2">
                      {percentageSplits.map((s, idx) => (
                        <div key={idx} className="p-3 bg-white rounded-xl border border-heritage-espresso/10 flex items-center gap-3 shadow-sm">
                          <input
                            type="text"
                            value={s.label}
                            onChange={(e) => {
                              const val = e.target.value;
                              setPercentageSplits((prev) => prev.map((item, i) => i === idx ? { ...item, label: val } : item));
                            }}
                            className="font-bold text-xs text-heritage-espresso bg-transparent border-b border-transparent focus:border-heritage-gold focus:outline-none w-28"
                          />
                          <div className="flex-1 flex items-center gap-2">
                            <input
                              type="number"
                              min="0"
                              max="100"
                              step="0.1"
                              value={s.percent}
                              onChange={(e) => {
                                const val = parseFloat(e.target.value) || 0;
                                setPercentageSplits((prev) => prev.map((item, i) => i === idx ? { ...item, percent: val } : item));
                              }}
                              className="w-20 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-lg px-2 py-1 text-xs font-bold text-right"
                            />
                            <span className="text-xs font-bold text-heritage-espresso/70">%</span>
                          </div>
                          <span className="font-mono font-bold text-xs text-heritage-espresso w-24 text-right">
                            {formatRupee(percentagePreview[idx]?.allocatedAmount)}
                          </span>
                          {percentageSplits.length > 2 && (
                            <button
                              onClick={() => setPercentageSplits((prev) => prev.filter((_, i) => i !== idx))}
                              className="text-rose-500 hover:text-rose-700 p-1"
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* 5. CUSTOM AMOUNT SPLIT */}
                {activeMode === 'custom' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-serif italic font-bold text-base text-heritage-espresso">
                          Split Bill by Custom Amounts
                        </h4>
                        <p className="text-xs text-heritage-espresso/60">
                          Enter custom Rupee amounts. Sum must equal bill total exactly.
                        </p>
                      </div>
                      <button
                        onClick={() => setCustomSplits((prev) => [...prev, { label: `Person ${prev.length + 1}`, amount: '' }])}
                        className="px-2.5 py-1 rounded-xl bg-white border border-heritage-espresso/10 text-xs font-bold text-heritage-espresso hover:bg-heritage-stone/40 flex items-center gap-1"
                      >
                        <Plus size={12} />
                        <span>Add Split</span>
                      </button>
                    </div>

                    <div className="space-y-2">
                      {customSplits.map((s, idx) => (
                        <div key={idx} className="p-3 bg-white rounded-xl border border-heritage-espresso/10 flex items-center gap-3 shadow-sm">
                          <input
                            type="text"
                            value={s.label}
                            onChange={(e) => {
                              const val = e.target.value;
                              setCustomSplits((prev) => prev.map((item, i) => i === idx ? { ...item, label: val } : item));
                            }}
                            className="font-bold text-xs text-heritage-espresso bg-transparent border-b border-transparent focus:border-heritage-gold focus:outline-none w-28"
                          />
                          <div className="flex-1 flex items-center gap-2">
                            <span className="text-xs font-bold text-heritage-espresso/70">₹</span>
                            <input
                              type="number"
                              min="0"
                              step="0.01"
                              value={s.amount}
                              onChange={(e) => {
                                const val = e.target.value;
                                setCustomSplits((prev) => prev.map((item, i) => i === idx ? { ...item, amount: val } : item));
                              }}
                              placeholder="0.00"
                              className="w-32 bg-heritage-stone/20 border border-heritage-espresso/10 rounded-lg px-2 py-1 text-xs font-bold text-right"
                            />
                            {idx === customSplits.length - 1 && Math.abs(customTotal - billTotal) > 0.01 && (
                              <button
                                onClick={() => {
                                  const othersSum = customSplits.slice(0, -1).reduce((acc, it) => acc + (Number(it.amount) || 0), 0);
                                  const remainder = Math.max(0, Math.round((billTotal - othersSum) * 100) / 100);
                                  setCustomSplits((prev) => prev.map((item, i) => i === idx ? { ...item, amount: String(remainder) } : item));
                                }}
                                className="text-[10px] font-bold text-heritage-espresso/70 underline hover:text-heritage-espresso"
                              >
                                Auto-fill Remaining
                              </button>
                            )}
                          </div>
                          {customSplits.length > 2 && (
                            <button
                              onClick={() => setCustomSplits((prev) => prev.filter((_, i) => i !== idx))}
                              className="text-rose-500 hover:text-rose-700 p-1"
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* 6. SEAT / PERSON SPLIT */}
                {activeMode === 'seat' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-serif italic font-bold text-base text-heritage-espresso">
                          Split Bill by Restaurant Table Seat
                        </h4>
                        <p className="text-xs text-heritage-espresso/60">
                          Attributed directly to restaurant dining seats.
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-heritage-espresso">Seats:</span>
                        <div className="flex items-center gap-1">
                          {[2, 3, 4, 5, 6].map((n) => (
                            <button
                              key={n}
                              onClick={() => setSeatCount(n)}
                              className={`w-7 h-7 rounded-lg text-xs font-bold ${
                                seatCount === n
                                  ? 'bg-heritage-espresso text-white'
                                  : 'bg-white border border-heritage-espresso/10 text-heritage-espresso'
                              }`}
                            >
                              {n}
                            </button>
                          ))}
                        </div>
                      </div>
                    </div>

                    <div className="space-y-2">
                      {orderItems.map((item) => {
                        const currentSeat = seatAssignments[item.id] || 1;
                        return (
                          <div key={item.id} className="p-3 bg-white rounded-xl border border-heritage-espresso/10 flex items-center justify-between shadow-sm">
                            <div>
                              <span className="font-bold text-xs text-heritage-espresso block">
                                {item.name} × {item.qty}
                              </span>
                              <span className="text-[10px] text-heritage-espresso/60">
                                Line: {formatRupee(Number(item.unit_price || 0) * (item.qty || 1))}
                              </span>
                            </div>
                            <div className="flex items-center gap-1">
                              {Array.from({ length: seatCount }).map((_, idx) => (
                                <button
                                  key={idx}
                                  onClick={() => setSeatAssignments((prev) => ({ ...prev, [item.id]: idx + 1 }))}
                                  className={`px-2 py-1 rounded-lg text-xs font-bold transition-all ${
                                    currentSeat === idx + 1
                                      ? 'bg-heritage-espresso text-white'
                                      : 'bg-heritage-stone/30 hover:bg-heritage-stone/60 text-heritage-espresso/70'
                                  }`}
                                >
                                  Seat {idx + 1}
                                </button>
                              ))}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>

              {/* REAL-TIME VALIDATION BANNER */}
              <div className="p-4 rounded-2xl border transition-all flex items-center justify-between shadow-sm">
                <div className="flex items-center gap-3">
                  {currentAllocation.valid ? (
                    <CheckCircle2 size={24} className="text-emerald-700 shrink-0" />
                  ) : (
                    <AlertTriangle size={24} className="text-amber-600 shrink-0" />
                  )}
                  <div>
                    <div className="font-bold text-xs">
                      {currentAllocation.valid ? (
                        <span className="text-emerald-900">Allocation matches bill exactly. Ready to commit.</span>
                      ) : currentAllocation.total < billTotal ? (
                        <span className="text-amber-900">
                          ₹{(billTotal - currentAllocation.total).toFixed(2)} unallocated balance. Full bill must be allocated.
                        </span>
                      ) : (
                        <span className="text-rose-900">
                          Allocation exceeds bill by ₹{(currentAllocation.total - billTotal).toFixed(2)}. Adjust amounts.
                        </span>
                      )}
                    </div>
                    <div className="text-[10px] text-heritage-espresso/60">
                      Total Allocated: <strong>{formatRupee(currentAllocation.total)}</strong> / Bill: <strong>{formatRupee(billTotal)}</strong>
                      {activeMode === 'percentage' && ` (Total %: ${percentageTotal.toFixed(1)}%)`}
                    </div>
                  </div>
                </div>

                <button
                  disabled={!currentAllocation.valid || isSubmitting}
                  onClick={handleCommitSplits}
                  className="px-6 py-2.5 rounded-xl bg-heritage-terracotta hover:bg-heritage-terracotta/90 text-white font-black text-xs uppercase tracking-wider disabled:opacity-40 transition-all shadow-md"
                >
                  {isSubmitting ? 'Creating Splits...' : 'Commit Splits'}
                </button>
              </div>
            </div>
          )}
        </div>

        {/* FOOTER */}
        <div className="p-4 border-t border-heritage-espresso/10 bg-white flex justify-end gap-2">
          <button
            onClick={onClose}
            className="px-5 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold text-xs hover:bg-heritage-stone/30 transition-colors"
          >
            Close
          </button>
        </div>

      </div>
    </div>
  );
}
