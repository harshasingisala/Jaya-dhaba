import React, { useState, useEffect } from 'react';
import {
  Building2,
  Palette,
  FileText,
  Save,
  Loader2,
  CheckCircle,
  AlertCircle,
  Receipt,
  Store,
  Shield,
} from 'lucide-react';
import api from '../../../api';

export default function OrganizationSettings() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState(null);

  const [form, setForm] = useState({
    name: 'Jaya Dhaba',
    address: 'East Marredpally, Secunderabad, Telangana 500026',
    phone: '+91 73861 85821',
    gstin: '36AABCU9603R1ZM',
    fssai_lic: '13621014000342',
    app_title: 'Jaya Dhaba OS',
    primary_color: '#D97706',
    secondary_color: '#1E293B',
    receipt_header: 'Welcome to Jaya Dhaba • Traditional Flavors',
    receipt_footer: 'Thank you for dining with us! Please visit again.',
  });

  useEffect(() => {
    async function fetchOrg() {
      setLoading(true);
      try {
        const res = await api.getOrganizationSettings();
        if (res) {
          setForm((prev) => ({
            ...prev,
            name: res.outlet?.name || prev.name,
            address: res.outlet?.address || prev.address,
            phone: res.outlet?.phone || prev.phone,
            gstin: res.outlet?.gstin || prev.gstin,
            fssai_lic: res.outlet?.fssai_lic || prev.fssai_lic,
            app_title: res.branding?.app_title || prev.app_title,
            primary_color: res.branding?.primary_color || prev.primary_color,
            secondary_color: res.branding?.secondary_color || prev.secondary_color,
            receipt_header: res.branding?.receipt_header || prev.receipt_header,
            receipt_footer: res.branding?.receipt_footer || prev.receipt_footer,
          }));
        }
      } catch (err) {
        console.error('Failed to load org settings:', err);
      } finally {
        setLoading(false);
      }
    }
    fetchOrg();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await api.updateOrganizationSettings(form);
      setMsg({ type: 'success', text: 'Organization settings and white-label branding saved!' });
    } catch (err) {
      setMsg({ type: 'error', text: err.message || 'Failed to save settings.' });
    } finally {
      setSaving(false);
      setTimeout(() => setMsg(null), 4000);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <Loader2 size={32} className="text-amber-600 animate-spin" />
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8 animate-fade-in pb-24">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stone-200 pb-5">
        <div>
          <h1 className="text-2xl font-bold text-stone-900 tracking-tight flex items-center gap-2">
            <Building2 className="text-amber-600" />
            Organization & White-Label Settings
          </h1>
          <p className="text-sm text-stone-500 mt-1">
            Configure legal tax registrations, outlet identity, theme colors, and custom receipt headers
          </p>
        </div>
        <div>
          <button
            onClick={handleSave}
            disabled={saving}
            className="flex items-center gap-2 px-5 py-2.5 bg-amber-600 hover:bg-amber-700 text-white rounded-xl text-sm font-semibold shadow-md transition disabled:opacity-50"
          >
            {saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
            {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </div>
      </div>

      {msg && (
        <div
          className={`p-4 rounded-xl text-sm flex items-center gap-2 ${
            msg.type === 'error' ? 'bg-rose-50 text-rose-800 border border-rose-200' : 'bg-emerald-50 text-emerald-800 border border-emerald-200'
          }`}
        >
          {msg.type === 'error' ? <AlertCircle size={18} /> : <CheckCircle size={18} />}
          <span>{msg.text}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left 2 Columns: Settings Forms */}
        <div className="lg:col-span-2 space-y-6">
          {/* Identity & Legal Info */}
          <div className="bg-white border border-stone-200 rounded-2xl p-6 space-y-5 shadow-sm">
            <h2 className="text-base font-bold text-stone-900 flex items-center gap-2 border-b border-stone-100 pb-3">
              <Store className="text-amber-600" size={18} /> Outlet Identity & Tax Registration
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="block text-stone-700 font-semibold mb-1">Outlet Legal Name</label>
                <input
                  type="text"
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-stone-700 font-semibold mb-1">Official Contact Phone</label>
                <input
                  type="text"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-stone-700 font-semibold mb-1">Physical Store Address</label>
                <input
                  type="text"
                  value={form.address}
                  onChange={(e) => setForm({ ...form, address: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-stone-700 font-semibold mb-1">GSTIN Number</label>
                <input
                  type="text"
                  placeholder="36AABCU9603R1ZM"
                  value={form.gstin}
                  onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl font-mono focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-stone-700 font-semibold mb-1">FSSAI License Registration</label>
                <input
                  type="text"
                  placeholder="13621014000342"
                  value={form.fssai_lic}
                  onChange={(e) => setForm({ ...form, fssai_lic: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl font-mono focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
            </div>
          </div>

          {/* White-Label Branding */}
          <div className="bg-white border border-stone-200 rounded-2xl p-6 space-y-5 shadow-sm">
            <h2 className="text-base font-bold text-stone-900 flex items-center gap-2 border-b border-stone-100 pb-3">
              <Palette className="text-amber-600" size={18} /> White-Label Theme & Styling
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="md:col-span-2">
                <label className="block text-stone-700 font-semibold mb-1">Application Brand Title</label>
                <input
                  type="text"
                  value={form.app_title}
                  onChange={(e) => setForm({ ...form, app_title: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-stone-700 font-semibold mb-1">Primary Brand Color</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={form.primary_color}
                    onChange={(e) => setForm({ ...form, primary_color: e.target.value })}
                    className="w-9 h-9 rounded-lg cursor-pointer border border-stone-200 p-0.5"
                  />
                  <input
                    type="text"
                    value={form.primary_color}
                    onChange={(e) => setForm({ ...form, primary_color: e.target.value })}
                    className="w-full px-3 py-2 border border-stone-200 rounded-xl font-mono focus:ring-2 focus:ring-amber-500 focus:outline-none"
                  />
                </div>
              </div>
              <div>
                <label className="block text-stone-700 font-semibold mb-1">Secondary Accent Color</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={form.secondary_color}
                    onChange={(e) => setForm({ ...form, secondary_color: e.target.value })}
                    className="w-9 h-9 rounded-lg cursor-pointer border border-stone-200 p-0.5"
                  />
                  <input
                    type="text"
                    value={form.secondary_color}
                    onChange={(e) => setForm({ ...form, secondary_color: e.target.value })}
                    className="w-full px-3 py-2 border border-stone-200 rounded-xl font-mono focus:ring-2 focus:ring-amber-500 focus:outline-none"
                  />
                </div>
              </div>
              <div className="md:col-span-2">
                <label className="block text-stone-700 font-semibold mb-1">Receipt Header Greeting</label>
                <input
                  type="text"
                  value={form.receipt_header}
                  onChange={(e) => setForm({ ...form, receipt_header: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-stone-700 font-semibold mb-1">Receipt Footer Note</label>
                <input
                  type="text"
                  value={form.receipt_footer}
                  onChange={(e) => setForm({ ...form, receipt_footer: e.target.value })}
                  className="w-full px-3 py-2 border border-stone-200 rounded-xl focus:ring-2 focus:ring-amber-500 focus:outline-none"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Live Thermal Receipt Preview */}
        <div>
          <div className="bg-stone-50 border border-stone-300 rounded-2xl p-5 shadow-sm space-y-3 sticky top-6 font-mono text-xs">
            <div className="flex items-center justify-between border-b border-stone-200 pb-2">
              <span className="font-bold text-stone-700 flex items-center gap-1.5">
                <Receipt size={16} /> Thermal Receipt Preview
              </span>
              <span className="text-[10px] text-stone-400">80mm Paper</span>
            </div>

            {/* Paper simulation */}
            <div className="bg-white p-6 rounded-lg shadow-inner border border-stone-200 text-stone-800 space-y-3">
              <div className="text-center space-y-1">
                <h3 className="text-base font-extrabold uppercase">{form.name}</h3>
                <p className="text-[10px] text-stone-500 leading-tight">{form.address}</p>
                <p className="text-[10px] text-stone-500">Ph: {form.phone}</p>
                {form.gstin && <p className="text-[10px] font-bold text-stone-700">GSTIN: {form.gstin}</p>}
                {form.fssai_lic && <p className="text-[10px] text-stone-500">FSSAI: {form.fssai_lic}</p>}
                <p className="text-[11px] font-semibold text-stone-600 pt-1 italic">{form.receipt_header}</p>
              </div>

              <div className="border-t border-dashed border-stone-400 pt-2 space-y-1">
                <div className="flex justify-between text-[11px]">
                  <span>Order #1042</span>
                  <span>Table 04</span>
                </div>
                <div className="flex justify-between text-[10px] text-stone-400">
                  <span>Cashier: Ramesh K.</span>
                  <span>14:30 IST</span>
                </div>
              </div>

              <div className="border-t border-dashed border-stone-400 pt-2 space-y-1.5 text-[11px]">
                <div className="flex justify-between">
                  <span>1x Butter Chicken (Full)</span>
                  <span>₹420.00</span>
                </div>
                <div className="flex justify-between">
                  <span>3x Butter Naan</span>
                  <span>₹180.00</span>
                </div>
                <div className="flex justify-between">
                  <span>1x Jeera Rice</span>
                  <span>₹160.00</span>
                </div>
              </div>

              <div className="border-t border-dashed border-stone-400 pt-2 space-y-1 text-[11px]">
                <div className="flex justify-between">
                  <span>Subtotal</span>
                  <span>₹760.00</span>
                </div>
                <div className="flex justify-between text-stone-500 text-[10px]">
                  <span>CGST (2.5%)</span>
                  <span>₹19.00</span>
                </div>
                <div className="flex justify-between text-stone-500 text-[10px]">
                  <span>SGST (2.5%)</span>
                  <span>₹19.00</span>
                </div>
                <div className="flex justify-between font-extrabold text-sm pt-1 border-t border-stone-200">
                  <span>TOTAL PAID</span>
                  <span>₹798.00</span>
                </div>
              </div>

              <div className="border-t border-dashed border-stone-400 pt-3 text-center text-[10px] text-stone-500 italic">
                {form.receipt_footer}
              </div>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}
