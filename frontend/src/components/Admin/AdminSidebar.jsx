import React, { useEffect, useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { 
  LayoutDashboard, 
  ShoppingBag, 
  UtensilsCrossed, 
  Users, 
  PieChart, 
  Settings, 
  LogOut,
  ChevronRight,
  Mail,
  X,
  TrendingUp,
  BarChart3,
  QrCode,
  Receipt,
  Package,
  ChefHat,
  Truck,
  ClipboardCheck,
  Award,
  Tag,
  UserCheck,
  Building2,
  Building,
  Store,
  Briefcase,
  DollarSign,
  Monitor,
  ShieldAlert,
  Sparkles,
  Webhook,
  CreditCard
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import api from '../../api';
import { useEnterprise } from '../../context/EnterpriseContext';

const NavItem = ({ icon, label, path, active, onClick, badge }) => (
  <button 
    onClick={() => onClick(path)}
    className={`w-full flex items-center justify-between p-4 rounded-[2rem] transition-all duration-300 group ${
      active 
        ? 'bg-heritage-espresso text-white shadow-xl scale-[1.02]' 
        : 'text-heritage-espresso/60 hover:bg-white hover:text-heritage-espresso hover:shadow-md'
    }`}
  >
    <div className="flex items-center gap-4">
      <div className={`w-9 h-9 rounded-2xl flex items-center justify-center transition-colors shrink-0 ${active ? 'bg-heritage-gold text-heritage-espresso' : 'bg-heritage-stone group-hover:bg-heritage-gold/20'}`}>
        {icon}
      </div>
      <span className="text-[10px] font-black uppercase tracking-[0.3em]">{label}</span>
      {badge > 0 && (
        <span className={`min-w-6 h-6 px-2 rounded-full inline-flex items-center justify-center text-[9px] font-black ${active ? 'bg-white text-heritage-espresso' : 'bg-heritage-gold text-heritage-espresso'}`}>
          {badge}
        </span>
      )}
    </div>
    {active && <ChevronRight size={14} className="animate-pulse shrink-0" />}
  </button>
);

export default function AdminSidebar({ mobileOpen, setMobileOpen }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { logout, user } = useAuth();
  const [unreadInbox, setUnreadInbox] = useState(0);
  const { hierarchy, scopeLevel: viewLevel, switchContext } = useEnterprise();

  async function loadUnreadInbox() {
    try {
      const payload = await api.getContactSubmissions();
      setUnreadInbox(Number(payload?.unread || 0));
    } catch (err) {
      if (import.meta.env.DEV) console.warn('Inbox badge unavailable:', err);
    }
  }

  useEffect(() => {
    loadUnreadInbox();
    const handler = () => loadUnreadInbox();
    window.addEventListener('rt:contact', handler);
    const timer = window.setInterval(loadUnreadInbox, 60000);
    return () => {
      window.removeEventListener('rt:contact', handler);
      window.clearInterval(timer);
    };
  }, []);

  // Determine what level of the hierarchy the user is allowed to see based on role
  // For now, owner role gets enterprise views.
  const isOwner = user?.role === 'owner';

  const menuItems = [
    // Enterprise Level
    { icon: <Building2 size={18} />, label: 'Command Center', path: '/admin/enterprise', level: 'enterprise', role: 'owner' },
    
    // Outlet Level (Core POS)
    { icon: <LayoutDashboard size={18} />, label: 'Overview', path: '/admin', level: 'outlet' },
    { icon: <Receipt size={18} />, label: 'Counter POS', path: '/admin/pos', level: 'outlet' },
    { icon: <TrendingUp size={18} />, label: 'Revenue Center', path: '/admin/revenue', level: 'outlet' },
    { icon: <BarChart3 size={18} />, label: 'Reports', path: '/admin/reports', level: 'outlet' },
    { icon: <Mail size={18} />, label: 'Inbox', path: '/admin/inbox', badge: unreadInbox, level: 'outlet' },
    { icon: <ShoppingBag size={18} />, label: 'Live Orders', path: '/admin/orders', level: 'outlet' },
    { icon: <UserCheck size={18} />, label: 'Customer 360', path: '/admin/customers', level: 'outlet' },
    { icon: <Award size={18} />, label: 'Loyalty & Tiers', path: '/admin/loyalty', level: 'outlet' },
    { icon: <Tag size={18} />, label: 'Campaigns', path: '/admin/campaigns', level: 'outlet' },
    { icon: <TrendingUp size={18} />, label: 'Growth & RFM', path: '/admin/growth', level: 'outlet' },
    { icon: <QrCode size={18} />, label: 'Tables & QR', path: '/admin/tables', level: 'outlet' },
    { icon: <UtensilsCrossed size={18} />, label: 'The Menu', path: '/admin/menu', level: 'outlet' },
    { icon: <Package size={18} />, label: 'Stock & Batches', path: '/admin/inventory', level: 'outlet' },
    { icon: <ChefHat size={18} />, label: 'Recipe Studio', path: '/admin/recipes', level: 'outlet' },
    { icon: <Truck size={18} />, label: 'Procurement', path: '/admin/procurement', level: 'outlet' },
    { icon: <ClipboardCheck size={18} />, label: 'Stock Audits', path: '/admin/stock-counts', level: 'outlet' },
    { icon: <Users size={18} />, label: 'Reservations', path: '/admin/reservations', level: 'outlet' },
    { icon: <Briefcase size={18} />, label: 'Workforce & Tasks', path: '/admin/workforce', level: 'outlet' },
    { icon: <DollarSign size={18} />, label: 'Financial CC & EOD', path: '/admin/finance', level: 'outlet' },
    { icon: <Monitor size={18} />, label: 'Hardware Fleet', path: '/admin/fleet', level: 'outlet' },
    { icon: <ShieldAlert size={18} />, label: 'Audit & Alerts', path: '/admin/audit', level: 'outlet' },
    { icon: <Building2 size={18} />, label: 'Org & Branding', path: '/admin/organization', level: 'outlet' },
    { icon: <Sparkles size={18} />, label: 'JayaAI Copilot', path: '/admin/copilot', level: 'outlet' },
    { icon: <Webhook size={18} />, label: 'Integrations & Hub', path: '/admin/integrations', level: 'outlet' },
    { icon: <CreditCard size={18} />, label: 'Subscription & Quotas', path: '/admin/subscription', level: 'outlet' },
    { icon: <PieChart size={18} />, label: 'Intelligence', path: '/admin/analytics', level: 'outlet' },
    { icon: <Settings size={18} />, label: 'Operations', path: '/admin/settings', level: 'outlet' },
  ];

  const visibleMenuItems = menuItems.filter(item => {
    if (item.level === 'enterprise' && (!isOwner || viewLevel !== 'enterprise')) return false;
    if (item.level === 'outlet' && viewLevel !== 'outlet') return false;
    return true;
  });

  const handleNav = (path) => {
    navigate(path);
    if (setMobileOpen) setMobileOpen(false);
  };

  const handleLogout = () => {
    logout();
    if (setMobileOpen) setMobileOpen(false);
    navigate('/admin/login', { replace: true });
  };

  const sidebarContent = (
    <div className="h-full flex flex-col min-h-0 bg-heritage-stone/95 backdrop-blur-xl border-r border-heritage-espresso/5 p-6 overflow-hidden">
      {/* BRANDING */}
      <div className="mb-6 px-2 flex justify-between items-center group shrink-0">
         <div className="flex items-center gap-4 cursor-pointer" onClick={() => handleNav('/')}>
            <div className="w-10 h-10 bg-heritage-espresso rounded-2xl flex items-center justify-center text-heritage-gold shadow-lg group-hover:rotate-12 transition-transform shrink-0">
               <span className="font-serif italic text-2xl">J</span>
            </div>
            <div>
               <h1 className="text-2xl font-serif italic text-heritage-espresso leading-none">Jaya Dhaba</h1>
               <p className="text-[8px] font-black uppercase tracking-[0.4em] text-heritage-espresso/20">Control Suite</p>
            </div>
         </div>
         {setMobileOpen && (
           <button onClick={() => setMobileOpen(false)} className="lg:hidden text-heritage-espresso/20 hover:text-heritage-espresso p-2">
             <X size={20} />
           </button>
         )}
      </div>

      {/* CONTEXT SWITCHER */}
      {isOwner && (
        <div className="mb-6 px-2 shrink-0">
          <div className="flex items-center gap-2 p-1 bg-white rounded-[2rem] border border-heritage-espresso/10">
            <button 
              onClick={() => { switchContext('enterprise', {}); handleNav('/admin/enterprise'); }}
              className={`flex-1 flex items-center justify-center gap-2 py-2 px-3 rounded-[1.5rem] transition-colors ${viewLevel === 'enterprise' ? 'bg-heritage-espresso text-white' : 'text-heritage-espresso/60 hover:bg-heritage-stone'}`}
            >
              <Building2 size={14} />
              <span className="text-[9px] font-black uppercase tracking-wider">Enterprise</span>
            </button>
            <button 
              onClick={() => { 
                 const firstOutlet = hierarchy?.groups?.[0]?.brands?.[0]?.outlets?.[0];
                 switchContext('outlet', { outlet: firstOutlet || { id: '00000000-0000-0000-0000-000000000004' } }); 
                 handleNav('/admin'); 
              }}
              className={`flex-1 flex items-center justify-center gap-2 py-2 px-3 rounded-[1.5rem] transition-colors ${viewLevel === 'outlet' ? 'bg-heritage-espresso text-white' : 'text-heritage-espresso/60 hover:bg-heritage-stone'}`}
            >
              <Store size={14} />
              <span className="text-[9px] font-black uppercase tracking-wider">Outlet</span>
            </button>
          </div>
        </div>
      )}

      {/* NAVIGATION */}
      <nav className="flex-1 min-h-0 space-y-2 overflow-y-auto pr-1 scroll-smooth">
        {visibleMenuItems.map((item) => (
          <NavItem 
            key={item.path}
            {...item}
            active={location.pathname === item.path}
            onClick={handleNav}
          />
        ))}
      </nav>

      {/* FOOTER ACTION */}
      <button 
        onClick={handleLogout}
        className="w-full flex items-center gap-4 p-4 rounded-[2rem] text-heritage-espresso/40 hover:text-heritage-terracotta hover:bg-red-50 transition-all group mt-6 border border-transparent hover:border-red-100 shrink-0"
      >
        <div className="w-10 h-10 rounded-2xl bg-heritage-stone flex items-center justify-center group-hover:bg-red-100 group-hover:text-red-500 transition-colors shrink-0">
           <LogOut size={18} />
        </div>
        <span className="text-[10px] font-black uppercase tracking-[0.3em]">Exit Sanctuary</span>
      </button>
    </div>
  );

  return (
    <>
      {/* DESKTOP SIDEBAR */}
      <div className="hidden lg:block w-80 h-dvh sticky top-0 no-print shrink-0 overflow-hidden">
        {sidebarContent}
      </div>

      {/* MOBILE DRAWER */}
      <div className={`fixed inset-0 z-[200] lg:hidden transition-opacity duration-500 ${mobileOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'}`}>
         <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
         <div className={`absolute top-0 left-0 w-80 h-dvh transition-transform duration-500 transform ${mobileOpen ? 'translate-x-0' : '-translate-x-full'}`}>
            {sidebarContent}
         </div>
      </div>
    </>
  );
}
