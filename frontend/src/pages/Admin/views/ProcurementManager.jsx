import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Truck,
  FileText,
  CheckCircle,
  Clock,
  Plus,
  RefreshCw,
  Search,
  DollarSign,
  Package,
  Calendar,
  AlertCircle,
  X,
  ChevronRight,
  ArrowRight
} from 'lucide-react';
import api from '../../../api';

export default function ProcurementManager() {
  const [activeTab, setActiveTab] = useState('pos'); // 'pos' | 'grns' | 'suppliers'
  const [loading, setLoading] = useState(true);
  const [suppliers, setSuppliers] = useState([]);
  const [purchaseOrders, setPurchaseOrders] = useState([]);
  const [goodsReceipts, setGoodsReceipts] = useState([]);
  const [rawMaterials, setRawMaterials] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');

  // Modals
  const [showAddSupplier, setShowAddSupplier] = useState(false);
  const [showCreatePO, setShowCreatePO] = useState(false);
  const [showReceiveGRN, setShowReceiveGRN] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);

  // Forms
  const [supplierForm, setSupplierForm] = useState({
    name: '',
    contact_name: '',
    email: '',
    phone: '',
    gstin: '',
    payment_terms: 'NET30',
  });

  const [poForm, setPOForm] = useState({
    supplier_id: '',
    expected_delivery_date: '',
    notes: '',
    items: [],
  });

  const [grnForm, setGRNForm] = useState({
    supplier_id: '',
    invoice_number: '',
    invoice_date: '',
    notes: '',
    items: [],
  });

  const [notification, setNotification] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [sups, pos, grns, mats] = await Promise.all([
        api.getSuppliers().catch(() => []),
        api.getPurchaseOrders().catch(() => []),
        api.getGoodsReceipts().catch(() => []),
        api.getRawMaterials().catch(() => []),
      ]);
      setSuppliers(Array.isArray(sups) ? sups : []);
      setPurchaseOrders(Array.isArray(pos) ? pos : []);
      setGoodsReceipts(Array.isArray(grns) ? grns : []);
      setRawMaterials(Array.isArray(mats) ? mats : []);
    } catch (err) {
      console.error('[ProcurementManager] Load error:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateSupplier = async (e) => {
    e.preventDefault();
    try {
      await api.createSupplier(supplierForm);
      setShowAddSupplier(false);
      setSupplierForm({
        name: '',
        contact_name: '',
        email: '',
        phone: '',
        gstin: '',
        payment_terms: 'NET30',
      });
      setNotification({ type: 'success', text: 'Supplier registered successfully.' });
      loadData();
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to create supplier.' });
    }
  };

  const handleOpenNewPO = () => {
    setPOForm({
      supplier_id: suppliers[0]?.id || '',
      expected_delivery_date: '',
      notes: '',
      items: [
        {
          raw_material_id: rawMaterials[0]?.id || '',
          quantity_ordered: 10,
          unit: rawMaterials[0]?.base_unit || 'kg',
          unit_price: rawMaterials[0]?.current_cost || 0,
        },
      ],
    });
    setShowCreatePO(true);
  };

  const handleAddPORow = () => {
    setPOForm((prev) => ({
      ...prev,
      items: [
        ...prev.items,
        {
          raw_material_id: rawMaterials[0]?.id || '',
          quantity_ordered: 10,
          unit: rawMaterials[0]?.base_unit || 'kg',
          unit_price: rawMaterials[0]?.current_cost || 0,
        },
      ],
    }));
  };

  const handlePOItemChange = (index, field, value) => {
    setPOForm((prev) => {
      const next = [...prev.items];
      next[index] = { ...next[index], [field]: value };
      if (field === 'raw_material_id') {
        const mat = rawMaterials.find((m) => m.id === value);
        if (mat) {
          next[index].unit = mat.base_unit;
          next[index].unit_price = mat.current_cost || 0;
        }
      }
      return { ...prev, items: next };
    });
  };

  const handleCreatePO = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        supplier_id: poForm.supplier_id,
        expected_delivery_date: poForm.expected_delivery_date || null,
        notes: poForm.notes,
        items: poForm.items.map((it) => ({
          raw_material_id: it.raw_material_id,
          quantity_ordered: Number(it.quantity_ordered),
          unit: it.unit,
          unit_price: Number(it.unit_price),
        })),
      };
      await api.createPurchaseOrder(payload);
      setShowCreatePO(false);
      setNotification({ type: 'success', text: 'Purchase Order created.' });
      loadData();
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to create PO.' });
    }
  };

  const handleStatusTransition = async (poId, nextStatus) => {
    try {
      await api.updatePurchaseOrderStatus(poId, nextStatus);
      setNotification({ type: 'success', text: `PO transitioned to ${nextStatus}.` });
      loadData();
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Status transition failed.' });
    }
  };

  const handleOpenReceiveModal = (po) => {
    setSelectedPO(po);
    setGRNForm({
      supplier_id: po.supplier_id,
      invoice_number: `INV-${Date.now().toString().slice(-6)}`,
      invoice_date: new Date().toISOString().split('T')[0],
      notes: `Received against PO #${po.po_number || po.id.slice(0, 8)}`,
      items: (po.items || []).map((it) => ({
        purchase_order_item_id: it.id,
        raw_material_id: it.raw_material_id,
        raw_material_name: it.raw_material?.name || 'Material',
        ordered_quantity: it.quantity_ordered,
        received_quantity: it.quantity_ordered - (it.quantity_received || 0),
        unit: it.unit,
        unit_cost: it.unit_price,
        batch_number: `BATCH-${Date.now().toString().slice(-6)}`,
        expiry_date: '',
      })),
    });
    setShowReceiveGRN(true);
  };

  const handleCreateGRN = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        purchase_order_id: selectedPO ? selectedPO.id : null,
        supplier_id: grnForm.supplier_id,
        invoice_number: grnForm.invoice_number,
        invoice_date: grnForm.invoice_date || null,
        notes: grnForm.notes,
        items: grnForm.items.map((it) => ({
          purchase_order_item_id: it.purchase_order_item_id || null,
          raw_material_id: it.raw_material_id,
          received_quantity: Number(it.received_quantity),
          unit: it.unit,
          unit_cost: Number(it.unit_cost),
          batch_number: it.batch_number,
          expiry_date: it.expiry_date ? `${it.expiry_date}T00:00:00` : null,
        })),
      };
      await api.createGoodsReceipt(payload);
      setShowReceiveGRN(false);
      setNotification({
        type: 'success',
        text: 'Goods Receipt posted! Stock batches & append-only ledger updated.',
      });
      loadData();
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to post Goods Receipt.' });
    }
  };

  return (
    <div className="space-y-8 animate-fadeIn pb-12">
      {/* HEADER */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-heritage-espresso tracking-tight flex items-center gap-3">
            <Truck className="text-heritage-gold" size={32} />
            Procurement & Inward Receipts
          </h1>
          <p className="text-xs uppercase tracking-[0.25em] text-heritage-espresso/60 font-bold mt-1">
            Supplier $\to$ Purchase Order $\to$ Goods Receipt (GRN) $\to$ Batch Queue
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
            onClick={() => setShowAddSupplier(true)}
            className="px-4 py-2.5 bg-white border border-heritage-espresso/15 rounded-xl text-heritage-espresso text-xs font-black uppercase tracking-wider hover:bg-heritage-stone/50 transition-all flex items-center gap-2 shadow-sm"
          >
            <Plus size={14} />
            Add Supplier
          </button>
          <button
            onClick={handleOpenNewPO}
            className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all flex items-center gap-2 shadow-lg shadow-heritage-espresso/10"
          >
            <Plus size={16} />
            Create PO
          </button>
        </div>
      </div>

      {notification && (
        <div
          className={`p-4 rounded-xl flex items-center justify-between text-xs font-bold ${
            notification.type === 'success'
              ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
              : 'bg-red-50 text-red-800 border border-red-200'
          }`}
        >
          <span>{notification.text}</span>
          <button onClick={() => setNotification(null)}>
            <X size={14} />
          </button>
        </div>
      )}

      {/* TABS */}
      <div className="bg-white rounded-2xl border border-heritage-espresso/10 p-2 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div className="flex items-center gap-1">
          <button
            onClick={() => setActiveTab('pos')}
            className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all ${
              activeTab === 'pos'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
            }`}
          >
            <FileText size={14} />
            Purchase Orders ({purchaseOrders.length})
          </button>
          <button
            onClick={() => setActiveTab('grns')}
            className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all ${
              activeTab === 'grns'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
            }`}
          >
            <Package size={14} />
            Goods Receipts ({goodsReceipts.length})
          </button>
          <button
            onClick={() => setActiveTab('suppliers')}
            className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all ${
              activeTab === 'suppliers'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
            }`}
          >
            <Truck size={14} />
            Suppliers ({suppliers.length})
          </button>
        </div>
      </div>

      {/* PURCHASE ORDERS TAB */}
      {activeTab === 'pos' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">PO #</th>
                  <th className="py-3.5 px-4 font-black">Supplier</th>
                  <th className="py-3.5 px-4 font-black text-right">Total Amount</th>
                  <th className="py-3.5 px-4 font-black">Date Created</th>
                  <th className="py-3.5 px-4 font-black text-center">Status</th>
                  <th className="py-3.5 px-4 font-black text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {purchaseOrders.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No purchase orders recorded yet. Click "Create PO" to initiate procurement.
                    </td>
                  </tr>
                ) : (
                  purchaseOrders.map((po) => (
                    <tr key={po.id} className="hover:bg-heritage-stone/20 transition-colors">
                      <td className="py-3.5 px-4 font-mono font-bold text-heritage-espresso">{po.po_number || po.id.slice(0, 8)}</td>
                      <td className="py-3.5 px-4 font-bold text-heritage-espresso">{po.supplier?.name || 'Supplier'}</td>
                      <td className="py-3.5 px-4 text-right font-black text-heritage-espresso">
                        ₹{Number(po.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>
                      <td className="py-3.5 px-4 text-heritage-espresso/60 font-medium">
                        {po.created_at ? new Date(po.created_at).toLocaleDateString('en-IN') : 'N/A'}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider ${
                            po.status === 'APPROVED'
                              ? 'bg-blue-100 text-blue-800'
                              : po.status === 'COMPLETED'
                              ? 'bg-emerald-100 text-emerald-800'
                              : po.status === 'SUBMITTED'
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-gray-100 text-gray-700'
                          }`}
                        >
                          {po.status}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {po.status === 'DRAFT' && (
                            <button
                              onClick={() => handleStatusTransition(po.id, 'SUBMITTED')}
                              className="px-2.5 py-1 bg-amber-50 text-amber-800 font-bold text-[10px] rounded-lg hover:bg-amber-100"
                            >
                              Submit
                            </button>
                          )}
                          {po.status === 'SUBMITTED' && (
                            <button
                              onClick={() => handleStatusTransition(po.id, 'APPROVED')}
                              className="px-2.5 py-1 bg-blue-50 text-blue-800 font-bold text-[10px] rounded-lg hover:bg-blue-100"
                            >
                              Approve
                            </button>
                          )}
                          {(po.status === 'APPROVED' || po.status === 'PARTIALLY_RECEIVED') && (
                            <button
                              onClick={() => handleOpenReceiveModal(po)}
                              className="px-2.5 py-1 bg-emerald-600 text-white font-bold text-[10px] rounded-lg hover:bg-emerald-700 flex items-center gap-1 shadow-sm"
                            >
                              <Package size={12} />
                              Receive GRN
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* GOODS RECEIPTS TAB */}
      {activeTab === 'grns' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">GRN #</th>
                  <th className="py-3.5 px-4 font-black">Invoice #</th>
                  <th className="py-3.5 px-4 font-black">Supplier</th>
                  <th className="py-3.5 px-4 font-black text-right">Total Cost</th>
                  <th className="py-3.5 px-4 font-black">Received Date</th>
                  <th className="py-3.5 px-4 font-black text-center">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {goodsReceipts.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No Goods Receipts posted yet. Receive items against approved POs to post GRNs.
                    </td>
                  </tr>
                ) : (
                  goodsReceipts.map((grn) => (
                    <tr key={grn.id} className="hover:bg-heritage-stone/20">
                      <td className="py-3.5 px-4 font-mono font-bold text-heritage-espresso">{grn.grn_number}</td>
                      <td className="py-3.5 px-4 font-bold text-heritage-espresso">{grn.invoice_number || 'N/A'}</td>
                      <td className="py-3.5 px-4 text-heritage-espresso/80 font-medium">{grn.supplier?.name || 'Supplier'}</td>
                      <td className="py-3.5 px-4 text-right font-black text-heritage-espresso">
                        ₹{Number(grn.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>
                      <td className="py-3.5 px-4 text-heritage-espresso/60 font-medium">
                        {grn.received_date ? new Date(grn.received_date).toLocaleDateString('en-IN') : 'N/A'}
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-emerald-100 text-emerald-800">
                          {grn.status}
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

      {/* SUPPLIERS TAB */}
      {activeTab === 'suppliers' && (
        <div className="bg-white rounded-2xl border border-heritage-espresso/10 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-heritage-stone/40 text-heritage-espresso/60 uppercase tracking-wider border-b border-heritage-espresso/10">
                <tr>
                  <th className="py-3.5 px-4 font-black">Supplier Name</th>
                  <th className="py-3.5 px-4 font-black">Contact Person</th>
                  <th className="py-3.5 px-4 font-black">Phone & Email</th>
                  <th className="py-3.5 px-4 font-black">GSTIN</th>
                  <th className="py-3.5 px-4 font-black">Payment Terms</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-heritage-espresso/5">
                {suppliers.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-heritage-espresso/40 font-medium">
                      No suppliers registered yet.
                    </td>
                  </tr>
                ) : (
                  suppliers.map((sup) => (
                    <tr key={sup.id} className="hover:bg-heritage-stone/20">
                      <td className="py-3.5 px-4 font-bold text-heritage-espresso">{sup.name}</td>
                      <td className="py-3.5 px-4 text-heritage-espresso/80 font-medium">{sup.contact_name || 'N/A'}</td>
                      <td className="py-3.5 px-4 text-heritage-espresso/70">
                        <div>{sup.phone || 'No phone'}</div>
                        <div className="text-[10px] text-heritage-espresso/40">{sup.email || ''}</div>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-heritage-espresso/70">{sup.gstin || 'N/A'}</td>
                      <td className="py-3.5 px-4 text-heritage-espresso/80 font-medium">{sup.payment_terms}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CREATE SUPPLIER MODAL */}
      <AnimatePresence>
        {showAddSupplier && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-md w-full border border-heritage-espresso/15 shadow-2xl space-y-4 text-xs"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <h3 className="text-base font-black text-heritage-espresso">Register Supplier</h3>
                <button onClick={() => setShowAddSupplier(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={18} />
                </button>
              </div>

              <form onSubmit={handleCreateSupplier} className="space-y-3">
                <div>
                  <label className="font-bold text-heritage-espresso/70">Vendor / Company Name *</label>
                  <input
                    required
                    type="text"
                    value={supplierForm.name}
                    onChange={(e) => setSupplierForm({ ...supplierForm, name: e.target.value })}
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Contact Name</label>
                    <input
                      type="text"
                      value={supplierForm.contact_name}
                      onChange={(e) => setSupplierForm({ ...supplierForm, contact_name: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Phone</label>
                    <input
                      type="text"
                      value={supplierForm.phone}
                      onChange={(e) => setSupplierForm({ ...supplierForm, phone: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">GSTIN</label>
                    <input
                      type="text"
                      value={supplierForm.gstin}
                      onChange={(e) => setSupplierForm({ ...supplierForm, gstin: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Payment Terms</label>
                    <select
                      value={supplierForm.payment_terms}
                      onChange={(e) => setSupplierForm({ ...supplierForm, payment_terms: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                    >
                      <option value="IMMEDIATE">Immediate Cash/UPI</option>
                      <option value="NET7">Net 7 Days</option>
                      <option value="NET15">Net 15 Days</option>
                      <option value="NET30">Net 30 Days</option>
                    </select>
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowAddSupplier(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-heritage-espresso text-white rounded-xl font-black uppercase tracking-wider"
                  >
                    Save Supplier
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* CREATE PO MODAL */}
      <AnimatePresence>
        {showCreatePO && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-2xl w-full border border-heritage-espresso/15 shadow-2xl space-y-4 text-xs max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <h3 className="text-base font-black text-heritage-espresso">New Purchase Order</h3>
                <button onClick={() => setShowCreatePO(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={18} />
                </button>
              </div>

              <form onSubmit={handleCreatePO} className="space-y-4">
                <div>
                  <label className="font-bold text-heritage-espresso/70">Supplier *</label>
                  <select
                    required
                    value={poForm.supplier_id}
                    onChange={(e) => setPOForm({ ...poForm, supplier_id: e.target.value })}
                    className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                  >
                    {suppliers.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.payment_terms})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="font-black uppercase tracking-wider text-[10px] text-heritage-espresso/60">
                      Line Items
                    </label>
                    <button
                      type="button"
                      onClick={handleAddPORow}
                      className="px-2.5 py-1 bg-heritage-stone text-heritage-espresso font-bold rounded-lg"
                    >
                      + Add Item
                    </button>
                  </div>

                  {poForm.items.map((it, idx) => (
                    <div key={idx} className="grid grid-cols-4 gap-2 bg-heritage-stone/20 p-2.5 rounded-xl items-center">
                      <div className="col-span-2">
                        <select
                          value={it.raw_material_id}
                          onChange={(e) => handlePOItemChange(idx, 'raw_material_id', e.target.value)}
                          className="w-full p-2 bg-white border border-heritage-espresso/10 rounded-lg text-xs"
                        >
                          {rawMaterials.map((m) => (
                            <option key={m.id} value={m.id}>
                              {m.name}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <input
                          type="number"
                          step="0.001"
                          value={it.quantity_ordered}
                          onChange={(e) => handlePOItemChange(idx, 'quantity_ordered', e.target.value)}
                          placeholder="Qty"
                          className="w-full p-2 bg-white border border-heritage-espresso/10 rounded-lg text-xs"
                        />
                      </div>
                      <div>
                        <input
                          type="number"
                          step="0.01"
                          value={it.unit_price}
                          onChange={(e) => handlePOItemChange(idx, 'unit_price', e.target.value)}
                          placeholder="Rate ₹"
                          className="w-full p-2 bg-white border border-heritage-espresso/10 rounded-lg text-xs"
                        />
                      </div>
                    </div>
                  ))}
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowCreatePO(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-heritage-espresso text-white rounded-xl font-black uppercase tracking-wider"
                  >
                    Generate PO
                  </button>
                </div>
              </form>
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      {/* RECEIVE GRN MODAL */}
      <AnimatePresence>
        {showReceiveGRN && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-3xl w-full border border-heritage-espresso/15 shadow-2xl space-y-4 text-xs max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <div>
                  <h3 className="text-base font-black text-heritage-espresso">Receive Goods & Create Batches</h3>
                  <p className="text-[11px] text-heritage-espresso/60">
                    Stock increases strictly upon GRN posting. Generates FIFO/FEFO active batches.
                  </p>
                </div>
                <button onClick={() => setShowReceiveGRN(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={18} />
                </button>
              </div>

              <form onSubmit={handleCreateGRN} className="space-y-4">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Supplier Invoice # *</label>
                    <input
                      required
                      type="text"
                      value={grnForm.invoice_number}
                      onChange={(e) => setGRNForm({ ...grnForm, invoice_number: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Invoice Date</label>
                    <input
                      type="date"
                      value={grnForm.invoice_date}
                      onChange={(e) => setGRNForm({ ...grnForm, invoice_date: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium"
                    />
                  </div>
                </div>

                <div className="space-y-2">
                  <label className="font-black uppercase tracking-wider text-[10px] text-heritage-espresso/60">
                    Received Items & Batch Registration
                  </label>
                  <div className="border border-heritage-espresso/10 rounded-2xl overflow-hidden">
                    <table className="w-full text-left">
                      <thead className="bg-heritage-stone/40 text-[10px] uppercase font-black text-heritage-espresso/60">
                        <tr>
                          <th className="p-2.5">Item</th>
                          <th className="p-2.5 text-right">Ordered</th>
                          <th className="p-2.5 text-right">Received</th>
                          <th className="p-2.5 text-right">Actual Cost</th>
                          <th className="p-2.5">Batch #</th>
                          <th className="p-2.5">Expiry</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-heritage-espresso/5">
                        {grnForm.items.map((it, idx) => (
                          <tr key={idx}>
                            <td className="p-2.5 font-bold text-heritage-espresso">{it.raw_material_name}</td>
                            <td className="p-2.5 text-right text-heritage-espresso/60 font-medium">
                              {it.ordered_quantity} {it.unit}
                            </td>
                            <td className="p-2.5 text-right">
                              <input
                                required
                                type="number"
                                step="0.001"
                                min="0.001"
                                value={it.received_quantity}
                                onChange={(e) => {
                                  const next = [...grnForm.items];
                                  next[idx].received_quantity = e.target.value;
                                  setGRNForm({ ...grnForm, items: next });
                                }}
                                className="w-20 p-1.5 bg-heritage-stone/30 border border-heritage-espresso/10 rounded-lg text-right font-bold"
                              />
                            </td>
                            <td className="p-2.5 text-right">
                              <input
                                required
                                type="number"
                                step="0.01"
                                min="0.01"
                                value={it.unit_cost}
                                onChange={(e) => {
                                  const next = [...grnForm.items];
                                  next[idx].unit_cost = e.target.value;
                                  setGRNForm({ ...grnForm, items: next });
                                }}
                                className="w-20 p-1.5 bg-heritage-stone/30 border border-heritage-espresso/10 rounded-lg text-right font-bold"
                              />
                            </td>
                            <td className="p-2.5">
                              <input
                                required
                                type="text"
                                value={it.batch_number}
                                onChange={(e) => {
                                  const next = [...grnForm.items];
                                  next[idx].batch_number = e.target.value;
                                  setGRNForm({ ...grnForm, items: next });
                                }}
                                className="w-28 p-1.5 bg-heritage-stone/30 border border-heritage-espresso/10 rounded-lg font-mono text-[11px]"
                              />
                            </td>
                            <td className="p-2.5">
                              <input
                                type="date"
                                value={it.expiry_date}
                                onChange={(e) => {
                                  const next = [...grnForm.items];
                                  next[idx].expiry_date = e.target.value;
                                  setGRNForm({ ...grnForm, items: next });
                                }}
                                className="w-32 p-1.5 bg-heritage-stone/30 border border-heritage-espresso/10 rounded-lg text-[11px]"
                              />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowReceiveGRN(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-emerald-700 text-white rounded-xl font-black uppercase tracking-wider hover:bg-emerald-800"
                  >
                    Confirm GRN & Post Batches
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
