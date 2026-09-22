/**
 * StaffContext — Manages authenticated POS staff sessions.
 * 
 * Staff authenticate via PIN entry and receive a short-lived X-Staff-Token JWT.
 * This context stores the active staff identity and injects the token into 
 * API requests for server-authoritative attribution.
 * 
 * Security: Staff tokens are NEVER stored in localStorage — session-only.
 * The backend remains authoritative for all attribution decisions.
 */
import React, { createContext, useContext, useState, useCallback, useRef, useEffect } from 'react';

const StaffContext = createContext(null);

const STAFF_SESSION_KEY = '__jaya_staff_session__';

export function StaffProvider({ children }) {
  const [activeStaff, setActiveStaff] = useState(null); // { id, name, employee_code, role_title }
  const staffTokenRef = useRef(null);
  const tokenExpiryRef = useRef(null);
  const expiryTimerRef = useRef(null);
  const staffOutletIdRef = useRef(null);

  const clearStaffSession = useCallback(() => {
    setActiveStaff(null);
    staffTokenRef.current = null;
    tokenExpiryRef.current = null;
    staffOutletIdRef.current = null;
    if (expiryTimerRef.current) {
      clearTimeout(expiryTimerRef.current);
      expiryTimerRef.current = null;
    }
    // Remove from window global (used by API layer)
    delete window.__JAYA_STAFF_TOKEN__;
    try { sessionStorage.removeItem(STAFF_SESSION_KEY); } catch {}
  }, []);

  // Auto-expire staff session when token expires & listen for cross-outlet changes
  useEffect(() => {
    const handleOutletChange = (e) => {
      const newOutletId = e?.detail?.outletId;
      if (staffTokenRef.current && (!newOutletId || (staffOutletIdRef.current && staffOutletIdRef.current !== newOutletId))) {
        clearStaffSession();
      }
    };

    window.addEventListener('jaya:outlet-changed', handleOutletChange);
    return () => {
      window.removeEventListener('jaya:outlet-changed', handleOutletChange);
      if (expiryTimerRef.current) clearTimeout(expiryTimerRef.current);
    };
  }, [clearStaffSession]);

  const setStaffSession = useCallback((staffData, token) => {
    if (!staffData || !token) {
      clearStaffSession();
      return;
    }

    setActiveStaff({
      id: staffData.id,
      name: staffData.name,
      employee_code: staffData.employee_code,
      role_title: staffData.role_title || 'Staff',
    });
    staffTokenRef.current = token;
    
    // Set global for API layer to read
    window.__JAYA_STAFF_TOKEN__ = token;

    // Parse JWT to find expiry and outlet scope
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      const expiresAt = payload.exp * 1000;
      tokenExpiryRef.current = expiresAt;
      staffOutletIdRef.current = payload.outlet_id || staffData.outlet_id || null;
      
      // Set auto-clear timer (clear 5 seconds before actual expiry)
      const msUntilExpiry = expiresAt - Date.now() - 5000;
      if (msUntilExpiry > 0) {
        if (expiryTimerRef.current) clearTimeout(expiryTimerRef.current);
        expiryTimerRef.current = setTimeout(() => {
          clearStaffSession();
        }, msUntilExpiry);
      }
    } catch {
      // If JWT can't be parsed, set a 4-hour default expiry
      tokenExpiryRef.current = Date.now() + (4 * 60 * 60 * 1000);
      staffOutletIdRef.current = staffData.outlet_id || null;
    }

    // Store staff identity (NOT the token) in sessionStorage for tab persistence
    try {
      sessionStorage.setItem(STAFF_SESSION_KEY, JSON.stringify({
        id: staffData.id,
        name: staffData.name,
        employee_code: staffData.employee_code,
        role_title: staffData.role_title || 'Staff',
      }));
    } catch {}
  }, [clearStaffSession]);

  const getStaffToken = useCallback(() => {
    const token = staffTokenRef.current;
    if (!token) return null;
    
    // Check if expired
    if (tokenExpiryRef.current && Date.now() >= tokenExpiryRef.current) {
      clearStaffSession();
      return null;
    }
    return token;
  }, [clearStaffSession]);

  const isStaffAuthenticated = !!activeStaff && !!staffTokenRef.current;

  const value = {
    activeStaff,
    isStaffAuthenticated,
    setStaffSession,
    clearStaffSession,
    getStaffToken,
  };

  return (
    <StaffContext.Provider value={value}>
      {children}
    </StaffContext.Provider>
  );
}

export function useStaff() {
  const ctx = useContext(StaffContext);
  if (!ctx) {
    throw new Error('useStaff must be used within a StaffProvider');
  }
  return ctx;
}

export default StaffContext;
