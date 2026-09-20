import React, { useState, useEffect } from 'react';
import { ShoppingCart, Search, Plus, Filter, FileText, CheckCircle, XCircle, ArrowRight } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';
import { useToast } from '../../../context/ToastContext';

export default function PurchaseOrderManager() {
  const { activeContext } = useEnterprise();
  const { showToast } = useToast();
  
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [showAddModal, setShowAddModal] = useState(false);
  
  // Suppliers needed for PO creation
  const [suppliers, setSuppliers] = useState([]);

  useEffect(() => {
    fetchData();
  }, [activeContext]);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [poRes, supRes] = await Promise.all([
        api.listPurchaseOrders(),
        api.listSuppliers()
      ]);
      setOrders(poRes.data || []);
      setSuppliers(supRes.data || []);
    } catch (err) {
      showToast('Failed to load PO data', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleStatusUpdate = async (id, newStatus) => {
    try {
      await api.updatePurchaseOrderStatus(id, { status: newStatus });
      showToast(`PO status updated to ${newStatus}`, 'success');
      fetchData();
    } catch (err) {
      showToast(err.message || 'Failed to update status', 'error');
    }
  };

  const handleAddSubmit = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());
    
    // Construct items array from simple form (in production this would be a dynamic item list)
    const items = [{
      material_id: data.material_id, // We'd ideally fetch materials list too
      quantity: parseFloat(data.quantity),
      expected_unit_cost: parseFloat(data.expected_unit_cost)
    }];

    try {
      await api.createPurchaseOrder({
        supplier_id: data.supplier_id,
        expected_delivery_date: data.expected_delivery_date,
        items: items
      });
      showToast('Purchase Order created successfully!', 'success');
      setShowAddModal(false);
      fetchData();
    } catch (err) {
      showToast(err.message || 'Failed to create PO', 'error');
    }
  };

  const filtered = orders.filter(o => 
    (statusFilter === 'all' || o.status === statusFilter) &&
    (o.po_number?.toLowerCase().includes(search.toLowerCase()) ||
     o.supplier_name?.toLowerCase().includes(search.toLowerCase()))
  );

  const getStatusColor = (status) => {
    switch (status) {
      case 'draft': return 'bg-gray-100 text-gray-800';
      case 'submitted': return 'bg-blue-100 text-blue-800';
      case 'approved': return 'bg-amber-100 text-amber-800';
      case 'sent': return 'bg-purple-100 text-purple-800';
      case 'partially_received': return 'bg-orange-100 text-orange-800';
      case 'received': return 'bg-green-100 text-green-800';
      case 'cancelled': return 'bg-red-100 text-red-800';
      case 'closed': return 'bg-gray-200 text-gray-600';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <ShoppingCart className="w-6 h-6 text-amber-600" />
            Purchase Orders
          </h2>
          <p className="text-gray-500 mt-1">Manage PO workflow and approvals</p>
        </div>
        
        <div className="flex flex-wrap items-center gap-4 w-full sm:w-auto">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-5 h-5 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search POs..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-10 pr-4 py-2 bg-white border border-gray-200 rounded-lg focus:ring-2 focus:ring-amber-500"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2 bg-white border border-gray-200 rounded-lg focus:ring-2 focus:ring-amber-500"
          >
            <option value="all">All Statuses</option>
            <option value="draft">Draft</option>
            <option value="submitted">Submitted</option>
            <option value="approved">Approved</option>
            <option value="received">Received</option>
            <option value="cancelled">Cancelled</option>
          </select>
          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-2 px-4 py-2 bg-amber-600 text-white rounded-lg hover:bg-amber-700 transition-colors"
          >
            <Plus className="w-5 h-5" />
            New PO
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
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">PO Number</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Supplier</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Total Amount</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Expected Delivery</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600">Status</th>
                  <th className="px-6 py-4 text-sm font-semibold text-gray-600 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filtered.map(po => (
                  <tr key={po.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-6 py-4 font-medium text-gray-900">{po.po_number || po.id.split('-')[0].toUpperCase()}</td>
                    <td className="px-6 py-4 text-gray-600">{po.supplier_name || 'Unknown Supplier'}</td>
                    <td className="px-6 py-4 text-gray-900 font-medium font-mono">
                      ₹{parseFloat(po.total_amount || 0).toFixed(2)}
                    </td>
                    <td className="px-6 py-4 text-gray-600">
                      {po.expected_delivery_date ? new Date(po.expected_delivery_date).toLocaleDateString() : 'N/A'}
                    </td>
                    <td className="px-6 py-4">
                      <span className={`px-2.5 py-1 text-xs font-semibold rounded-full capitalize ${getStatusColor(po.status)}`}>
                        {po.status?.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-right">
                      <div className="flex justify-end gap-2">
                        {po.status === 'draft' && (
                          <button onClick={() => handleStatusUpdate(po.id, 'submitted')} className="p-1 text-blue-600 hover:bg-blue-50 rounded" title="Submit">
                            <ArrowRight className="w-5 h-5" />
                          </button>
                        )}
                        {po.status === 'submitted' && (
                          <>
                            <button onClick={() => handleStatusUpdate(po.id, 'approved')} className="p-1 text-green-600 hover:bg-green-50 rounded" title="Approve">
                              <CheckCircle className="w-5 h-5" />
                            </button>
                            <button onClick={() => handleStatusUpdate(po.id, 'cancelled')} className="p-1 text-red-600 hover:bg-red-50 rounded" title="Reject">
                              <XCircle className="w-5 h-5" />
                            </button>
                          </>
                        )}
                        <button className="p-1 text-gray-400 hover:text-gray-600 rounded">
                          <FileText className="w-5 h-5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-6 py-12 text-center text-gray-500">
                      No purchase orders found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Add PO Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl max-w-md w-full p-6">
            <h3 className="text-xl font-bold mb-4">Create Purchase Order</h3>
            <form onSubmit={handleAddSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Supplier</label>
                <select name="supplier_id" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500">
                  <option value="">Select Supplier...</option>
                  {suppliers.map(s => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Expected Delivery Date</label>
                <input name="expected_delivery_date" type="date" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
              </div>
              
              <div className="pt-4 border-t border-gray-100">
                <h4 className="text-sm font-semibold mb-2">Item Details (Simplified)</h4>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Material ID (UUID)</label>
                  <input name="material_id" type="text" placeholder="UUID" className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500 mb-3" />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Quantity</label>
                    <input name="quantity" type="number" step="0.01" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Expected Cost</label>
                    <input name="expected_unit_cost" type="number" step="0.01" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                </div>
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
                  Create PO
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
