import React, { useState, useEffect } from 'react';
import { ArrowRightLeft, Search, Plus, CheckCircle, Truck, Inbox, XCircle, Package } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';
import { useToast } from '../../../context/ToastContext';

export default function InterOutletTransfers() {
  const { activeContext } = useEnterprise();
  const { showToast } = useToast();
  
  // Note: Since IOT list isn't exposed directly, we might mock fetching or use an empty state.
  // We'll rely on the backend endpoints for create, approve, dispatch, receive.
  const [transfers, setTransfers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [activeTab, setActiveTab] = useState('all');

  const handleCreateRequest = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());
    
    try {
      await api.createTransferRequest({
        source_outlet_id: data.source_outlet_id,
        destination_outlet_id: data.destination_outlet_id,
        transfer_reason: data.transfer_reason,
        items: [{
          material_id: data.material_id,
          quantity: parseFloat(data.quantity)
        }]
      });
      showToast('Transfer request submitted successfully', 'success');
      setShowAddModal(false);
      // In a real app we'd fetch the latest transfers here
    } catch (err) {
      showToast(err.message || 'Failed to request transfer', 'error');
    }
  };

  const handleAction = async (id, actionStr) => {
    try {
      if (actionStr === 'approve') await api.approveTransfer(id);
      if (actionStr === 'dispatch') await api.dispatchTransfer(id);
      if (actionStr === 'receive') {
        const variance = prompt('Enter variance quantity (0 for exact match):', '0');
        if (variance === null) return;
        await api.receiveTransfer(id, { variance: parseFloat(variance) });
      }
      showToast(`Transfer marked as ${actionStr}d`, 'success');
    } catch (err) {
      showToast(err.message || `Failed to ${actionStr} transfer`, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <ArrowRightLeft className="w-6 h-6 text-amber-600" />
            Inter-Outlet Transfers
          </h2>
          <p className="text-gray-500 mt-1">Manage stock transfers between Central Kitchen and Outlets</p>
        </div>
        
        <div className="flex items-center gap-4 w-full sm:w-auto">
          <div className="relative flex-1 sm:w-64">
            <Search className="w-5 h-5 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search transfers..."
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
            New Request
          </button>
        </div>
      </div>

      <div className="flex border-b border-gray-200 mb-6">
        {['all', 'pending', 'in_transit', 'completed'].map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-6 py-3 font-medium text-sm border-b-2 transition-colors capitalize ${
              activeTab === tab ? 'border-amber-600 text-amber-600' : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {tab.replace('_', ' ')}
          </button>
        ))}
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
        {transfers.length === 0 ? (
          <div className="py-16 flex flex-col items-center justify-center text-gray-500">
            <Package className="w-16 h-16 text-gray-200 mb-4" />
            <p className="text-lg font-medium text-gray-900 mb-1">No Active Transfers</p>
            <p className="text-sm">Requests from your outlets will appear here.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
             {/* Table would go here */}
          </div>
        )}
      </div>

      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl max-w-lg w-full p-6">
            <h3 className="text-xl font-bold mb-4">Request Stock Transfer</h3>
            
            <form onSubmit={handleCreateRequest} className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Source Outlet ID</label>
                  <input name="source_outlet_id" type="text" placeholder="UUID" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Destination Outlet ID</label>
                  <input name="destination_outlet_id" type="text" placeholder="UUID" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                </div>
              </div>
              
              <div className="pt-4 border-t border-gray-100">
                <h4 className="text-sm font-semibold mb-2">Item Details</h4>
                <div className="grid grid-cols-2 gap-4 mb-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Material ID (UUID)</label>
                    <input name="material_id" type="text" required className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Quantity</label>
                    <input name="quantity" type="number" step="0.01" required className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Reason</label>
                <textarea name="transfer_reason" rows="2" placeholder="e.g. Low stock during weekend rush" className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500"></textarea>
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
                  Submit Request
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
