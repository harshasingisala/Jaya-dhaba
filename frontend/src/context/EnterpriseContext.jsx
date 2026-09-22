import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../api';
import { apiUrl } from '../api/config';
import { useAuth } from './AuthContext';

const EnterpriseContext = createContext();

// Legacy Default IDs (for backward compatibility if backend doesn't have proper tenancy mapped yet)
const DEFAULT_TENANT_ID = '00000000-0000-0000-0000-000000000001';
const DEFAULT_OUTLET_ID = '00000000-0000-0000-0000-000000000004';

const LOCAL_STORAGE_KEY = 'jaya_active_outlet_id';

export const EnterpriseProvider = ({ children }) => {
  const { user, accessToken } = useAuth();
  const [hierarchy, setHierarchy] = useState(null);
  const [loading, setLoading] = useState(true);

  // Active Context State
  const [activeTenant, setActiveTenant] = useState(null);
  const [activeGroup, setActiveGroup] = useState(null);
  const [activeBrand, setActiveBrand] = useState(null);
  const [activeOutlet, setActiveOutlet] = useState(null);
  const [scopeLevel, setScopeLevel] = useState('outlet'); // 'enterprise', 'group', 'brand', 'outlet'
  const [error, setError] = useState(null);
  const [epoch, setEpoch] = useState(1);

  // Fetch authorized hierarchy
  useEffect(() => {
    let cancelled = false;

    async function loadHierarchy() {
      if (!user || !accessToken) {
        setHierarchy(null);
        setLoading(false);
        return;
      }
      try {
        setLoading(true);
        // Using apiUrl since enterprise context headers aren't set yet during bootstrap.
        const res = await fetch(apiUrl('/v1/auth/hierarchy'), {
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${accessToken}`
          }
        });
        if (cancelled) return;
        
        if (res.ok) {
          const payload = await res.json();
          const tree = payload?.data?.tenant;
          setHierarchy(tree);
          resolveContext(tree);
        } else {
          setError(new Error('Failed to load hierarchy: ' + res.status));
        }
      } catch (err) {
        console.warn("Failed to load hierarchy", err);
        setError(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadHierarchy();
    return () => { cancelled = true; };
  }, [user, accessToken]);


  const resolveContext = (tree) => {
    if (!tree) return;
    setActiveTenant({ id: tree.id, name: tree.name });
    
    // Attempt to restore saved outlet from localStorage
    const savedOutletId = localStorage.getItem(LOCAL_STORAGE_KEY);
    let foundOutlet = null;
    let foundBrand = null;
    let foundGroup = null;

    if (savedOutletId) {
      for (const group of (tree.groups || [])) {
        for (const brand of (group.brands || [])) {
          for (const outlet of (brand.outlets || [])) {
            if (outlet.id === savedOutletId) {
              foundOutlet = outlet;
              foundBrand = { id: brand.id, name: brand.name };
              foundGroup = { id: group.id, name: group.name };
              break;
            }
          }
        }
      }
    }

    // If saved outlet is unauthorized or not found, fall back to the first available outlet
    if (!foundOutlet) {
      for (const group of (tree.groups || [])) {
        for (const brand of (group.brands || [])) {
          if (brand.outlets && brand.outlets.length > 0) {
            foundOutlet = brand.outlets[0];
            foundBrand = { id: brand.id, name: brand.name };
            foundGroup = { id: group.id, name: group.name };
            break;
          }
        }
        if (foundOutlet) break;
      }
    }

    setActiveGroup(foundGroup);
    setActiveBrand(foundBrand);
    setActiveOutlet(foundOutlet);
    setScopeLevel('outlet'); // Default to POS outlet mode on load

    if (foundOutlet) {
      localStorage.setItem(LOCAL_STORAGE_KEY, foundOutlet.id);
    }
  };

  const switchContext = (level, contextPayload) => {
    if (level === 'enterprise') {
      setScopeLevel('enterprise');
      setEpoch(e => e + 1);
      return;
    }
    
    if (level === 'group') {
      const { group } = contextPayload;
      // Validate
      let authorized = false;
      for (const g of (hierarchy?.groups || [])) {
        if (g.id === group.id) authorized = true;
      }
      if (!authorized) return;
      setActiveGroup(group);
      setScopeLevel('group');
      setEpoch(e => e + 1);
      return;
    }

    if (level === 'brand') {
      const { group, brand } = contextPayload;
      let authorized = false;
      for (const g of (hierarchy?.groups || [])) {
        if (g.id === group.id) {
          for (const b of (g.brands || [])) {
            if (b.id === brand.id) authorized = true;
          }
        }
      }
      if (!authorized) return;
      setActiveGroup(group);
      setActiveBrand(brand);
      setScopeLevel('brand');
      setEpoch(e => e + 1);
      return;
    }
    
    if (level === 'outlet') {
      const { group, brand, outlet } = contextPayload;
      
      // Validate requested outlet against authorized hierarchy tree
      let authorized = false;
      for (const g of (hierarchy?.groups || [])) {
        for (const b of (g.brands || [])) {
          for (const o of (b.outlets || [])) {
            if (o.id === outlet.id) authorized = true;
          }
        }
      }
      
      if (!authorized) {
        console.error("Unauthorized context switch attempt detected.");
        return;
      }

      setActiveGroup(group);
      setActiveBrand(brand);
      setActiveOutlet(outlet);
      setScopeLevel('outlet');
      setEpoch(e => e + 1);
      localStorage.setItem(LOCAL_STORAGE_KEY, outlet.id);
      window.dispatchEvent(new CustomEvent('jaya:outlet-changed', { detail: { outletId: outlet.id } }));
    }
  };

  const clearContext = () => {
    setActiveTenant(null);
    setActiveGroup(null);
    setActiveBrand(null);
    setActiveOutlet(null);
    setScopeLevel('outlet');
    setEpoch(e => e + 1);
    localStorage.removeItem(LOCAL_STORAGE_KEY);
    window.__JAYA_ACTIVE_CONTEXT__ = null;
    window.dispatchEvent(new CustomEvent('jaya:outlet-changed', { detail: { outletId: null } }));
  };

  // Sync to global for api.js interceptor
  useEffect(() => {
    if (!activeTenant) {
      window.__JAYA_ACTIVE_CONTEXT__ = null;
      return;
    }
    
    const ctx = {
      epoch,
      'X-Tenant-Id': activeTenant?.id,
    };
    
    if (scopeLevel === 'group' || scopeLevel === 'brand' || scopeLevel === 'outlet') {
      ctx['X-Group-Id'] = activeGroup?.id;
    }
    if (scopeLevel === 'brand' || scopeLevel === 'outlet') {
      ctx['X-Brand-Id'] = activeBrand?.id;
    }
    if (scopeLevel === 'outlet') {
      ctx['X-Outlet-Id'] = activeOutlet?.id;
    }

    window.__JAYA_ACTIVE_CONTEXT__ = ctx;
  }, [activeTenant, activeGroup, activeBrand, activeOutlet, scopeLevel, epoch]);

  return (
    <EnterpriseContext.Provider value={{
      hierarchy,
      loading,
      error,
      activeTenant,
      activeGroup,
      activeBrand,
      activeOutlet,
      scopeLevel,
      switchContext,
      clearContext,
      isEnterpriseLevel: scopeLevel === 'enterprise',
      isOutletLevel: scopeLevel === 'outlet'
    }}>
      {children}
    </EnterpriseContext.Provider>
  );
};

export const useEnterprise = () => useContext(EnterpriseContext);
