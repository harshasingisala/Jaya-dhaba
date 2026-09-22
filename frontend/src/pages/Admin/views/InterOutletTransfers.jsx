import React, { useState, useEffect, useCallback } from 'react';
import { ArrowRightLeft, Search, Plus, CheckCircle, Truck, Inbox, XCircle, Package, RefreshCw } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';

export default function InterOutletTransfers() {
  const { activeContext } = useEnterprise();
  
  const [transfers, setTransfers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [activeTab, setActiveTab] = useState('all');
  const [actionLoadingId, setActionLoadingId] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const showNotification = (msg, type = 'success') => {
    setFeedback({ type, text: msg });
    setTimeout(() => setFeedback(null), 5000);
  };

  const fetchTransfers = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (activeTab !== 'all') {
        params.status = activeTab;
      }
      if (activeContext?.type === 'outlet' && activeContext.node?.id) {
        params.destination_outlet_id = activeContext.node.id;
      }
      const data = await api.listTransfers(params);
      setTransfers(data?.transfers || []);
    } catch (err) {
      console.error('Failed to load transfers:', err);
      showNotification('Failed to load transfers', 'error');
    } finally {
      setLoading(false);
    }
  }, [activeTab, activeContext]);

  useEffect(() => {
    fetchTransfers();
  }, [fetchTransfers]);

  const handleCreateRequest = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());
    
    try {
      await api.createTransferRequest({
        source_outlet_id: data.source_outlet_id,
        destination_outlet_id: data.destination_outlet_id || activeContext?.node?.id,
        notes: data.notes || '',
        items: [{
          material_id: data.material_id,
          quantity: parseFloat(data.quantity)
        }]
      });
      showNotification('Transfer request submitted successfully', 'success');
      setShowAddModal(false);
      fetchTransfers();
    } catch (err) {
      showNotification(err.message || 'Failed to request transfer', 'error');
    }
  };

  const handleAction = async (id, actionStr) => {
    setActionLoadingId(id);
    try {
      if (actionStr === 'approve') {
        await api.approveTransfer(id);
        showNotification('Transfer approved', 'success');
      } else if (actionStr === 'dispatch') {
        await api.dispatchTransfer(id, {});
        showNotification('Transfer dispatched', 'success');
      } else if (actionStr === 'receive') {
        await api.receiveTransfer(id, {});
        showNotification('Transfer received and stock credited', 'success');
      }
      fetchTransfers();
    } catch (err) {
      showNotification(err.message || `Failed to ${actionStr} transfer`, 'error');
    } finally {
      setActionLoadingId(null);
    }
  };

  const filtered = transfers.filter(t => 
    t.transfer_number?.toLowerCase().includes(search.toLowerCase()) ||
    t.source_outlet_id?.toLowerCase().includes(search.toLowerCase()) ||
    t.destination_outlet_id?.toLowerCase().includes(search.toLowerCase()) ||
    t.notes?.toLowerCase().includes(search.toLowerCase())
  );

  const getStatusBadge = (status) => {
    switch (status) {
      case 'requested':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-amber-100 text-amber-800">Requested</span>;
      case 'approved':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-blue-100 text-blue-800">Approved</span>;
      case 'dispatched':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-indigo-100 text-indigo-800">In Transit</span>;
      case 'received':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-emerald-100 text-emerald-800">Received</span>;
      case 'cancelled':
      case 'rejected':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-rose-100 text-rose-800 capitalize">{status}</span>;
      default:
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-stone-100 text-stone-800 capitalize">{status}</span>;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2 font-serif">
            <ArrowRightLeft className="w-6 h-6 text-amber-600" />
            Inter-Outlet Transfers & Indents
          </h2>
          <p className="text-gray-500 mt-1 text-sm">
            Central Kitchen to Outlet stock transfers, logistics manifests, and indent tracking.
          </p>
        </div>
        
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <div className="relative flex-1 sm:w-64">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search transfers..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-4 py-2 bg-white border border-gray-200 rounded-lg text-sm focus:ring-2 focus:ring-amber-500"
            />
          </div>
          <button
            onClick={fetchTransfers}
            disabled={loading}
            className="p-2 border border-gray-200 rounded-lg hover:bg-gray-50 text-gray-600"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={() => setShowAddModal(true)}
            className="flex items-center gap-2 px-4 py-2 bg-amber-600 text-white text-sm font-semibold rounded-lg hover:bg-amber-700 transition-colors whitespace-nowrap shadow-sm"
          >
            <Plus className="w-4 h-4" />
            New Indent Request
          </button>
        </div>
      </div>

      {feedback && (
        <div className={`p-3 rounded-lg text-sm font-medium flex items-center justify-between ${
          feedback.type === 'success' ? 'bg-emerald-50 text-emerald-800 border border-emerald-200' : 'bg-rose-50 text-rose-800 border border-rose-200'
        }`}>
          <span>{feedback.text}</span>
          <button onClick={() => setFeedback(null)} className="text-xs underline ml-4">Dismiss</button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex border-b border-gray-200">
        {[
          { id: 'all', label: 'All Transfers' },
          { id: 'requested', label: 'Requested' },
          { id: 'approved', label: 'Approved' },
          { id: 'dispatched', label: 'In Transit' },
          { id: 'received', label: 'Received' },
        ].map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-5 py-3 font-medium text-xs uppercase tracking-wider border-b-2 transition-colors ${
              activeTab === tab.id
                ? 'border-amber-600 text-amber-600 font-bold'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Table Container */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
        {loading ? (
          <div className="py-20 flex justify-center items-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-amber-600"></div>
          </div>
        ) : filtered.length === 0 ? (
          <div className="py-16 flex flex-col items-center justify-center text-gray-500">
            <Package className="w-16 h-16 text-gray-300 mb-3" />
            <p className="text-base font-medium text-gray-900 mb-1">No Transfers Found</p>
            <p className="text-sm text-gray-500">No stock transfers match the current filter criteria.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-stone-50 border-b border-stone-200 text-stone-600 text-xs font-bold uppercase tracking-wider">
                  <th className="py-3 px-4">Transfer #</th>
                  <th className="py-3 px-4">Source Outlet</th>
                  <th className="py-3 px-4">Destination Outlet</th>
                  <th className="py-3 px-4">Items / Total</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Requested At</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {filtered.map(t => (
                  <tr key={t.id} className="hover:bg-amber-50/30 transition-colors">
                    <td className="py-3 px-4 font-mono font-bold text-stone-900">
                      {t.transfer_number || t.id.slice(0, 8).toUpperCase()}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-stone-600">
                      {t.source_outlet_id ? t.source_outlet_id.slice(0, 8) + '...' : 'CK'}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-stone-600">
                      {t.destination_outlet_id ? t.destination_outlet_id.slice(0, 8) + '...' : 'Outlet'}
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-stone-900">
                        {t.items ? `${t.items.length} line item(s)` : '0 items'}
                      </div>
                      <div className="text-xs text-stone-500">₹{Number(t.total_cost || 0).toLocaleString('en-IN')}</div>
                    </td>
                    <td className="py-3 px-4">
                      {getStatusBadge(t.status)}
                    </td>
                    <td className="py-3 px-4 text-xs text-stone-500 whitespace-nowrap">
                      {t.requested_at ? new Date(t.requested_at).toLocaleDateString() : '—'}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        {t.status === 'requested' && (
                          <button
                            onClick={() => handleAction(t.id, 'approve')}
                            disabled={actionLoadingId === t.id}
                            className="px-3 py-1 bg-blue-600 text-white text-xs font-semibold rounded-lg hover:bg-blue-700 transition-colors flex items-center gap-1"
                          >
                            <CheckCircle size={12} />
                            Approve
                          </button>
                        )}
                        {t.status === 'approved' && (
                          <button
                            onClick={() => handleAction(t.id, 'dispatch')}
                            disabled={actionLoadingId === t.id}
                            className="px-3 py-1 bg-indigo-600 text-white text-xs font-semibold rounded-lg hover:bg-indigo-700 transition-colors flex items-center gap-1"
                          >
                            <Truck size={12} />
                            Dispatch
                          </button>
                        )}
                        {t.status === 'dispatched' && (
                          <button
                            onClick={() => handleAction(t.id, 'receive')}
                            disabled={actionLoadingId === t.id}
                            className="px-3 py-1 bg-emerald-600 text-white text-xs font-semibold rounded-lg hover:bg-emerald-700 transition-colors flex items-center gap-1"
                          >
                            <Inbox size={12} />
                            Receive & Stock
                          </button>
                        )}
                        {t.status === 'received' && (
                          <span className="text-xs text-emerald-600 font-medium flex items-center gap-1">
                            <CheckCircle size={12} /> Closed
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal: New Indent Request */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 shadow-xl border border-gray-100">
            <h3 className="text-xl font-bold mb-4 font-serif text-gray-900">Request Stock Indent / Transfer</h3>
            
            <form onSubmit={handleCreateRequest} className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold uppercase text-gray-600 mb-1">Source Outlet (UUID)</label>
                  <input
                    name="source_outlet_id"
                    type="text"
                    placeholder="Source Outlet UUID"
                    required
                    className="w-full px-3 py-2 text-sm border rounded-lg focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-gray-600 mb-1">Destination Outlet</label>
                  <input
                    name="destination_outlet_id"
                    type="text"
                    defaultValue={activeContext?.node?.id || ''}
                    placeholder="Destination Outlet UUID"
                    required
                    className="w-full px-3 py-2 text-sm border rounded-lg focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>
              
              <div className="pt-3 border-t border-gray-100">
                <h4 className="text-xs font-bold uppercase text-gray-700 mb-2">Indent Item Specification</h4>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-gray-600 mb-1">Raw Material UUID</label>
                    <input
                      name="material_id"
                      type="text"
                      placeholder="Material UUID"
                      required
                      className="w-full px-3 py-2 text-sm border rounded-lg focus:ring-2 focus:ring-amber-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-gray-600 mb-1">Requested Quantity</label>
                    <input
                      name="quantity"
                      type="number"
                      step="0.01"
                      placeholder="e.g. 50.0"
                      required
                      className="w-full px-3 py-2 text-sm border rounded-lg focus:ring-2 focus:ring-amber-500"
                    />
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-gray-600 mb-1">Transfer Reason / Logistics Notes</label>
                <textarea
                  name="notes"
                  rows="2"
                  placeholder="e.g. Weekend dinner prep inventory restock"
                  className="w-full px-3 py-2 text-sm border rounded-lg focus:ring-2 focus:ring-amber-500"
                ></textarea>
              </div>
              
              <div className="flex justify-end gap-3 mt-6">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 text-sm text-gray-600 hover:bg-gray-100 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-sm font-semibold bg-amber-600 text-white rounded-lg hover:bg-amber-700 shadow-sm"
                >
                  Submit Indent Request
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
