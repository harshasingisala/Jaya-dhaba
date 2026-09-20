import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  Building2, 
  Store, 
  Users, 
  Mail, 
  Globe, 
  ChevronRight, 
  CheckCircle2, 
  ArrowRight,
  ShieldCheck,
  CreditCard,
  ChefHat,
  Coffee,
  UtensilsCrossed,
  Activity
} from 'lucide-react';
import api from '../api';

export default function Onboarding() {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [plans, setPlans] = useState([]);
  
  const [formData, setFormData] = useState({
    tenant_name: '',
    subdomain: '',
    admin_email: '',
    plan_tier: '',
    template_type: ''
  });

  const [provisionResult, setProvisionResult] = useState(null);

  useEffect(() => {
    async function loadPlans() {
      try {
        const res = await api.getSaaSPlans();
        if (res && res.plans) {
          setPlans(res.plans);
        }
      } catch (err) {
        console.warn('Could not load plans:', err);
      }
    }
    loadPlans();
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value,
      // Auto-generate subdomain from tenant name if subdomain hasn't been touched
      ...(name === 'tenant_name' && !prev.subdomain ? {
        subdomain: value.toLowerCase().replace(/[^a-z0-9]/g, '-')
      } : {})
    }));
  };

  const handleNext = () => setStep(s => s + 1);
  const handleBack = () => setStep(s => s - 1);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const res = await api.provisionTenant(formData);
      setProvisionResult(res);
      setStep(4); // Success step
    } catch (err) {
      console.error('Provisioning failed:', err);
      setError(err.message || 'Failed to provision tenant. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-heritage-stone flex flex-col items-center justify-center p-4 py-12 font-sans">
      <div className="w-full max-w-4xl bg-white rounded-[2rem] shadow-xl overflow-hidden flex flex-col md:flex-row min-h-[600px] border border-heritage-espresso/10">
        
        {/* Sidebar Sidebar */}
        <div className="w-full md:w-1/3 bg-heritage-espresso p-10 text-white flex flex-col relative overflow-hidden">
          <div className="absolute top-0 left-0 w-full h-full opacity-10">
            <svg viewBox="0 0 100 100" className="w-full h-full" preserveAspectRatio="none">
              <path d="M0,0 L100,100 M100,0 L0,100" stroke="currentColor" strokeWidth="2" />
            </svg>
          </div>
          
          <div className="relative z-10 flex-1">
            <div className="flex items-center gap-2 mb-12">
              <div className="w-8 h-8 rounded bg-heritage-gold flex items-center justify-center">
                <ChefHat size={20} className="text-heritage-espresso" />
              </div>
              <span className="font-serif italic font-bold text-xl tracking-wide">Jaya Dhaba</span>
            </div>
            
            <h2 className="text-3xl font-bold mb-8">Launch your enterprise.</h2>
            
            <div className="space-y-6">
              {[
                { num: 1, title: 'Company Details', desc: 'Name and domain' },
                { num: 2, title: 'Subscription', desc: 'Select your tier' },
                { num: 3, title: 'Configuration', desc: 'Brand template' }
              ].map((s) => (
                <div key={s.num} className={`flex gap-4 items-start ${step >= s.num ? 'opacity-100' : 'opacity-40'}`}>
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center font-bold text-sm shrink-0
                    ${step > s.num ? 'bg-heritage-gold text-heritage-espresso' : 
                      step === s.num ? 'border-2 border-heritage-gold text-heritage-gold' : 'border-2 border-white/30 text-white/50'}`}>
                    {step > s.num ? <CheckCircle2 size={16} /> : s.num}
                  </div>
                  <div>
                    <h3 className="font-bold">{s.title}</h3>
                    <p className="text-sm opacity-70">{s.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Main Content */}
        <div className="w-full md:w-2/3 p-10 flex flex-col">
          {error && (
            <div className="mb-6 p-4 bg-red-50 text-red-700 rounded-xl flex items-center gap-3">
              <Activity size={20} />
              <p className="text-sm font-medium">{error}</p>
            </div>
          )}

          {step === 1 && (
            <div className="flex-1 flex flex-col animate-fade-in">
              <h2 className="text-2xl font-bold text-heritage-espresso mb-2">Tell us about your business</h2>
              <p className="text-gray-500 mb-8">This will be the root of your enterprise hierarchy.</p>
              
              <div className="space-y-6">
                <div>
                  <label className="block text-sm font-bold text-heritage-espresso mb-2 uppercase tracking-wide">Enterprise Name</label>
                  <div className="relative">
                    <Building2 className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" size={20} />
                    <input 
                      type="text" 
                      name="tenant_name"
                      value={formData.tenant_name}
                      onChange={handleChange}
                      placeholder="e.g. Global Foods Inc."
                      className="w-full pl-12 pr-4 py-4 rounded-xl border border-gray-200 focus:border-heritage-gold focus:ring-2 focus:ring-heritage-gold/20 outline-none transition-all font-medium text-lg"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-bold text-heritage-espresso mb-2 uppercase tracking-wide">Subdomain</label>
                  <div className="relative flex items-center">
                    <Globe className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400 z-10" size={20} />
                    <input 
                      type="text" 
                      name="subdomain"
                      value={formData.subdomain}
                      onChange={handleChange}
                      placeholder="global-foods"
                      className="w-full pl-12 pr-32 py-4 rounded-xl border border-gray-200 focus:border-heritage-gold focus:ring-2 focus:ring-heritage-gold/20 outline-none transition-all font-medium text-lg"
                    />
                    <span className="absolute right-4 text-gray-400 font-medium">.jayadhaba.com</span>
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-bold text-heritage-espresso mb-2 uppercase tracking-wide">Admin Email</label>
                  <div className="relative">
                    <Mail className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" size={20} />
                    <input 
                      type="email" 
                      name="admin_email"
                      value={formData.admin_email}
                      onChange={handleChange}
                      placeholder="admin@example.com"
                      className="w-full pl-12 pr-4 py-4 rounded-xl border border-gray-200 focus:border-heritage-gold focus:ring-2 focus:ring-heritage-gold/20 outline-none transition-all font-medium text-lg"
                    />
                  </div>
                </div>
              </div>

              <div className="mt-auto pt-8 flex justify-end">
                <button 
                  onClick={handleNext}
                  disabled={!formData.tenant_name || !formData.subdomain || !formData.admin_email}
                  className="px-8 py-4 bg-heritage-espresso text-white font-bold rounded-xl flex items-center gap-2 hover:bg-heritage-espresso/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  Continue <ArrowRight size={20} />
                </button>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="flex-1 flex flex-col animate-fade-in">
              <h2 className="text-2xl font-bold text-heritage-espresso mb-2">Select a Subscription</h2>
              <p className="text-gray-500 mb-8">Choose the plan that fits your growth trajectory.</p>

              <div className="grid grid-cols-1 gap-4 flex-1">
                {(plans.length > 0 ? plans : [
                  { tier_code: 'starter', name: 'Starter', price_monthly: 49, max_outlets: 1 },
                  { tier_code: 'growth', name: 'Growth', price_monthly: 199, max_outlets: 5 },
                  { tier_code: 'enterprise', name: 'Enterprise', price_monthly: 999, max_outlets: 999 }
                ]).map((plan) => (
                  <div 
                    key={plan.tier_code}
                    onClick={() => setFormData({...formData, plan_tier: plan.tier_code})}
                    className={`relative p-6 rounded-2xl border-2 cursor-pointer transition-all ${
                      formData.plan_tier === plan.tier_code 
                        ? 'border-heritage-gold bg-heritage-gold/5 shadow-md' 
                        : 'border-gray-100 hover:border-heritage-gold/50'
                    }`}
                  >
                    <div className="flex justify-between items-center mb-2">
                      <h3 className="font-bold text-xl text-heritage-espresso">{plan.name}</h3>
                      <div className="text-right">
                        <span className="text-2xl font-black text-heritage-espresso">${plan.price_monthly}</span>
                        <span className="text-sm text-gray-500">/mo</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 text-sm text-gray-600">
                      <span className="flex items-center gap-1"><Store size={16}/> Up to {plan.max_outlets} Outlets</span>
                      {plan.tier_code === 'enterprise' && <span className="flex items-center gap-1 text-heritage-gold"><ShieldCheck size={16}/> API Access</span>}
                    </div>
                    {formData.plan_tier === plan.tier_code && (
                      <div className="absolute -top-3 -right-3 w-8 h-8 bg-heritage-gold rounded-full flex items-center justify-center text-heritage-espresso shadow-lg">
                        <CheckCircle2 size={20} />
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <div className="mt-8 flex justify-between">
                <button 
                  onClick={handleBack}
                  className="px-6 py-4 text-gray-500 font-bold hover:text-heritage-espresso transition-colors"
                >
                  Back
                </button>
                <button 
                  onClick={handleNext}
                  disabled={!formData.plan_tier}
                  className="px-8 py-4 bg-heritage-espresso text-white font-bold rounded-xl flex items-center gap-2 hover:bg-heritage-espresso/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  Continue <ArrowRight size={20} />
                </button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="flex-1 flex flex-col animate-fade-in">
              <h2 className="text-2xl font-bold text-heritage-espresso mb-2">Select a Template</h2>
              <p className="text-gray-500 mb-8">We'll pre-configure your first outlet and menu based on this.</p>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 flex-1">
                {[
                  { id: 'dhaba', name: 'Dhaba', desc: 'Traditional North Indian styling', icon: <ChefHat size={32} /> },
                  { id: 'qsr', name: 'QSR', desc: 'Fast casual & high throughput', icon: <Coffee size={32} /> },
                  { id: 'fine_dining', name: 'Fine Dining', desc: 'Elegant & table-service focused', icon: <UtensilsCrossed size={32} /> }
                ].map((tmpl) => (
                  <div 
                    key={tmpl.id}
                    onClick={() => setFormData({...formData, template_type: tmpl.id})}
                    className={`relative p-6 rounded-2xl border-2 cursor-pointer transition-all flex flex-col items-center text-center ${
                      formData.template_type === tmpl.id 
                        ? 'border-heritage-gold bg-heritage-gold/5 shadow-md' 
                        : 'border-gray-100 hover:border-heritage-gold/50'
                    }`}
                  >
                    <div className={`w-16 h-16 rounded-full flex items-center justify-center mb-4 transition-colors ${
                      formData.template_type === tmpl.id ? 'bg-heritage-gold text-heritage-espresso' : 'bg-gray-100 text-gray-400'
                    }`}>
                      {tmpl.icon}
                    </div>
                    <h3 className="font-bold text-lg text-heritage-espresso mb-1">{tmpl.name}</h3>
                    <p className="text-xs text-gray-500">{tmpl.desc}</p>
                    
                    {formData.template_type === tmpl.id && (
                      <div className="absolute -top-3 -right-3 w-8 h-8 bg-heritage-gold rounded-full flex items-center justify-center text-heritage-espresso shadow-lg">
                        <CheckCircle2 size={20} />
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <div className="mt-8 flex justify-between">
                <button 
                  onClick={handleBack}
                  className="px-6 py-4 text-gray-500 font-bold hover:text-heritage-espresso transition-colors"
                >
                  Back
                </button>
                <button 
                  onClick={handleSubmit}
                  disabled={!formData.template_type || loading}
                  className="px-8 py-4 bg-heritage-espresso text-white font-bold rounded-xl flex items-center gap-2 hover:bg-heritage-espresso/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {loading ? (
                    <div className="w-6 h-6 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  ) : (
                    <>Complete Setup <CheckCircle2 size={20} /></>
                  )}
                </button>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="flex-1 flex flex-col items-center justify-center text-center animate-fade-in">
              <div className="w-24 h-24 bg-green-100 text-green-600 rounded-full flex items-center justify-center mb-6 shadow-xl shadow-green-100">
                <CheckCircle2 size={48} />
              </div>
              <h2 className="text-3xl font-bold text-heritage-espresso mb-2">Tenant Provisioned!</h2>
              <p className="text-gray-500 mb-8 max-w-sm">
                Your enterprise workspace for <strong>{formData.tenant_name}</strong> is ready. 
              </p>
              
              <div className="bg-gray-50 p-6 rounded-2xl w-full max-w-md text-left mb-8 border border-gray-100">
                <div className="flex justify-between py-2 border-b border-gray-200">
                  <span className="text-gray-500 font-medium">Tenant ID</span>
                  <span className="font-mono font-bold text-xs truncate max-w-[200px]" title={provisionResult?.tenant_id}>
                    {provisionResult?.tenant_id || 'new-tenant-id'}
                  </span>
                </div>
                <div className="flex justify-between py-2 border-b border-gray-200">
                  <span className="text-gray-500 font-medium">Default Outlet</span>
                  <span className="font-bold">{provisionResult?.default_outlet_id ? 'Created' : 'Pending'}</span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-gray-500 font-medium">Admin Link</span>
                  <span className="font-bold text-heritage-gold">{formData.subdomain}.jayadhaba.com/admin</span>
                </div>
              </div>

              <button 
                onClick={() => navigate('/admin/login')}
                className="px-10 py-4 bg-heritage-espresso text-white font-bold rounded-xl flex items-center gap-2 hover:bg-heritage-espresso/90 transition-colors shadow-lg shadow-heritage-espresso/20"
              >
                Go to Admin Dashboard <ArrowRight size={20} />
              </button>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
