import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { EnterpriseProvider, useEnterprise } from '../EnterpriseContext';
import { AuthProvider, useAuth } from '../AuthContext';
import React from 'react';

// Mock the AuthContext so we can provide a dummy user and token
vi.mock('../AuthContext', async (importOriginal) => {
  const mod = await importOriginal();
  return {
    ...mod,
    useAuth: vi.fn(),
  };
});

// Mock the fetch API
global.fetch = vi.fn();

const mockHierarchy = {
  id: 'tenant-1',
  name: 'Test Tenant',
  groups: [
    {
      id: 'group-1',
      name: 'Test Group',
      brands: [
        {
          id: 'brand-1',
          name: 'Test Brand',
          outlets: [
            { id: 'outlet-1', name: 'Outlet 1', code: 'O1' },
            { id: 'outlet-2', name: 'Outlet 2', code: 'O2' }
          ]
        }
      ]
    }
  ]
};

const wrapper = ({ children }) => (
  <EnterpriseProvider>
    {children}
  </EnterpriseProvider>
);

describe('EnterpriseContext API', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    window.__JAYA_ACTIVE_CONTEXT__ = null;
    
    useAuth.mockReturnValue({
      user: { id: 'user-1', role: 'owner' },
      accessToken: 'dummy-token'
    });
  });

  // 1. Enterprise context initialization
  it('initializes and fetches authorized hierarchy on mount', async () => {
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    
    // Initial loading state
    expect(result.current.loading).toBe(true);

    // Wait for resolution
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.hierarchy).toEqual(mockHierarchy);
    expect(result.current.activeTenant.id).toBe('tenant-1');
  });

  // 6. Context persistence
  it('restores previously selected outlet from localStorage if authorized', async () => {
    localStorage.setItem('jaya_active_outlet_id', 'outlet-2');
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.activeOutlet.id).toBe('outlet-2');
  });

  // 10. Cross-outlet data isolation (Discard unauthorized saved outlet)
  it('discards saved outlet if not in authorized hierarchy', async () => {
    localStorage.setItem('jaya_active_outlet_id', 'unauthorized-outlet');
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    // Should fall back to the first available authorized outlet (outlet-1)
    expect(result.current.activeOutlet.id).toBe('outlet-1');
    expect(localStorage.getItem('jaya_active_outlet_id')).toBe('outlet-1');
  });

  // 2. Tenant switching, 3. Group switching, 4. Brand switching, 5. Outlet switching
  it('allows safe switching to an authorized outlet', async () => {
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    act(() => {
      result.current.switchContext('outlet', {
        group: { id: 'group-1' },
        brand: { id: 'brand-1' },
        outlet: { id: 'outlet-2' }
      });
    });

    expect(result.current.activeOutlet.id).toBe('outlet-2');
    expect(localStorage.getItem('jaya_active_outlet_id')).toBe('outlet-2');
    expect(window.__JAYA_ACTIVE_CONTEXT__['X-Outlet-Id']).toBe('outlet-2');
  });

  // 8. Unauthorized context switching
  it('blocks switching to an unauthorized outlet', async () => {
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const originalOutlet = result.current.activeOutlet.id;

    act(() => {
      result.current.switchContext('outlet', {
        group: { id: 'group-1' },
        brand: { id: 'brand-1' },
        outlet: { id: 'hacked-outlet' }
      });
    });

    // Should not have changed
    expect(result.current.activeOutlet.id).toBe(originalOutlet);
  });

  // 7. Context reset & 18. Logout/context cleanup
  it('clears context and localStorage on clearContext', async () => {
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    act(() => {
      result.current.clearContext();
    });

    expect(result.current.activeTenant).toBeNull();
    expect(result.current.activeOutlet).toBeNull();
    expect(localStorage.getItem('jaya_active_outlet_id')).toBeNull();
    expect(window.__JAYA_ACTIVE_CONTEXT__).toBeNull();
  });

  it('sets error state if hierarchy fetch fails', async () => {
    global.fetch.mockResolvedValueOnce({
      ok: false,
      status: 500
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.error).toBeDefined();
    expect(result.current.activeTenant).toBeNull();
    expect(result.current.activeOutlet).toBeNull();
  });

  it('increments epoch and sets scope-aware headers on context switch', async () => {
    global.fetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ data: { tenant: mockHierarchy } })
    });

    const { result } = renderHook(() => useEnterprise(), { wrapper });
    await vi.waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    const initialEpoch = window.__JAYA_ACTIVE_CONTEXT__.epoch;
    expect(window.__JAYA_ACTIVE_CONTEXT__['X-Tenant-Id']).toBe('tenant-1');
    expect(window.__JAYA_ACTIVE_CONTEXT__['X-Outlet-Id']).toBe('outlet-1');

    act(() => {
      result.current.switchContext('enterprise');
    });

    expect(window.__JAYA_ACTIVE_CONTEXT__.epoch).toBe(initialEpoch + 1);
    expect(window.__JAYA_ACTIVE_CONTEXT__['X-Tenant-Id']).toBe('tenant-1');
    expect(window.__JAYA_ACTIVE_CONTEXT__['X-Outlet-Id']).toBeUndefined(); // Scope aware!
  });
});
