import React, { useState, useMemo, useEffect } from 'react';
import { 
  X, 
  RotateCcw, 
  ShieldAlert, 
  CreditCard, 
  Coins, 
  QrCode, 
  Check, 
  AlertTriangle 
} from 'lucide-react';
import api from '../../../api';
import { useToast } from '../../../components/Toast';

function formatRupee(amount) {
  return `₹${Number(amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function RefundModal({
  order,
  isOpen,
  onClose,
  onSuccess,
}) {
  const { show: toast } = useToast();

  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [selectedPaymentId, setSelectedPaymentId] = useState(null);
  const [refundAmount, setRefundAmount] = useState('');
  const [managerPin, setManagerPin] = useState('');
  const [reason, setReason] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Load payments for order
  useEffect(() => {
    if (isOpen && order?.id) {
      loadPayments();
    }
  }, [isOpen, order?.id]);

  const loadPayments = async () => {
    try {
      setLoading(true);
      const res = await api.getPosOrderPayments(order.id);
      if (res?.success) {
        const successful = (res.payments || []).filter(
          (p) => p.status === 'SUCCESS' || p.status === 'PARTIALLY_REFUNDED'
        );
        setPayments(successful);
        if (successful.length > 0) {
          setSelectedPaymentId(successful[0].id);
          const maxRef = (Number(successful[0].amount) - Number(successful[0].refunded_amount || 0)).toFixed(2);
          setRefundAmount(maxRef);
        }
      }
    } catch (err) {
      console.warn('Could not load payments:', err);
    } finally {
      setLoading(false);
    }
  };

  const selectedPayment = useMemo(() => {
    return payments.find((p) => p.id === selectedPaymentId) || null;
  }, [payments, selectedPaymentId]);

  const maxRefundable = useMemo(() => {
    if (!selectedPayment) return 0;
    const paid = Number(selectedPayment.amount || 0);
    const refunded = Number(selectedPayment.refunded_amount || 0);
    return Math.max(0, Math.round((paid - refunded) * 100) / 100);
  }, [selectedPayment]);

  const handleSelectPayment = (payment) => {
    setSelectedPaymentId(payment.id);
    const maxRef = (Number(payment.amount) - Number(payment.refunded_amount || 0)).toFixed(2);
    setRefundAmount(maxRef);
  };

  const handleSubmitRefund = async () => {
    const amt = Number(refundAmount);
    if (!amt || amt <= 0) {
      toast('Please enter a valid refund amount', 'error');
      return;
    }
    if (amt > maxRefundable) {
      toast(`Refund amount cannot exceed maximum refundable ₹${maxRefundable}`, 'error');
      return;
    }
    if (!managerPin) {
      toast('Manager authorization PIN is required to process refunds', 'error');
      return;
    }

    try {
      setIsSubmitting(true);
      const idempotencyKey = `refund-${selectedPaymentId}-${Date.now()}`;
      const payload = {
        amount: amt,
        reason: reason || 'Customer refund',
        manager_pin: managerPin,
        idempotency_key: idempotencyKey,
      };

      const res = await api.refundPosPayment(selectedPaymentId, payload);
      if (res?.success) {
        toast(`Refund of ${formatRupee(amt)} processed successfully!`, 'success');
        if (onSuccess) onSuccess(res.refund);
        onClose();
      }
    } catch (err) {
      console.error('Refund failed:', err);
      toast(err.message || 'Refund failed. Check authorization and limits.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-heritage-espresso/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white border border-heritage-espresso/10 rounded-[2.5rem] w-full max-w-lg overflow-hidden shadow-2xl flex flex-col">
        
        {/* HEADER */}
        <div className="p-6 border-b border-heritage-espresso/10 flex items-center justify-between bg-heritage-stone/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-rose-100 text-rose-800 flex items-center justify-center shadow-md">
              <RotateCcw size={20} />
            </div>
            <div>
              <h3 className="font-serif italic font-black text-lg text-heritage-espresso">
                Process Payment Refund
              </h3>
              <p className="text-xs text-heritage-espresso/60 font-medium">
                Order #{order?.order_number || String(order?.id || '').slice(0, 6)} • Manager PIN Required
              </p>
            </div>
          </div>

          <button 
            onClick={onClose}
            className="p-2 rounded-xl text-heritage-espresso/40 hover:text-heritage-espresso hover:bg-heritage-stone/40"
          >
            <X size={20} />
          </button>
        </div>

        {/* BODY */}
        <div className="p-6 space-y-4 max-h-[60vh] overflow-y-auto">
          {payments.length === 0 ? (
            <div className="text-center py-6 text-xs text-heritage-espresso/60">
              No refundable successful payments found for this order.
            </div>
          ) : (
            <div className="space-y-4">
              {/* SELECT PAYMENT */}
              <div className="space-y-2">
                <span className="text-xs font-bold text-heritage-espresso/80 block">
                  Select Payment to Refund:
                </span>
                <div className="space-y-2">
                  {payments.map((p) => {
                    const isSelected = p.id === selectedPaymentId;
                    const paid = Number(p.amount || 0);
                    const ref = Number(p.refunded_amount || 0);
                    const remainingRef = Math.max(0, paid - ref);

                    return (
                      <div
                        key={p.id}
                        onClick={() => handleSelectPayment(p)}
                        className={`p-3 rounded-2xl border cursor-pointer transition-all flex items-center justify-between ${
                          isSelected
                            ? 'bg-heritage-espresso text-white border-heritage-espresso shadow-md'
                            : 'bg-white border-heritage-espresso/10 hover:border-heritage-espresso/30'
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <span className="font-bold text-xs uppercase tracking-wider">{p.payment_method}</span>
                          {p.reference && (
                            <span className="text-[10px] opacity-70">({p.reference})</span>
                          )}
                        </div>
                        <div className="text-right">
                          <span className="font-mono font-bold text-xs block">
                            {formatRupee(paid)}
                          </span>
                          {ref > 0 && (
                            <span className="text-[10px] text-amber-500 font-bold block">
                              Refunded: {formatRupee(ref)}
                            </span>
                          )}
                          <span className="text-[10px] opacity-75 block">
                            Max refundable: {formatRupee(remainingRef)}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* REFUND AMOUNT */}
              <div className="space-y-1.5">
                <div className="flex justify-between items-center text-xs font-bold text-heritage-espresso">
                  <span>Refund Amount:</span>
                  <span className="text-heritage-espresso/60">Max: {formatRupee(maxRefundable)}</span>
                </div>
                <div className="relative">
                  <span className="absolute left-3 top-2.5 text-xs font-bold text-heritage-espresso/60">₹</span>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    max={maxRefundable}
                    value={refundAmount}
                    onChange={(e) => setRefundAmount(e.target.value)}
                    className="w-full pl-7 pr-4 py-2 bg-heritage-stone/20 border border-heritage-espresso/15 rounded-xl text-sm font-bold text-heritage-espresso focus:outline-none focus:border-rose-500"
                  />
                </div>
              </div>

              {/* REASON */}
              <div className="space-y-1.5">
                <span className="text-xs font-bold text-heritage-espresso block">
                  Refund Reason:
                </span>
                <input
                  type="text"
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="e.g. Customer change of mind / Item damaged"
                  className="w-full px-3 py-2 bg-heritage-stone/20 border border-heritage-espresso/15 rounded-xl text-xs font-medium text-heritage-espresso focus:outline-none focus:border-heritage-gold"
                />
              </div>

              {/* MANAGER PIN */}
              <div className="space-y-1.5 p-3 rounded-2xl bg-amber-50/80 border border-amber-200">
                <div className="flex items-center gap-2 text-amber-900 font-bold text-xs">
                  <ShieldAlert size={14} className="text-amber-700" />
                  <span>Manager Authorization PIN Required</span>
                </div>
                <input
                  type="password"
                  value={managerPin}
                  onChange={(e) => setManagerPin(e.target.value)}
                  placeholder="Enter Manager / Owner PIN"
                  className="w-full px-3 py-2 bg-white border border-amber-300 rounded-xl text-xs font-bold text-heritage-espresso focus:outline-none focus:border-amber-600"
                />
              </div>
            </div>
          )}
        </div>

        {/* FOOTER */}
        <div className="p-5 border-t border-heritage-espresso/10 bg-white flex items-center justify-between">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl border border-heritage-espresso/20 text-heritage-espresso font-bold text-xs hover:bg-heritage-stone/30"
          >
            Cancel
          </button>

          <button
            type="button"
            disabled={payments.length === 0 || !managerPin || Number(refundAmount) <= 0 || Number(refundAmount) > maxRefundable || isSubmitting}
            onClick={handleSubmitRefund}
            className="py-2.5 px-5 rounded-2xl bg-rose-600 hover:bg-rose-700 text-white font-black text-xs uppercase tracking-wider flex items-center gap-2 shadow-lg shadow-rose-600/20 transition-all disabled:opacity-40"
          >
            <RotateCcw size={14} />
            <span>{isSubmitting ? 'Refunding...' : 'Confirm Refund'}</span>
          </button>
        </div>

      </div>
    </div>
  );
}
