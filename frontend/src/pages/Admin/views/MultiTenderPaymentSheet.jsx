import React, { useState, useMemo } from 'react';
import { 
  X, 
  CreditCard, 
  Coins, 
  QrCode, 
  Plus, 
  Trash2, 
  Check, 
  AlertCircle,
  Receipt
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';
import { playSettleSound } from '../../../utils/adminAudio';

function formatRupee(amount) {
  return `₹${Number(amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

const CASH_DENOMINATIONS = [100, 200, 500, 2000];

export default function MultiTenderPaymentSheet({
  order,
  split = null,
  isOpen,
  onClose,
  onSuccess,
}) {
  const { show: toast } = useToast();

  const payableAmount = useMemo(() => {
    if (split) {
      return Number(split.remaining_amount ?? split.allocated_amount ?? 0);
    }
    return Number(order?.total ?? 0);
  }, [order, split]);

  // Tender rows: [{ id, method: 'cash'|'upi'|'card', amount: number, tendered: number, reference: string }]
  const [tenders, setTenders] = useState(() => [
    {
      id: 1,
      method: 'cash',
      amount: String(payableAmount || ''),
      tendered: String(payableAmount || ''),
      reference: '',
    },
  ]);

  const [isSubmitting, setIsSubmitting] = useState(false);

  // Update initial tender amount when payableAmount changes
  React.useEffect(() => {
    if (payableAmount > 0 && tenders.length === 1 && !tenders[0].amount) {
      setTenders([
        {
          id: 1,
          method: 'cash',
          amount: String(payableAmount),
          tendered: String(payableAmount),
          reference: '',
        },
      ]);
    }
  }, [payableAmount]);

  // Calculations
  const calculations = useMemo(() => {
    let totalAllocated = 0;
    let totalCashTendered = 0;
    let totalCashCaptured = 0;
    let totalDigital = 0;
    let hasInvalidTender = false;

    tenders.forEach((t) => {
      const amt = Number(t.amount) || 0;
      totalAllocated += amt;
      if (t.method === 'cash') {
        const tend = Number(t.tendered) || amt;
        totalCashTendered += tend;
        totalCashCaptured += amt;
        if (tend < amt) hasInvalidTender = true;
      } else {
        totalDigital += amt;
      }
    });

    const remaining = Math.max(0, Math.round((payableAmount - totalAllocated) * 100) / 100);
    const overAllocated = Math.round((totalAllocated - payableAmount) * 100) / 100;
    const cashChange = Math.max(0, Math.round((totalCashTendered - totalCashCaptured) * 100) / 100);

    const isValid = 
      Math.abs(totalAllocated - payableAmount) < 0.01 && 
      !hasInvalidTender &&
      tenders.every((t) => (Number(t.amount) || 0) > 0);

    return {
      totalAllocated,
      totalCashTendered,
      totalCashCaptured,
      totalDigital,
      remaining,
      overAllocated,
      cashChange,
      hasInvalidTender,
      isValid,
    };
  }, [tenders, payableAmount]);

  const handleAddTender = () => {
    const unallocated = Math.max(0, Math.round((payableAmount - calculations.totalAllocated) * 100) / 100);
    setTenders((prev) => [
      ...prev,
      {
        id: Date.now(),
        method: 'upi',
        amount: unallocated > 0 ? String(unallocated) : '',
        tendered: '',
        reference: '',
      },
    ]);
  };

  const handleRemoveTender = (id) => {
    if (tenders.length <= 1) return;
    setTenders((prev) => prev.filter((t) => t.id !== id));
  };

  const updateTender = (id, field, value) => {
    setTenders((prev) =>
      prev.map((t) => {
        if (t.id !== id) return t;
        const updated = { ...t, [field]: value };
        // If updating cash amount, keep tendered in sync if tendered was equal
        if (field === 'amount' && t.method === 'cash' && (!t.tendered || t.tendered === t.amount)) {
          updated.tendered = value;
        }
        return updated;
      })
    );
  };

  const handleSettle = async () => {
    if (!calculations.isValid) {
      toast('Payment amounts must match payable balance exactly', 'error');
      return;
    }

    try {
      setIsSubmitting(true);
      const idempotencyKey = `multi-${order.id}-${split ? split.id : 'full'}-${Date.now()}`;

      if (split) {
        // Settle / pay specific split using payments endpoint
        for (const t of tenders) {
          const amt = Number(t.amount) || 0;
          if (amt <= 0) continue;
          await api.createPosOrderPayment(order.id, {
            split_id: split.id,
            method: t.method,
            amount: amt,
            tendered_amount: t.method === 'cash' ? (Number(t.tendered) || amt) : null,
            reference: t.reference || null,
            idempotency_key: `${idempotencyKey}-${t.id}`,
          });
        }
        playSettleSound();
        toast(`Payment of ${formatRupee(payableAmount)} captured for Split!`, 'success');
        if (onSuccess) onSuccess();
        onClose();
      } else {
        // Settle full order with multi-tender array
        const payload = {
          idempotency_key: idempotencyKey,
          payments: tenders.map((t) => ({
            method: t.method,
            amount: Number(t.amount) || 0,
            tendered_amount: t.method === 'cash' ? (Number(t.tendered) || Number(t.amount)) : null,
            reference: t.reference || null,
          })),
        };

        const res = await api.settlePosOrder(order.id, payload);
        if (res?.success) {
          playSettleSound();
          toast(`Order #${order.order_number || ''} settled with multi-tender!`, 'success');
          if (onSuccess) onSuccess(res.order);
          onClose();
        }
      }
    } catch (err) {
      console.error('Multi-tender payment failed:', err);
      toast(err.message || 'Settlement failed. Check tender amounts and retry.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-2xl overflow-hidden shadow-2xl flex flex-col">
        
        {/* HEADER */}
        <div className="p-6 border-b border-heritage-espresso/10 flex items-center justify-between bg-heritage-stone/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-heritage-espresso text-heritage-gold flex items-center justify-center shadow-md">
              <CreditCard size={20} />
            </div>
            <div>
              <h3 className="font-serif italic font-black text-xl text-heritage-espresso">
                {split ? `Pay Split (${split.label || `Split #${split.split_number}`})` : 'Multi-Tender Payment Sheet'}
              </h3>
              <p className="text-xs text-heritage-espresso/60 font-medium">
                Combine Cash, UPI, and Cards • Exact change calculation
              </p>
            </div>
          </div>

          <div className="text-right flex items-center gap-3">
            <div>
              <span className="text-[10px] uppercase tracking-wider font-bold text-heritage-espresso/60 block">Payable</span>
              <span className="font-serif italic font-black text-2xl text-heritage-terracotta">
                {formatRupee(payableAmount)}
              </span>
            </div>
            <button 
              onClick={onClose}
              className="p-2 rounded-xl text-heritage-espresso/40 hover:text-heritage-espresso hover:bg-heritage-stone/40"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* BODY */}
        <div className="p-6 space-y-4 max-h-[65vh] overflow-y-auto">
          {/* TENDER ROWS */}
          <div className="space-y-3">
            {tenders.map((tender, index) => (
              <div 
                key={tender.id}
                className="p-4 bg-heritage-stone/10 border border-heritage-espresso/10 rounded-2xl space-y-3 shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  {/* METHOD TOGGLE */}
                  <div className="flex items-center gap-1 bg-white p-1 rounded-xl border border-heritage-espresso/10">
                    {[
                      { id: 'cash', label: 'Cash', icon: Coins },
                      { id: 'upi', label: 'UPI', icon: QrCode },
                      { id: 'card', label: 'Card', icon: CreditCard },
                    ].map((m) => {
                      const Icon = m.icon;
                      const isSelected = tender.method === m.id;
                      return (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => updateTender(tender.id, 'method', m.id)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-bold flex items-center gap-1.5 transition-all ${
                            isSelected
                              ? 'bg-heritage-espresso text-white shadow-sm'
                              : 'text-heritage-espresso/60 hover:text-heritage-espresso'
                          }`}
                        >
                          <Icon size={12} />
                          <span>{m.label}</span>
                        </button>
                      );
                    })}
                  </div>

                  {/* AMOUNT FIELD */}
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-heritage-espresso/70">Amount: ₹</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={tender.amount}
                      onChange={(e) => updateTender(tender.id, 'amount', e.target.value)}
                      placeholder="0.00"
                      className="w-28 bg-white border border-heritage-espresso/10 rounded-xl px-3 py-1.5 text-xs font-black text-heritage-espresso text-right shadow-sm focus:outline-none focus:border-heritage-gold"
                    />
                    {tenders.length > 1 && (
                      <button
                        type="button"
                        onClick={() => handleRemoveTender(tender.id)}
                        className="p-1.5 rounded-lg text-rose-500 hover:text-rose-700 hover:bg-rose-50 transition-colors"
                      >
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                </div>

                {/* CASH DETAILS */}
                {tender.method === 'cash' && (
                  <div className="pt-2 border-t border-heritage-espresso/10 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-heritage-espresso/70 text-[11px]">Tendered:</span>
                      <input
                        type="number"
                        step="1"
                        min={tender.amount}
                        value={tender.tendered}
                        onChange={(e) => updateTender(tender.id, 'tendered', e.target.value)}
                        placeholder={tender.amount}
                        className="w-24 bg-white border border-heritage-espresso/10 rounded-lg px-2 py-1 text-xs font-bold text-right shadow-sm"
                      />
                      <div className="flex items-center gap-1">
                        {CASH_DENOMINATIONS.map((d) => (
                          <button
                            key={d}
                            type="button"
                            onClick={() => updateTender(tender.id, 'tendered', String(d))}
                            className="px-2 py-0.5 rounded bg-white hover:bg-heritage-stone/40 border border-heritage-espresso/10 text-[10px] font-bold"
                          >
                            ₹{d}
                          </button>
                        ))}
                      </div>
                    </div>

                    {Number(tender.tendered) > Number(tender.amount) && (
                      <div className="font-bold text-emerald-800 text-xs">
                        Change: {formatRupee(Number(tender.tendered) - Number(tender.amount))}
                      </div>
                    )}
                  </div>
                )}

                {/* DIGITAL REFERENCE */}
                {(tender.method === 'upi' || tender.method === 'card') && (
                  <div className="pt-2 border-t border-heritage-espresso/10 flex items-center gap-2 text-xs">
                    <span className="font-bold text-heritage-espresso/70 text-[11px]">Ref / Txn ID (optional):</span>
                    <input
                      type="text"
                      value={tender.reference}
                      onChange={(e) => updateTender(tender.id, 'reference', e.target.value)}
                      placeholder="e.g. UPI-984214 / Auth-4481"
                      className="flex-1 bg-white border border-heritage-espresso/10 rounded-lg px-2.5 py-1 text-xs font-medium shadow-sm"
                    />
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* ADD TENDER ROW BUTTON */}
          <button
            type="button"
            onClick={handleAddTender}
            className="w-full py-2 rounded-xl border border-dashed border-heritage-espresso/20 hover:border-heritage-espresso/40 text-heritage-espresso/70 hover:text-heritage-espresso text-xs font-bold flex items-center justify-center gap-1.5 transition-colors"
          >
            <Plus size={14} />
            <span>Add Another Payment Method</span>
          </button>

          {/* LIVE SUMMARY BANNER */}
          <div className="p-4 bg-heritage-stone/20 rounded-2xl border border-heritage-espresso/10 space-y-2">
            <div className="flex justify-between text-xs font-bold text-heritage-espresso">
              <span>Total Allocated:</span>
              <span>{formatRupee(calculations.totalAllocated)} / {formatRupee(payableAmount)}</span>
            </div>

            {calculations.remaining > 0 && (
              <div className="flex justify-between text-xs font-bold text-amber-800">
                <span>Remaining to allocate:</span>
                <span>{formatRupee(calculations.remaining)}</span>
              </div>
            )}

            {calculations.overAllocated > 0 && (
              <div className="flex justify-between text-xs font-bold text-rose-800">
                <span>Over-allocated:</span>
                <span>+{formatRupee(calculations.overAllocated)}</span>
              </div>
            )}

            {calculations.cashChange > 0 && (
              <div className="flex justify-between text-xs font-black text-emerald-800 pt-1 border-t border-heritage-espresso/10">
                <span>Total Cash Change to Return:</span>
                <span>{formatRupee(calculations.cashChange)}</span>
              </div>
            )}
          </div>
        </div>

        {/* FOOTER */}
        <div className="p-5 border-t border-heritage-espresso/10 bg-white flex items-center justify-between">
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2.5 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold text-xs hover:bg-heritage-stone/30"
          >
            Cancel
          </button>

          <button
            type="button"
            disabled={!calculations.isValid || isSubmitting}
            onClick={handleSettle}
            className="py-3 px-6 rounded-2xl bg-heritage-terracotta hover:bg-heritage-terracotta/90 text-white font-black text-xs uppercase tracking-wider flex items-center gap-2 shadow-lg shadow-heritage-terracotta/20 transition-all disabled:opacity-40"
          >
            <Check size={16} />
            <span>{isSubmitting ? 'Processing...' : `Confirm & Settle (${formatRupee(payableAmount)})`}</span>
          </button>
        </div>

      </div>
    </div>
  );
}
