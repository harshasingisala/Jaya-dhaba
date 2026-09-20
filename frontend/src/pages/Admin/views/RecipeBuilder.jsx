import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  UtensilsCrossed,
  ChefHat,
  Plus,
  Trash2,
  RefreshCw,
  Search,
  DollarSign,
  TrendingUp,
  Scale,
  Sparkles,
  Layers,
  History,
  CheckCircle,
  AlertCircle,
  X,
  PieChart
} from 'lucide-react';
import api from '../../../api';

export default function RecipeBuilder() {
  const [activeTab, setActiveTab] = useState('recipes'); // 'recipes' | 'matrix'
  const [loading, setLoading] = useState(true);
  const [recipes, setRecipes] = useState([]);
  const [menuItems, setMenuItems] = useState([]);
  const [rawMaterials, setRawMaterials] = useState([]);
  const [menuMatrix, setMenuMatrix] = useState([]);
  const [selectedRecipe, setSelectedRecipe] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');

  // Recipe Form Modal
  const [showEditor, setShowEditor] = useState(false);
  const [editorForm, setEditorForm] = useState({
    menu_item_id: '',
    portion_size_id: '',
    yield_quantity: 1,
    instructions: '',
    items: [],
  });

  const [notification, setNotification] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [rcps, mItems, mats, matrix] = await Promise.all([
        api.getRecipes().catch(() => []),
        api.getMenu().catch(() => []),
        api.getRawMaterials().catch(() => []),
        api.getMenuEngineering().catch(() => []),
      ]);
      setRecipes(Array.isArray(rcps) ? rcps : []);
      // Menu items might be an array or { items: [] } or categorized
      let flatItems = [];
      if (Array.isArray(mItems)) {
        flatItems = mItems;
      } else if (mItems && Array.isArray(mItems.items)) {
        flatItems = mItems.items;
      } else if (mItems && typeof mItems === 'object') {
        Object.values(mItems).forEach((val) => {
          if (Array.isArray(val)) flatItems.push(...val);
        });
      }
      setMenuItems(flatItems);
      setRawMaterials(Array.isArray(mats) ? mats : []);
      setMenuMatrix(Array.isArray(matrix) ? matrix : []);
    } catch (err) {
      console.error('[RecipeBuilder] Load error:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleOpenNewRecipe = () => {
    setEditorForm({
      menu_item_id: menuItems[0]?.id || '',
      portion_size_id: '',
      yield_quantity: 1,
      instructions: '',
      items: [
        {
          raw_material_id: rawMaterials[0]?.id || '',
          quantity: 100,
          unit: 'g',
          wastage_pct: 0,
        },
      ],
    });
    setShowEditor(true);
  };

  const handleAddItemRow = () => {
    setEditorForm((prev) => ({
      ...prev,
      items: [
        ...prev.items,
        {
          raw_material_id: rawMaterials[0]?.id || '',
          quantity: 100,
          unit: 'g',
          wastage_pct: 0,
        },
      ],
    }));
  };

  const handleRemoveItemRow = (index) => {
    setEditorForm((prev) => ({
      ...prev,
      items: prev.items.filter((_, i) => i !== index),
    }));
  };

  const handleItemChange = (index, field, value) => {
    setEditorForm((prev) => {
      const next = [...prev.items];
      next[index] = { ...next[index], [field]: value };
      return { ...prev, items: next };
    });
  };

  const calculatePreviewCost = () => {
    let total = 0;
    editorForm.items.forEach((item) => {
      const mat = rawMaterials.find((m) => m.id === item.raw_material_id);
      if (mat) {
        const costPerBase = Number(mat.current_cost || 0);
        let qtyInBase = Number(item.quantity || 0);
        if (item.unit === 'g' && mat.base_unit === 'kg') qtyInBase /= 1000;
        if (item.unit === 'ml' && mat.base_unit === 'l') qtyInBase /= 1000;
        const wastageMult = 1 + Number(item.wastage_pct || 0) / 100;
        total += qtyInBase * wastageMult * costPerBase;
      }
    });
    return total;
  };

  const handleSaveRecipe = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        menu_item_id: editorForm.menu_item_id,
        portion_size_id: editorForm.portion_size_id || null,
        yield_quantity: Number(editorForm.yield_quantity || 1),
        instructions: editorForm.instructions,
        items: editorForm.items.map((it) => ({
          raw_material_id: it.raw_material_id,
          quantity: Number(it.quantity || 0),
          unit: it.unit,
          wastage_pct: Number(it.wastage_pct || 0),
        })),
      };
      await api.createRecipe(payload);
      setShowEditor(false);
      setNotification({ type: 'success', text: 'Recipe and BOM successfully versioned.' });
      loadData();
    } catch (err) {
      setNotification({ type: 'error', text: err.message || 'Failed to save recipe.' });
    }
  };

  const filteredRecipes = recipes.filter((r) => {
    const itemName = r.menu_item?.name || '';
    return itemName.toLowerCase().includes(searchQuery.toLowerCase());
  });

  return (
    <div className="space-y-8 animate-fadeIn pb-12">
      {/* HEADER */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-heritage-espresso tracking-tight flex items-center gap-3">
            <UtensilsCrossed className="text-heritage-gold" size={32} />
            Recipe Studio & Food Costing
          </h1>
          <p className="text-xs uppercase tracking-[0.25em] text-heritage-espresso/60 font-bold mt-1">
            Bill of Materials (BOM) • Portion Costing • Menu Engineering Matrix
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
            onClick={handleOpenNewRecipe}
            className="px-5 py-2.5 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider hover:bg-heritage-espresso/90 transition-all flex items-center gap-2 shadow-lg shadow-heritage-espresso/10"
          >
            <Plus size={16} />
            New Recipe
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

      {/* NAVIGATION TABS */}
      <div className="bg-white rounded-2xl border border-heritage-espresso/10 p-2 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div className="flex items-center gap-1">
          <button
            onClick={() => setActiveTab('recipes')}
            className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all ${
              activeTab === 'recipes'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
            }`}
          >
            <ChefHat size={14} />
            Active Recipes ({recipes.length})
          </button>
          <button
            onClick={() => setActiveTab('matrix')}
            className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-wider flex items-center gap-2 transition-all ${
              activeTab === 'matrix'
                ? 'bg-heritage-espresso text-white shadow-md'
                : 'text-heritage-espresso/60 hover:text-heritage-espresso hover:bg-heritage-stone/40'
            }`}
          >
            <PieChart size={14} />
            Menu Engineering Matrix
          </button>
        </div>

        {activeTab === 'recipes' && (
          <div className="relative min-w-[260px]">
            <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-heritage-espresso/40" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search dish or recipe..."
              className="w-full pl-9 pr-4 py-2 bg-heritage-stone/30 border border-heritage-espresso/10 rounded-xl text-xs text-heritage-espresso placeholder-heritage-espresso/40 focus:outline-none focus:border-heritage-espresso focus:bg-white"
            />
          </div>
        )}
      </div>

      {/* ACTIVE RECIPES TAB */}
      {activeTab === 'recipes' && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredRecipes.length === 0 ? (
            <div className="col-span-full bg-white rounded-3xl p-12 text-center border border-heritage-espresso/10">
              <ChefHat size={40} className="mx-auto text-heritage-espresso/30 mb-3" />
              <h3 className="text-base font-bold text-heritage-espresso">No recipes configured yet</h3>
              <p className="text-xs text-heritage-espresso/50 mt-1 max-w-md mx-auto">
                Create a Bill of Materials for your signature dishes to unlock real-time food costing and automated FEFO batch depletion.
              </p>
              <button
                onClick={handleOpenNewRecipe}
                className="mt-4 px-4 py-2 bg-heritage-espresso text-white rounded-xl text-xs font-black uppercase tracking-wider"
              >
                Create Recipe
              </button>
            </div>
          ) : (
            filteredRecipes.map((rcp) => {
              const sellPrice = Number(rcp.menu_item?.price || 0);
              const cost = Number(rcp.calculated_cost || 0);
              const foodCostPct = sellPrice > 0 ? ((cost / sellPrice) * 100).toFixed(1) : 0;
              const margin = sellPrice - cost;

              return (
                <div
                  key={rcp.id}
                  className="bg-white rounded-3xl border border-heritage-espresso/10 p-5 shadow-sm hover:shadow-md transition-all flex flex-col justify-between group"
                >
                  <div>
                    <div className="flex items-start justify-between">
                      <div>
                        <span className="text-[10px] font-mono font-black uppercase tracking-wider text-heritage-gold">
                          Version {rcp.version}
                        </span>
                        <h3 className="text-base font-black text-heritage-espresso tracking-tight mt-0.5">
                          {rcp.menu_item?.name || 'Dish Recipe'}
                        </h3>
                      </div>
                      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-emerald-100 text-emerald-800 border border-emerald-200">
                        Active
                      </span>
                    </div>

                    <div className="mt-4 grid grid-cols-3 gap-2 bg-heritage-stone/30 rounded-2xl p-3 text-center">
                      <div>
                        <span className="text-[9px] font-black uppercase tracking-wider text-heritage-espresso/50">
                          Recipe Cost
                        </span>
                        <div className="text-sm font-black text-heritage-espresso mt-0.5">₹{cost.toFixed(2)}</div>
                      </div>
                      <div>
                        <span className="text-[9px] font-black uppercase tracking-wider text-heritage-espresso/50">
                          Selling Price
                        </span>
                        <div className="text-sm font-black text-heritage-espresso mt-0.5">₹{sellPrice.toFixed(2)}</div>
                      </div>
                      <div>
                        <span className="text-[9px] font-black uppercase tracking-wider text-heritage-espresso/50">
                          Food Cost %
                        </span>
                        <div
                          className={`text-sm font-black mt-0.5 ${
                            Number(foodCostPct) > 35 ? 'text-red-600' : 'text-emerald-700'
                          }`}
                        >
                          {foodCostPct}%
                        </div>
                      </div>
                    </div>

                    {/* BOM PREVIEW */}
                    <div className="mt-4 space-y-1.5">
                      <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/40">
                        Ingredients ({(rcp.items || []).length})
                      </span>
                      <div className="space-y-1 max-h-36 overflow-y-auto text-xs">
                        {(rcp.items || []).map((it, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between text-heritage-espresso/80 py-0.5 border-b border-heritage-espresso/5 text-[11px]"
                          >
                            <span className="font-medium">{it.raw_material?.name || 'Ingredient'}</span>
                            <span className="font-mono font-bold text-heritage-espresso">
                              {Number(it.quantity).toFixed(2)} {it.unit}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="mt-5 pt-3 border-t border-heritage-espresso/10 flex items-center justify-between text-xs">
                    <span className="text-heritage-espresso/60 font-medium">Margin: ₹{margin.toFixed(2)}</span>
                    <button
                      onClick={() => {
                        setEditorForm({
                          menu_item_id: rcp.menu_item_id,
                          portion_size_id: rcp.portion_size_id || '',
                          yield_quantity: rcp.yield_quantity || 1,
                          instructions: rcp.instructions || '',
                          items: (rcp.items || []).map((it) => ({
                            raw_material_id: it.raw_material_id,
                            quantity: it.quantity,
                            unit: it.unit,
                            wastage_pct: it.wastage_pct || 0,
                          })),
                        });
                        setShowEditor(true);
                      }}
                      className="px-3 py-1.5 bg-heritage-stone text-heritage-espresso font-black uppercase text-[10px] tracking-wider rounded-xl hover:bg-heritage-gold/20 transition-all"
                    >
                      Update / Reversion
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* MENU ENGINEERING MATRIX TAB */}
      {activeTab === 'matrix' && (
        <div className="space-y-6">
          <div className="bg-white rounded-3xl p-6 border border-heritage-espresso/10 shadow-sm">
            <h3 className="text-base font-black text-heritage-espresso tracking-tight mb-2">
              Boston Consulting Group (BCG) Menu Matrix
            </h3>
            <p className="text-xs text-heritage-espresso/60">
              Categorizes dishes by Profitability (Contribution Margin) and Popularity (Order Volume) to optimize menu pricing and item placement.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-6">
              <div className="bg-emerald-50/70 border border-emerald-200 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-black uppercase tracking-wider text-emerald-800 flex items-center gap-1.5">
                    ⭐ Stars (High Margin, High Popularity)
                  </span>
                </div>
                <p className="text-[11px] text-emerald-700 mt-1">Maintain strict specs; promote heavily.</p>
                <div className="mt-3 space-y-1.5 text-xs">
                  {menuMatrix
                    .filter((m) => m.category === 'Star')
                    .map((item, i) => (
                      <div key={i} className="flex justify-between py-1 border-b border-emerald-100 font-bold text-emerald-900">
                        <span>{item.name}</span>
                        <span>₹{Number(item.margin || 0).toFixed(2)} margin</span>
                      </div>
                    ))}
                  {menuMatrix.filter((m) => m.category === 'Star').length === 0 && (
                    <div className="text-[11px] text-emerald-600/60 py-2">No star dishes detected yet.</div>
                  )}
                </div>
              </div>

              <div className="bg-blue-50/70 border border-blue-200 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-black uppercase tracking-wider text-blue-800 flex items-center gap-1.5">
                    🐴 Plowhorses (Low Margin, High Popularity)
                  </span>
                </div>
                <p className="text-[11px] text-blue-700 mt-1">Consider price increase or recipe cost reduction.</p>
                <div className="mt-3 space-y-1.5 text-xs">
                  {menuMatrix
                    .filter((m) => m.category === 'Plowhorse')
                    .map((item, i) => (
                      <div key={i} className="flex justify-between py-1 border-b border-blue-100 font-bold text-blue-900">
                        <span>{item.name}</span>
                        <span>₹{Number(item.margin || 0).toFixed(2)} margin</span>
                      </div>
                    ))}
                  {menuMatrix.filter((m) => m.category === 'Plowhorse').length === 0 && (
                    <div className="text-[11px] text-blue-600/60 py-2">No plowhorse dishes detected yet.</div>
                  )}
                </div>
              </div>

              <div className="bg-amber-50/70 border border-amber-200 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-black uppercase tracking-wider text-amber-800 flex items-center gap-1.5">
                    🧩 Puzzles (High Margin, Low Popularity)
                  </span>
                </div>
                <p className="text-[11px] text-amber-700 mt-1">Reposition on menu, rename, or train servers to upsell.</p>
                <div className="mt-3 space-y-1.5 text-xs">
                  {menuMatrix
                    .filter((m) => m.category === 'Puzzle')
                    .map((item, i) => (
                      <div key={i} className="flex justify-between py-1 border-b border-amber-100 font-bold text-amber-900">
                        <span>{item.name}</span>
                        <span>₹{Number(item.margin || 0).toFixed(2)} margin</span>
                      </div>
                    ))}
                  {menuMatrix.filter((m) => m.category === 'Puzzle').length === 0 && (
                    <div className="text-[11px] text-amber-600/60 py-2">No puzzle dishes detected yet.</div>
                  )}
                </div>
              </div>

              <div className="bg-red-50/70 border border-red-200 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-black uppercase tracking-wider text-red-800 flex items-center gap-1.5">
                    🐕 Dogs (Low Margin, Low Popularity)
                  </span>
                </div>
                <p className="text-[11px] text-red-700 mt-1">Consider discontinuing or major revamp.</p>
                <div className="mt-3 space-y-1.5 text-xs">
                  {menuMatrix
                    .filter((m) => m.category === 'Dog')
                    .map((item, i) => (
                      <div key={i} className="flex justify-between py-1 border-b border-red-100 font-bold text-red-900">
                        <span>{item.name}</span>
                        <span>₹{Number(item.margin || 0).toFixed(2)} margin</span>
                      </div>
                    ))}
                  {menuMatrix.filter((m) => m.category === 'Dog').length === 0 && (
                    <div className="text-[11px] text-red-600/60 py-2">No dog dishes detected.</div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* RECIPE BUILDER MODAL */}
      <AnimatePresence>
        {showEditor && (
          <div className="fixed inset-0 z-50 bg-heritage-espresso/40 backdrop-blur-sm flex items-center justify-center p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-white rounded-3xl p-6 max-w-3xl w-full border border-heritage-espresso/15 shadow-2xl space-y-5 text-xs max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between border-b border-heritage-espresso/10 pb-3">
                <div>
                  <h3 className="text-lg font-black text-heritage-espresso tracking-tight">Recipe & BOM Studio</h3>
                  <p className="text-[11px] text-heritage-espresso/60">
                    Defines exact raw material consumption per portion.
                  </p>
                </div>
                <button onClick={() => setShowEditor(false)} className="text-heritage-espresso/40 hover:text-heritage-espresso">
                  <X size={20} />
                </button>
              </div>

              <form onSubmit={handleSaveRecipe} className="space-y-5">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="font-bold text-heritage-espresso/70">Menu Item *</label>
                    <select
                      required
                      value={editorForm.menu_item_id}
                      onChange={(e) => setEditorForm({ ...editorForm, menu_item_id: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    >
                      {menuItems.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name} (₹{Number(item.price || 0).toFixed(2)})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="font-bold text-heritage-espresso/70">Yield Quantity (Portions)</label>
                    <input
                      type="number"
                      step="0.1"
                      min="0.1"
                      value={editorForm.yield_quantity}
                      onChange={(e) => setEditorForm({ ...editorForm, yield_quantity: e.target.value })}
                      className="w-full mt-1 p-2.5 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-xl font-medium focus:outline-none focus:border-heritage-espresso"
                    />
                  </div>
                </div>

                {/* INGREDIENTS TABLE */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="font-black uppercase tracking-wider text-[10px] text-heritage-espresso/60">
                      Bill of Materials (BOM)
                    </label>
                    <button
                      type="button"
                      onClick={handleAddItemRow}
                      className="px-3 py-1 bg-heritage-stone text-heritage-espresso font-black uppercase text-[10px] tracking-wider rounded-lg hover:bg-heritage-gold/20 flex items-center gap-1"
                    >
                      <Plus size={12} />
                      Add Ingredient
                    </button>
                  </div>

                  <div className="border border-heritage-espresso/10 rounded-2xl overflow-hidden">
                    <table className="w-full text-left">
                      <thead className="bg-heritage-stone/40 text-heritage-espresso/60 text-[10px] uppercase tracking-wider border-b border-heritage-espresso/10">
                        <tr>
                          <th className="py-2.5 px-3 font-black">Raw Material</th>
                          <th className="py-2.5 px-3 font-black">Quantity</th>
                          <th className="py-2.5 px-3 font-black">Unit</th>
                          <th className="py-2.5 px-3 font-black">Wastage %</th>
                          <th className="py-2.5 px-3 font-black text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-heritage-espresso/5">
                        {editorForm.items.map((row, idx) => (
                          <tr key={idx}>
                            <td className="p-2">
                              <select
                                value={row.raw_material_id}
                                onChange={(e) => handleItemChange(idx, 'raw_material_id', e.target.value)}
                                className="w-full p-2 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-lg text-xs"
                              >
                                {rawMaterials.map((m) => (
                                  <option key={m.id} value={m.id}>
                                    {m.name} ({m.base_unit})
                                  </option>
                                ))}
                              </select>
                            </td>
                            <td className="p-2">
                              <input
                                type="number"
                                step="0.001"
                                min="0.001"
                                value={row.quantity}
                                onChange={(e) => handleItemChange(idx, 'quantity', e.target.value)}
                                className="w-24 p-2 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-lg text-xs"
                              />
                            </td>
                            <td className="p-2">
                              <select
                                value={row.unit}
                                onChange={(e) => handleItemChange(idx, 'unit', e.target.value)}
                                className="w-20 p-2 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-lg text-xs"
                              >
                                <option value="g">g</option>
                                <option value="kg">kg</option>
                                <option value="ml">ml</option>
                                <option value="l">l</option>
                                <option value="pcs">pcs</option>
                              </select>
                            </td>
                            <td className="p-2">
                              <input
                                type="number"
                                step="0.1"
                                min="0"
                                max="100"
                                value={row.wastage_pct}
                                onChange={(e) => handleItemChange(idx, 'wastage_pct', e.target.value)}
                                className="w-20 p-2 bg-heritage-stone/30 border border-heritage-espresso/15 rounded-lg text-xs"
                              />
                            </td>
                            <td className="p-2 text-right">
                              <button
                                type="button"
                                onClick={() => handleRemoveItemRow(idx)}
                                className="p-1.5 text-red-600 hover:bg-red-50 rounded-lg"
                              >
                                <Trash2 size={14} />
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* COST PREVIEW */}
                <div className="bg-heritage-stone/30 rounded-2xl p-4 flex items-center justify-between">
                  <div>
                    <span className="text-[10px] font-black uppercase tracking-wider text-heritage-espresso/50">
                      Calculated BOM Cost Preview
                    </span>
                    <div className="text-xl font-black text-heritage-espresso mt-0.5">
                      ₹{calculatePreviewCost().toFixed(2)}
                    </div>
                  </div>
                  <span className="text-[11px] text-heritage-espresso/60 font-medium">
                    Auto-adjusted for yield & ingredient wastage
                  </span>
                </div>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowEditor(false)}
                    className="px-4 py-2 border border-heritage-espresso/15 rounded-xl text-heritage-espresso font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2 bg-heritage-espresso text-white rounded-xl font-black uppercase tracking-wider"
                  >
                    Version & Activate Recipe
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
