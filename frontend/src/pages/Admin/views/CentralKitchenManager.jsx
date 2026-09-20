import React, { useState, useEffect } from 'react';
import { ChefHat, Search, Plus, Calendar, Settings, CheckCircle } from 'lucide-react';
import api from '../../../api';
import { useEnterprise } from '../../../context/EnterpriseContext';
import { useToast } from '../../../context/ToastContext';

export default function CentralKitchenManager() {
  const { activeContext } = useEnterprise();
  const { showToast } = useToast();
  
  const [batches, setBatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);

  useEffect(() => {
    fetchBatches();
  }, [activeContext]);

  const fetchBatches = async () => {
    setLoading(true);
    try {
      const data = await api.listCKBatches();
      setBatches(data.batches || []);
    } catch (err) {
      showToast('Failed to load production batches', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleAddSubmit = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    const data = Object.fromEntries(formData.entries());
    
    try {
      await api.createCKBatch({
        recipe_id: data.recipe_id,
        planned_quantity: parseFloat(data.planned_quantity),
        start_time: data.start_time || null,
        end_time: data.end_time || null,
        notes: data.notes
      });
      showToast('Production batch planned successfully', 'success');
      setShowAddModal(false);
      fetchBatches();
    } catch (err) {
      showToast(err.message || 'Failed to plan production batch', 'error');
    }
  };

  const filtered = batches.filter(b => 
    b.batch_number?.toLowerCase().includes(search.toLowerCase()) ||
    b.recipe_name?.toLowerCase().includes(search.toLowerCase())
  );

  const getStatusColor = (status) => {
    switch (status) {
      case 'planned': return 'bg-gray-100 text-gray-800';
      case 'in_progress': return 'bg-blue-100 text-blue-800';
      case 'completed': return 'bg-green-100 text-green-800';
      case 'cancelled': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <ChefHat className="w-6 h-6 text-amber-600" />
            Central Production
          </h2>
          <p className="text-gray-500 mt-1">Manage Central Kitchen production plans and batches</p>
        </div>
        
        <div className="flex items-center gap-4 w-full sm:w-auto">
          <div className="relative flex-1 sm:w-64">
            <Search className="w-5 h-5 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search batches..."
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
            Plan Production
          </button>
        </div>
      </div>

      {loading ? (
        <div className="flex justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-amber-600"></div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filtered.map(batch => (
            <div key={batch.id} className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden hover:shadow-md transition-shadow">
              <div className="p-6">
                <div className="flex justify-between items-start mb-4">
                  <div>
                    <h3 className="text-lg font-bold text-gray-900">{batch.recipe_name || 'Unknown Recipe'}</h3>
                    <div className="text-sm font-mono text-gray-500 mt-1">{batch.batch_number || batch.id.split('-')[0].toUpperCase()}</div>
                  </div>
                  <span className={`px-2.5 py-1 text-xs font-semibold rounded-full capitalize ${getStatusColor(batch.status)}`}>
                    {batch.status?.replace('_', ' ')}
                  </span>
                </div>

                <div className="space-y-3 text-sm text-gray-600 mb-4">
                  <div className="flex items-center justify-between">
                    <span className="text-gray-500">Planned Quantity</span>
                    <span className="font-medium text-gray-900">{parseFloat(batch.planned_quantity || 0).toFixed(2)} units</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-gray-500">Actual Yield</span>
                    <span className="font-medium text-gray-900">{parseFloat(batch.actual_yield || 0).toFixed(2)} units</span>
                  </div>
                </div>

                {batch.notes && (
                  <div className="text-sm text-gray-500 bg-gray-50 p-3 rounded-lg border border-gray-100 italic">
                    "{batch.notes}"
                  </div>
                )}
              </div>
              <div className="bg-gray-50 px-6 py-3 border-t border-gray-100 flex justify-end gap-2">
                <button className="text-sm text-amber-600 font-medium hover:text-amber-700 flex items-center gap-1">
                  <Settings className="w-4 h-4" /> Manage
                </button>
              </div>
            </div>
          ))}
          {filtered.length === 0 && (
            <div className="col-span-full py-12 text-center text-gray-500 bg-white rounded-xl border border-gray-200 shadow-sm">
              <ChefHat className="w-12 h-12 text-gray-300 mx-auto mb-4" />
              <p>No production batches found.</p>
            </div>
          )}
        </div>
      )}

      {/* Add Batch Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl max-w-md w-full p-6">
            <h3 className="text-xl font-bold mb-4">Plan Production Batch</h3>
            <form onSubmit={handleAddSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Recipe ID (UUID)</label>
                <input name="recipe_id" type="text" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Planned Quantity</label>
                <input name="planned_quantity" type="number" step="0.01" required className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Start Time</label>
                  <input name="start_time" type="datetime-local" className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">End Time</label>
                  <input name="end_time" type="datetime-local" className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-amber-500" />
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
                  Plan Batch
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
