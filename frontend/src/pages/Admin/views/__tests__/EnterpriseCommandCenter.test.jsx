import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import EnterpriseCommandCenter from '../EnterpriseCommandCenter';
import api from '../../../../api';
import * as EnterpriseContext from '../../../../context/EnterpriseContext';

// Mock dependencies
vi.mock('../../../../api', () => ({
  default: {
    getEnterpriseCommandCenter: vi.fn(),
    getEnterpriseGroupPnl: vi.fn(),
    getFranchiseAgreements: vi.fn(),
    getFranchiseRoyaltyLedgers: vi.fn(),
    createFranchiseAgreement: vi.fn(),
    calculateFranchiseRoyalty: vi.fn(),
    recordFranchiseRoyaltyPayment: vi.fn(),
    getExecutiveDailyBriefing: vi.fn(),
    getEnterpriseAlerts: vi.fn(),
  }
}));

// Create a mock context provider since we need to mock the useEnterprise hook
const mockUseEnterprise = vi.spyOn(EnterpriseContext, 'useEnterprise');

// Suppress recharts ResizeObserver warnings in jsdom
global.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

describe('EnterpriseCommandCenter', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders initializing state when no active context is provided', () => {
    mockUseEnterprise.mockReturnValue({ activeContext: null });
    render(<EnterpriseCommandCenter />);
    expect(screen.getByText(/Initializing enterprise context/i)).toBeInTheDocument();
  });

  it('renders loading state initially with active context', async () => {
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'tenant', node: { id: 't1', name: 'Tenant 1' }, epoch: 1 } 
    });
    
    // Defer resolution to keep it in loading state
    api.getEnterpriseCommandCenter.mockImplementation(() => new Promise(() => {}));
    api.getEnterpriseGroupPnl.mockImplementation(() => new Promise(() => {}));

    const { container } = render(<EnterpriseCommandCenter />);
    
    // Check for pulse animation indicative of loading skeleton
    expect(container.querySelector('.animate-pulse')).toBeInTheDocument();
  });

  it('fetches and renders successful API response with tenant scope', async () => {
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'tenant', node: { id: 't1', name: 'Global HQ' }, epoch: 1 } 
    });

    api.getEnterpriseCommandCenter.mockResolvedValue({
      active_outlets_count: 5,
      consolidated_orders_count: 1500,
      channel_distribution: { dine_in: 500, delivery: 1000 },
      outlet_rankings: [
        { outlet_id: '1', outlet_name: 'Store A', code: 'STA', revenue: 50000, orders_count: 500, average_prep_time_mins: 15 }
      ]
    });

    api.getEnterpriseGroupPnl.mockResolvedValue({
      financial_summary: {
        gross_sales: 100000,
        net_sales: 90000,
        cost_of_goods_sold: 20000,
        labor_cost: 10000,
        operating_overheads: { total_overheads: 5000 },
        net_operating_profit: 55000,
        net_margin_pct: 61.1
      }
    });

    render(<EnterpriseCommandCenter />);

    // Wait for the data to resolve and render
    await waitFor(() => {
      expect(screen.getByText(/TENANT SCOPE/i)).toBeInTheDocument();
      expect(screen.getByText(/Global HQ/i)).toBeInTheDocument();
    });

    // Check KPI cards
    expect(screen.getByText('5')).toBeInTheDocument(); // Outlets
    expect(screen.getByText('1,500')).toBeInTheDocument(); // Orders
    expect(screen.getByText('₹100,000')).toBeInTheDocument(); // Gross Revenue
    expect(screen.getByText('61.1%')).toBeInTheDocument(); // Margin

    // Check P&L Snapshot
    expect(screen.getByText('₹90,000')).toBeInTheDocument(); // Net sales
    expect(screen.getByText('- ₹20,000')).toBeInTheDocument(); // COGS
    expect(screen.getByText('₹55,000')).toBeInTheDocument(); // Net profit

    // Check Outlet Rankings
    expect(screen.getByText('Store A')).toBeInTheDocument();
  });

  it('passes scope parameters appropriately for group scope', async () => {
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'group', node: { id: 'g1', name: 'North Group' }, epoch: 1 } 
    });

    api.getEnterpriseCommandCenter.mockResolvedValue({});
    api.getEnterpriseGroupPnl.mockResolvedValue({});

    render(<EnterpriseCommandCenter />);

    await waitFor(() => {
      expect(api.getEnterpriseCommandCenter).toHaveBeenCalledWith({ group_id: 'g1' });
      expect(api.getEnterpriseGroupPnl).toHaveBeenCalledWith({ group_id: 'g1' });
    });
  });

  it('handles API errors gracefully', async () => {
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'tenant', node: { id: 't1', name: 'Tenant 1' }, epoch: 1 } 
    });

    api.getEnterpriseCommandCenter.mockRejectedValue(new Error('Backend offline'));
    api.getEnterpriseGroupPnl.mockResolvedValue({});

    render(<EnterpriseCommandCenter />);

    await waitFor(() => {
      expect(screen.getByText(/Error Loading Dashboard/i)).toBeInTheDocument();
      expect(screen.getByText(/Backend offline/i)).toBeInTheDocument();
    });
  });

  it('ignores stale responses using epoch check', async () => {
    // Start with epoch 1
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'tenant', node: { id: 't1', name: 'Global HQ' }, epoch: 1 } 
    });

    // A slow resolving promise
    let resolveCommandCenter;
    api.getEnterpriseCommandCenter.mockImplementation(() => {
      return new Promise((resolve) => {
        resolveCommandCenter = resolve;
      });
    });
    api.getEnterpriseGroupPnl.mockResolvedValue({});

    const { rerender } = render(<EnterpriseCommandCenter />);

    // Rerender with epoch 2 (user switched context)
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'brand', node: { id: 'b1', name: 'Pizza Brand' }, epoch: 2 } 
    });
    
    rerender(<EnterpriseCommandCenter />);

    // Now resolve the FIRST request (epoch 1)
    resolveCommandCenter({
      active_outlets_count: 99,
      consolidated_orders_count: 999,
      channel_distribution: {},
      outlet_rankings: []
    });

    // We should NOT see the data from epoch 1 render, because it was stale.
    // It should still be in a loading state for epoch 2, or at least not show '99'.
    await waitFor(() => {
      const el = screen.queryByText('99');
      expect(el).not.toBeInTheDocument();
    });
  });

  it('switches to Franchise & Royalty tab and displays agreements and ledgers', async () => {
    mockUseEnterprise.mockReturnValue({ 
      activeContext: { type: 'tenant', node: { id: 't1', name: 'Global HQ' }, epoch: 1 } 
    });

    api.getEnterpriseCommandCenter.mockResolvedValue({
      active_outlets_count: 2,
      consolidated_orders_count: 50,
      channel_distribution: {},
      outlet_rankings: []
    });
    api.getEnterpriseGroupPnl.mockResolvedValue({
      financial_summary: { net_sales: 1000, gross_sales: 1000 }
    });

    api.getFranchiseAgreements.mockResolvedValue({
      agreements: [
        {
          id: 'agr-1',
          franchisee_name: 'Apex Franchisee',
          franchisee_contact: 'apex@test.com',
          royalty_percentage: 5.0,
          flat_monthly_fee: 10000,
          status: 'active'
        }
      ]
    });

    api.getFranchiseRoyaltyLedgers.mockResolvedValue({
      ledgers: [
        {
          id: 'led-1',
          billing_period: '2026-09',
          net_sales: 200000,
          calculated_royalty: 10000,
          flat_fee: 10000,
          total_due: 20000,
          paid_amount: 0,
          status: 'invoiced'
        }
      ]
    });

    render(<EnterpriseCommandCenter />);

    // Wait for Overview to load
    await waitFor(() => {
      expect(screen.getByText(/Enterprise Command/i)).toBeInTheDocument();
    });

    // Switch to Franchise & Royalty tab
    const franchiseTab = screen.getByRole('button', { name: /Franchise & Royalty/i });
    fireEvent.click(franchiseTab);

    // Verify franchise agreements and ledgers are displayed
    await waitFor(() => {
      expect(screen.getByText('Apex Franchisee')).toBeInTheDocument();
      expect(screen.getByText('2026-09')).toBeInTheDocument();
      expect(screen.getByText('₹20,000')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /New Agreement/i })).toBeInTheDocument();
    });
  });
});
