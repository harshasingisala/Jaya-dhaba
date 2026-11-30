import { lazy, Suspense, useEffect, useState } from "react";
import { Routes, Route, Navigate, useLocation } from "react-router-dom";
import SmoothScroll from "./components/SmoothScroll";
import Home from "./pages/Home";
import Navbar from "./components/Navbar";
import MobileActionDock from "./components/MobileActionDock";

const MenuPage = lazy(() => import("./pages/MenuPage"));
const DhabaPage = lazy(() => import("./pages/DhabaPage"));
const BiryaniPage = lazy(() => import("./pages/BiryaniPage"));
const FamilyPackPage = lazy(() => import("./pages/FamilyPackPage"));
const Chicken65Page = lazy(() => import("./pages/Chicken65Page"));
const SeafoodPage = lazy(() => import("./pages/SeafoodPage"));
const FriedRiceNoodlesPage = lazy(() => import("./pages/FriedRiceNoodlesPage"));
const VegRestaurantPage = lazy(() => import("./pages/VegRestaurantPage"));
const NearDeccanClubPage = lazy(() => import("./pages/NearDeccanClubPage"));
const LocationPage = lazy(() => import("./pages/LocationPage"));

const AdminRoute = lazy(() => import("./pages/AdminRoute"));
const AdminLoginRoute = lazy(() => import("./pages/AdminLoginRoute"));
const Checkout = lazy(() => import("./pages/Checkout"));
const Reservation = lazy(() => import("./pages/Reservation"));
const Track = lazy(() => import("./pages/Track"));
const OrderTrackingRedirect = lazy(() => import("./pages/OrderTrackingRedirect"));
const Terms = lazy(() => import("./pages/Terms"));
const Privacy = lazy(() => import("./pages/Privacy"));
const NotFound = lazy(() => import("./pages/NotFound"));
const Onboarding = lazy(() => import("./pages/Onboarding"));

const ChatBot = lazy(() => import("./components/ChatBot"));
const FavoritesDrawer = lazy(() => import("./components/FavoritesDrawer"));
const CartDrawer = lazy(() => import("./components/CartDrawer"));
const ScrollToTop = lazy(() => import("./components/ScrollToTop"));
const FloatingBookBar = lazy(() => import("./components/FloatingBookBar"));

function AnimatedRoutes() {
  const location = useLocation();
  const isAdmin = location.pathname.startsWith("/admin");
  const [loadChrome, setLoadChrome] = useState(false);

  useEffect(() => {
    if (isAdmin) return undefined;
    const load = () => setLoadChrome(true);
    const events = ["pointerdown", "keydown", "touchstart", "scroll"];
    const onIntent = () => load();
    events.forEach((event) => window.addEventListener(event, onIntent, { once: true, passive: true }));
    return () => {
      events.forEach((event) => window.removeEventListener(event, onIntent));
    };
  }, [isAdmin]);

  return (
      <div className={isAdmin ? "" : "min-h-screen"}>
        {!isAdmin && <Navbar />}

      <Suspense fallback={null}>
        <Routes location={location}>
          {/* Main Public SEO Pages */}
          <Route path="/" element={<Home />} />
          <Route path="/menu" element={<MenuPage />} />
          <Route path="/dhaba-in-marredpally" element={<DhabaPage />} />
          <Route path="/biryani-marredpally" element={<BiryaniPage />} />
          <Route path="/biryani-family-pack-marredpally" element={<FamilyPackPage />} />
          <Route path="/chicken-65-marredpally" element={<Chicken65Page />} />
          <Route path="/seafood-fish-prawns-marredpally" element={<SeafoodPage />} />
          <Route path="/fried-rice-noodles-marredpally" element={<FriedRiceNoodlesPage />} />
          <Route path="/veg-restaurant-marredpally" element={<VegRestaurantPage />} />
          <Route path="/restaurants-near-deccan-club-marredpally" element={<NearDeccanClubPage />} />
          <Route path="/location" element={<LocationPage />} />
          <Route path="/contact" element={<Navigate to="/location" replace />} />
          <Route path="/about" element={<Navigate to="/" replace />} />

          {/* Core App & Customer Journeys */}
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/reservation" element={<Reservation />} />
          <Route path="/reservations" element={<Reservation />} />
          <Route path="/track" element={<Track />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/onboarding" element={<Onboarding />} />
          <Route path="/order-tracking/:id" element={<OrderTrackingRedirect />} />

          {/* Admin routes */}
          <Route path="/admin/login" element={<AdminLoginRoute />} />
          <Route path="/admin/*" element={<AdminRoute />} />

          {/* Catch-all 404 */}
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Suspense>

      {/* Sticky Mobile Action Dock on every non-admin page */}
      {!isAdmin && <MobileActionDock />}

      {/* Deferred Interactive Elements */}
      {!isAdmin && loadChrome && (
        <Suspense fallback={null}>
          <ChatBot />
          <FavoritesDrawer />
          <CartDrawer />
          <FloatingBookBar />
          <ScrollToTop />
        </Suspense>
      )}
    </div>
  );
}

/**
 * JAYA DHABA - CORE ENGINE v4.0
 * Fully Interconnected & Production Hardened
 */
function App() {
  return (
    <SmoothScroll>
      <div className="app-container antialiased heritage-stone-bg min-h-screen">
        <AnimatedRoutes />
      </div>
    </SmoothScroll>
  );
}

export default App;
