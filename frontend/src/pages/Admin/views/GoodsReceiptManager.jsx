import React, { useState, useEffect } from 'react';
import { PackageCheck, Search, Plus, FileText, CheckCircle, ShieldAlert } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';
import { useToast } from '../../../context/ToastContext';

export default function GoodsReceiptManager() {
  const { activeContext } = useEnterprise();
  const { showToast } = useToast();
  
  const [grns, setGrns] = useState([]);
  const [pos, setPos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);

  useEffect(() => {
    fetchData();
  }, [activeContext]);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [grnRes, poRes] = await Promise.all([
        api.listGoodsReceipts(),
        api.listPurchaseOrders({ status: 'APPROVED' }) // Only Approved POs can be received
      ]);
      setGrns(grnRes.data || []);
      setPos(poRes.data || []);
    } catch (err) {
      showToast('Failed to load Goods Receipts', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleAddSubmit = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());
    
    // Minimal item parsing for MVP - in production this dynamically maps from the PO
    const items = [{
      raw_material_id: data.raw_material_id,
      received_quantity: parseFloat(data.received_quantity),
      unit: data.unit,
      actual_unit_cost: parseFloat(data.unit_cost),
      batch_number: data.batch_number,
      expiry_date: data.expiry_date || null
    }];

    try {
      await api.createGoodsReceipt({
        purchase_order_id: data.purchase_order_id,
        supplier_id: data.supplier_id,
        supplier_invoice_ref: data.supplier_invoice_ref,
        notes: data.notes,
        items: items
      });
      showToast('Goods Receipt (GRN) created successfully!', 'success');
      setShowAddModal(false);
      fetchData();
    } catch (err) {
      console.error(err);
      showToast(err.message || 'Failed to create Goods Receipt', 'error');
    }
  };

  const filtered = grns.filter(g => 
    g.grn_number?.toLowerCase().includes(search.toLowerCase()) ||
    g.supplier_invoice_ref?.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <PackageCheck className="w-6 h-6 text-amber-600" />
            Goods Receipts (GRN)
          </h2>
          <p className="text-gray-500 mt-1">Record incoming inventory and maintain immutable ledgers</p>
        </div>
        
        <div className="flex items-center gap-4 w-full sm:w-auto">
          <div className="relative flex-1 sm:w-64">
            <Search className="w-5 h-5 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search GRNs..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-10 pr-4 py-2 bg-white border border-gray-200 rounded-lg focus:ring-2 focus:ring-amber-500"
            />
          </div>
          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-2 px-4 py-2 bg-amber-600 text-white rounded-lg hover:bg-amber-700 transition-colors whitespace-nowrap"
          >
            <Plus className="w-5 h-5" />
            Receive Goods
          </button>
        </div>
      </div>

      {loading ? (
        <div className="flex justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-amber-600"></div>
        </div>
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200">
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">GRN Number</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Supplier / PO</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Invoice Ref</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Status</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Received Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filtered.map(grn => (
                  <tr key={grn.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-6 py-4 font-medium text-gray-900">{grn.grn_number || grn.id.split('-')[0].toUpperCase()}</td>
                    <td className="px-6 py-4 text-gray-600">
                      <div>{grn.supplier_name || 'Supplier'}</div>
                      <div className="text-xs text-gray-400">PO: {grn.po_number || 'N/A'}</div>
                    </td>
                    <td className="px-6 py-4 text-gray-600">{grn.supplier_invoice_ref || '-'}</td>
                    <td className="px-6 py-4">
                      <span className="px-2.5 py-1 text-xs font-semibold rounded-full bg-green-100 text-green-800 flex items-center gap-1 w-max">
                        <CheckCircle className="w-3 h-3" /> Processed
                      </span>
                    </td>
                    <td className="px-6 py-4 text-gray-600">
                      {new Date(grn.received_at || grn.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-6 py-12 text-center text-gray-500">
                      No Goods Receipts found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Add GRN Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 max-h-[90vh] overflow-y-auto">
            <h3 className="text-xl font-bold mb-4">Record Goods Receipt</h3>
            
            <div className="bg-blue-50 border border-blue-200 text-blue-800 p-3 rounded-lg mb-6 flex items-start gap-2 text-sm">
              <ShieldAlert className="w-5 h-5 shrink-0" />
              <p>Receiving goods will permanently update the immutable inventory ledger. Ensure quantities and costs are accurate.</p>
            </div>

            <form onSubmit={handleAddSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Purchase Order</label>
                <select name="purchase_order_id" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500">
                  <option value="">Select PO...</option>
                  {pos.map(po => (
                    <option key={po.id} value={po.id}>{po.po_number || po.id} - {po.supplier_name}</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Supplier ID</label>
                  <input name="supplier_id" type="text" placeholder="UUID" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Invoice Reference</label>
                  <input name="supplier_invoice_ref" type="text" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                </div>
              </div>
              
              <div className="pt-4 border-t border-gray-100">
                <h4 className="text-sm font-semibold mb-2">Item Discrepancy & Batch</h4>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Raw Material ID (UUID)</label>
                  <input name="raw_material_id" type="text" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500 mb-3" />
                </div>
                
                <div className="grid grid-cols-3 gap-3 mb-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Received Qty</label>
                    <input name="received_quantity" type="number" step="0.01" required className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Unit</label>
                    <input name="unit" type="text" required className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Unit Cost</label>
                    <input name="unit_cost" type="number" step="0.01" required className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Batch Number</label>
                    <input name="batch_number" type="text" className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Expiry Date</label>
                    <input name="expiry_date" type="date" className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Notes</label>
                <textarea name="notes" rows="2" className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500"></textarea>
              </div>
              
              <div className="flex justify-end gap-3 mt-6">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 text-gray-600 hover:bg-gray-100 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-amber-600 text-white rounded-lg hover:bg-amber-700"
                >
                  Record Receipt
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
