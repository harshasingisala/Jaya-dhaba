import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import React from 'react';
import { render, screen, act } from '@testing-library/react';
import { StaffProvider, useStaff } from '../StaffContext';

function TestConsumer({ onContext }) {
  const ctx = useStaff();
  if (onContext) onContext(ctx);
  return (
    <div>
      <span data-testid="staff-status">{ctx.isStaffAuthenticated ? 'Authenticated' : 'Not Authenticated'}</span>
      <span data-testid="staff-name">{ctx.activeStaff ? ctx.activeStaff.name : 'None'}</span>
    </div>
  );
}

// Helper to forge a simple test JWT
function forgeJwt(payload) {
  const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const body = btoa(JSON.stringify(payload));
  const sig = 'mock_signature';
  return `${header}.${body}.${sig}`;
}

describe('StaffContext (Phase 4.5B)', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    delete window.__JAYA_STAFF_TOKEN__;
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
    delete window.__JAYA_STAFF_TOKEN__;
  });

  it('initializes with no active staff', () => {
    render(
      <StaffProvider>
        <TestConsumer />
      </StaffProvider>
    );

    expect(screen.getByTestId('staff-status').textContent).toBe('Not Authenticated');
    expect(screen.getByTestId('staff-name').textContent).toBe('None');
    expect(window.__JAYA_STAFF_TOKEN__).toBeUndefined();
  });

  it('sets active staff session and injects window.__JAYA_STAFF_TOKEN__', () => {
    let capturedCtx = null;
    const token = forgeJwt({ sub: 'user-1', name: 'Ramesh Cashier', exp: Math.floor(Date.now() / 1000) + 3600, outlet_id: 'out-1' });

    render(
      <StaffProvider>
        <TestConsumer onContext={(ctx) => { capturedCtx = ctx; }} />
      </StaffProvider>
    );

    act(() => {
      capturedCtx.setStaffSession(
        { id: 'user-1', name: 'Ramesh Cashier', employee_code: 'E101', role_title: 'Cashier' },
        token
      );
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Authenticated');
    expect(screen.getByTestId('staff-name').textContent).toBe('Ramesh Cashier');
    expect(window.__JAYA_STAFF_TOKEN__).toBe(token);
    expect(capturedCtx.getStaffToken()).toBe(token);
  });

  it('clears staff session on demand and removes token from global', () => {
    let capturedCtx = null;
    const token = forgeJwt({ sub: 'user-1', name: 'Ramesh Cashier', exp: Math.floor(Date.now() / 1000) + 3600 });

    render(
      <StaffProvider>
        <TestConsumer onContext={(ctx) => { capturedCtx = ctx; }} />
      </StaffProvider>
    );

    act(() => {
      capturedCtx.setStaffSession(
        { id: 'user-1', name: 'Ramesh Cashier', employee_code: 'E101', role_title: 'Cashier' },
        token
      );
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Authenticated');

    act(() => {
      capturedCtx.clearStaffSession();
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Not Authenticated');
    expect(window.__JAYA_STAFF_TOKEN__).toBeUndefined();
    expect(capturedCtx.getStaffToken()).toBeNull();
  });

  it('automatically invalidates session when cross-outlet switch event is received', () => {
    let capturedCtx = null;
    const token = forgeJwt({ sub: 'user-1', name: 'Staff O1', exp: Math.floor(Date.now() / 1000) + 3600, outlet_id: 'out-1' });

    render(
      <StaffProvider>
        <TestConsumer onContext={(ctx) => { capturedCtx = ctx; }} />
      </StaffProvider>
    );

    act(() => {
      capturedCtx.setStaffSession(
        { id: 'user-1', name: 'Staff O1', employee_code: 'E101', role_title: 'Cashier', outlet_id: 'out-1' },
        token
      );
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Authenticated');

    // Fire jaya:outlet-changed event for different outlet
    act(() => {
      window.dispatchEvent(new CustomEvent('jaya:outlet-changed', { detail: { outletId: 'out-2' } }));
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Not Authenticated');
    expect(window.__JAYA_STAFF_TOKEN__).toBeUndefined();
  });

  it('auto-expires session when token timer expires', () => {
    let capturedCtx = null;
    // Expire in 20 seconds
    const expSeconds = Math.floor(Date.now() / 1000) + 20;
    const token = forgeJwt({ sub: 'user-1', name: 'Short Token', exp: expSeconds });

    render(
      <StaffProvider>
        <TestConsumer onContext={(ctx) => { capturedCtx = ctx; }} />
      </StaffProvider>
    );

    act(() => {
      capturedCtx.setStaffSession(
        { id: 'user-1', name: 'Short Token', employee_code: 'E999' },
        token
      );
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Authenticated');

    // Advance timers by 25 seconds
    act(() => {
      vi.advanceTimersByTime(25000);
    });

    expect(screen.getByTestId('staff-status').textContent).toBe('Not Authenticated');
    expect(window.__JAYA_STAFF_TOKEN__).toBeUndefined();
  });
});
