import React, { useCallback, useEffect, useState, Suspense } from 'react';
import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import AdminSidebar from '../components/Admin/AdminSidebar';
import AdminHeader from '../components/Admin/AdminHeader';
import PageMeta from '../components/SEO/PageMeta';
import { useAdminRealtime } from '../hooks/useAdminRealtime';
import { ToastContainer, useToast } from '../components/Toast';
import { getAdminAudioCtx, installAdminAudioUnlock, playNewOrderSound, playWaiterCallSound } from '../utils/adminAudio';
import { StaffProvider } from '../context/StaffContext';

// Sub-views (Lazy Loaded for performance)
const DashboardHome = React.lazy(() => import('./Admin/views/DashboardHome'));
const EnterpriseCommandCenter = React.lazy(() => import('./Admin/views/EnterpriseCommandCenter'));
const ReservationsManager = React.lazy(() => import('./Admin/views/ReservationsManager'));
const OrdersManager = React.lazy(() => import('./Admin/views/OrdersManager'));
const MenuManager = React.lazy(() => import('./Admin/views/MenuManager'));
const QRTableManager = React.lazy(() => import('./Admin/views/QRTableManager'));
const FloorLayoutView = React.lazy(() => import('./Admin/views/FloorLayoutView'));
const SettingsManager = React.lazy(() => import('./Admin/views/SettingsManager'));
const AnalyticsView = React.lazy(() => import('./Admin/views/AnalyticsView'));
const RevenueCommandCenter = React.lazy(() => import('./Admin/views/RevenueCommandCenter'));
const KitchenDisplay = React.lazy(() => import('./Admin/views/KitchenDisplay'));
const FastPOS = React.lazy(() => import('./Admin/views/FastPOS'));
const DailyReport = React.lazy(() => import('./Admin/views/DailyReport'));
const InboxManager = React.lazy(() => import('./Admin/views/InboxManager'));
const InventoryCommandCenter = React.lazy(() => import('./Admin/views/InventoryCommandCenter'));
const RecipeBuilder = React.lazy(() => import('./Admin/views/RecipeBuilder'));
const ProcurementManager = React.lazy(() => import('./Admin/views/ProcurementManager'));
const StockCountManager = React.lazy(() => import('./Admin/views/StockCountManager'));
// Phase 3C Views
const CustomerCommandCenter = React.lazy(() => import('./Admin/views/CustomerCommandCenter'));
const LoyaltyManager = React.lazy(() => import('./Admin/views/LoyaltyManager'));
const CampaignBuilder = React.lazy(() => import('./Admin/views/CampaignBuilder'));
const GrowthAnalytics = React.lazy(() => import('./Admin/views/GrowthAnalytics'));
// Phase 4.4 Views
const ProcurementCommandCenter = React.lazy(() => import('./Admin/views/ProcurementCommandCenter'));
const SupplierManager = React.lazy(() => import('./Admin/views/SupplierManager'));
const PurchaseOrderManager = React.lazy(() => import('./Admin/views/PurchaseOrderManager'));
const GoodsReceiptManager = React.lazy(() => import('./Admin/views/GoodsReceiptManager'));
const InterOutletTransfers = React.lazy(() => import('./Admin/views/InterOutletTransfers'));
const CentralKitchenManager = React.lazy(() => import('./Admin/views/CentralKitchenManager'));
// Phase 4.5 Workforce Suite
const WorkforceCommandCenter = React.lazy(() => import('./Admin/views/WorkforceCommandCenter'));
// Phase 4.6 & 4.8 Enterprise Operations & Financial Command Center
const DeviceFleetManager = React.lazy(() => import('./Admin/views/DeviceFleetManager'));
const AuditCenter = React.lazy(() => import('./Admin/views/AuditCenter'));
const OrganizationSettings = React.lazy(() => import('./Admin/views/OrganizationSettings'));
const FinancialCommandCenter = React.lazy(() => import('./Admin/views/FinancialCommandCenter'));
// Phase 4.11 JayaAI Copilot
const JayaAICopilot = React.lazy(() => import('./Admin/views/JayaAICopilot'));
// Phase 4.9 Integration Platform & Webhook Hub
const IntegrationHub = React.lazy(() => import('./Admin/views/IntegrationHub'));
// Phase 4.12 SaaS Subscription & Quotas
const SubscriptionBilling = React.lazy(() => import('./Admin/views/SubscriptionBilling'));

export { getAdminAudioCtx, playNewOrderSound, playWaiterCallSound };

/**
 * JAYA DHABA ADMIN SUITE - v5.0
 * Features: Responsive Sidebar, Global Utility Header, and Saffron Theme
 */
function AdminInner() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const { toasts, show: toast } = useToast();

  useEffect(() => installAdminAudioUnlock(), []);

  useAdminRealtime({
    onOrdersUpdate: useCallback((data) => {
      window.dispatchEvent(new CustomEvent('rt:orders', { detail: data }));
      if (data.action === 'new_order') {
        playNewOrderSound();
        if ('Notification' in window && Notification.permission === 'granted') {
          new Notification('New Order — Jaya Dhaba', {
            body: `Order #${data.order?.order_number || data.order?.id} received — ₹${Number(data.order?.total || 0).toLocaleString('en-IN')}`,
            icon: '/logo.png',
          });
        }
        toast(`New order #${data.order?.order_number || data.order?.id} received`, 'info');
      }
    }, [toast]),
    onReservationsUpdate: useCallback((data) => {
      window.dispatchEvent(new CustomEvent('rt:reservations', { detail: data }));
      if (data.action === 'new_reservation') {
        toast(`New reservation from ${data.reservation?.guest_name || data.reservation?.name || 'Guest'}`, 'info');
      }
    }, [toast]),
    onMenuUpdate: useCallback((data) => {
      window.dispatchEvent(new CustomEvent('rt:menu', { detail: data }));
    }, []),
    onAnalyticsUpdate: useCallback((data) => {
      window.dispatchEvent(new CustomEvent('rt:analytics', { detail: data }));
    }, []),
    onSettingsUpdate: useCallback((data) => {
      window.dispatchEvent(new CustomEvent('rt:settings', { detail: data }));
    }, []),
    onContactUpdate: useCallback((data) => {
      window.dispatchEvent(new CustomEvent('rt:contact', { detail: data }));
    }, []),
  });

  if (location.pathname === '/admin/kitchen') {
    return (
      <div className="bg-[#FAF9F6] min-h-screen text-heritage-espresso font-sans">
        <PageMeta title="Kitchen Display" description="Jaya Dhaba kitchen display." url="/admin/kitchen" robots="noindex, nofollow" />
        <ToastContainer toasts={toasts} />
        <Suspense fallback={<div>Loading...</div>}>
          <KitchenDisplay />
        </Suspense>
      </div>
    );
  }

  if (location.pathname === '/admin/pos') {
    return (
      <div className="bg-[#FAF9F6] min-h-screen text-heritage-espresso font-sans">
        <PageMeta title="Counter POS" description="Jaya Dhaba Counter Billing POS." url="/admin/pos" robots="noindex, nofollow" />
        <ToastContainer toasts={toasts} />
        <Suspense fallback={<div className="min-h-screen bg-[#FAF9F6] flex items-center justify-center text-heritage-espresso font-serif italic">Loading POS...</div>}>
          <FastPOS />
        </Suspense>
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh bg-[#FAF9F6] text-heritage-espresso font-sans relative overflow-x-hidden">
      <PageMeta
        title="Control Suite"
        description="Jaya Dhaba private admin control suite."
        url="/admin"
        robots="noindex, nofollow"
      />
      <ToastContainer toasts={toasts} />

      {/* Saffron Glow Background Layer */}
      <div className="absolute inset-0 bg-gradient-to-tr from-heritage-terracotta/5 via-transparent to-heritage-gold/5 pointer-events-none" />
      
      {/* LEFT SIDEBAR (Desktop & Mobile Modes) */}
      <AdminSidebar mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />

      {/* MAIN CONTENT AREA */}
      <div className="flex-1 flex min-h-dvh min-w-0 flex-col relative z-10 w-full">
        
        {/* Header with Mobile Toggle Trigger */}
        <AdminHeader onMenuToggle={() => setMobileOpen(true)} onTestSound={playNewOrderSound} onWaiterSound={playWaiterCallSound} />
        
        <main className="flex-1 w-full overflow-x-hidden p-4 md:p-10">
          <div className="max-w-[1600px] mx-auto w-full">
          <Suspense fallback={<div>Loading...</div>}>
            <Routes>
              <Route path="/" element={<DashboardHome />} />
              <Route path="/enterprise" element={<EnterpriseCommandCenter />} />
              <Route path="/reservations" element={<ReservationsManager />} />
              <Route path="/orders" element={<OrdersManager />} />
              <Route path="/tables" element={<FloorLayoutView />} />
              <Route path="/menu" element={<MenuManager />} />
              <Route path="/settings" element={<SettingsManager />} />
              <Route path="/analytics" element={<AnalyticsView />} />
              <Route path="/reports" element={<DailyReport />} />
              <Route path="/inbox" element={<InboxManager />} />
              <Route path="/kitchen" element={<KitchenDisplay />} />
              <Route path="/pos" element={<FastPOS />} />
              <Route path="/revenue" element={<RevenueCommandCenter />} />
              <Route path="/inventory" element={<InventoryCommandCenter />} />
              <Route path="/recipes" element={<RecipeBuilder />} />
              <Route path="/procurement" element={<ProcurementManager />} />
              <Route path="/stock-counts" element={<StockCountManager />} />
              {/* Phase 3C Routes */}
              <Route path="/customers" element={<CustomerCommandCenter />} />
              <Route path="/loyalty" element={<LoyaltyManager />} />
              <Route path="/campaigns" element={<CampaignBuilder />} />
              <Route path="/growth" element={<GrowthAnalytics />} />
              {/* Phase 4.4 Routes */}
              <Route path="/procurement/dashboard" element={<ProcurementCommandCenter />} />
              <Route path="/procurement/suppliers" element={<SupplierManager />} />
              <Route path="/procurement/purchase-orders" element={<PurchaseOrderManager />} />
              <Route path="/procurement/goods-receipts" element={<GoodsReceiptManager />} />
              <Route path="/procurement/transfers" element={<InterOutletTransfers />} />
              <Route path="/procurement/central-kitchen" element={<CentralKitchenManager />} />
              {/* Phase 4.5 Workforce Route */}
              <Route path="/workforce" element={<WorkforceCommandCenter />} />
              <Route path="/workforce/*" element={<WorkforceCommandCenter />} />
              {/* Phase 4.6 & 4.8 Enterprise Operations & Finance */}
              <Route path="/fleet" element={<DeviceFleetManager />} />
              <Route path="/audit" element={<AuditCenter />} />
              <Route path="/organization" element={<OrganizationSettings />} />
              <Route path="/finance" element={<FinancialCommandCenter />} />
              {/* Phase 4.11 JayaAI Copilot */}
              <Route path="/copilot" element={<JayaAICopilot />} />
              <Route path="/ai" element={<JayaAICopilot />} />
              {/* Phase 4.9 Integration Platform & Webhook Hub */}
              <Route path="/integrations" element={<IntegrationHub />} />
              <Route path="/developer" element={<IntegrationHub />} />
              {/* Phase 4.12 SaaS Subscription & Quotas */}
              <Route path="/subscription" element={<SubscriptionBilling />} />
              <Route path="/billing" element={<SubscriptionBilling />} />
              <Route path="*" element={<Navigate to="/admin" replace />} />
            </Routes>
          </Suspense>
          </div>
        </main>

        <footer className="p-10 text-[9px] font-black uppercase tracking-[0.5em] text-heritage-espresso/10 text-center no-print">
          © 2026 Jaya Dhaba • Digital Heritage Suite v5.0
        </footer>
      </div>

    </div>
  );
}

export default function Admin() {
  return (
    <StaffProvider>
      <AdminInner />
    </StaffProvider>
  );
}
