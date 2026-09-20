import { lazy, Suspense, useEffect, useState } from "react";
import { Routes, Route, useLocation } from "react-router-dom";
import SmoothScroll from "./components/SmoothScroll";
import Home from "./pages/Home";

import Navbar from "./components/Navbar";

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
const MobileActionDock = lazy(() => import("./components/MobileActionDock"));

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
            <Route path="/" element={<Home />} />
            <Route path="/menu" element={<MenuRoute />} />
            <Route path="/about" element={<Home />} />
            <Route path="/contact" element={<Home />} />
            <Route path="/admin/login" element={<AdminLoginRoute />} />
            <Route path="/admin/*" element={<AdminRoute />} />
            <Route path="/checkout" element={<Checkout />} />
            <Route path="/reservation" element={<Reservation />} />
            <Route path="/reservations" element={<Reservation />} />
            <Route path="/track" element={<Track />} />
            <Route path="/terms" element={<Terms />} />
            <Route path="/privacy" element={<Privacy />} />
            <Route path="/onboarding" element={<Onboarding />} />
            <Route path="/order-tracking/:id" element={<OrderTrackingRedirect />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>

        {!isAdmin && loadChrome && (
          <>
            <Suspense fallback={null}>
              <ChatBot />
              <FavoritesDrawer />
              <CartDrawer />
              <FloatingBookBar />
              <MobileActionDock />
              <ScrollToTop />
            </Suspense>
          </>
        )}
      </div>
  );
}

function MenuRoute() {
  return <Home />;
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
