import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import SubscriptionBilling from '../SubscriptionBilling';
import { api } from '../../../../api';

vi.mock('../../../../api', () => {
  const mock = {
    getSaasPlans: vi.fn(),
    getTenantSubscription: vi.fn(),
    getSubscriptionUsage: vi.fn(),
    getFeatureFlags: vi.fn(),
    updateTenantSubscription: vi.fn(),
    cancelTenantSubscription: vi.fn(),
    setFeatureFlag: vi.fn(),
  };
  return {
    api: mock,
    default: mock,
  };
});

describe('Phase 4.12 - SubscriptionBilling Component', () => {
  const mockPlans = [
    {
      tier_code: 'starter',
      name: 'Starter Plan',
      price_monthly: 2499,
      price_annual: 24990,
      max_outlets: 1,
      max_staff_accounts: 10,
      max_monthly_orders: 1500,
      features: ['pos_billing', 'basic_reports'],
    },
    {
      tier_code: 'growth',
      name: 'Growth Plan',
      price_monthly: 6999,
      price_annual: 69990,
      max_outlets: 5,
      max_staff_accounts: 50,
      max_monthly_orders: 25000,
      features: ['pos_billing', 'omnichannel_sync', 'loyalty_crm'],
    },
    {
      tier_code: 'enterprise',
      name: 'Enterprise Plan',
      price_monthly: 19999,
      price_annual: 199990,
      max_outlets: 100,
      max_staff_accounts: 500,
      max_monthly_orders: 500000,
      features: ['pos_billing', 'central_kitchen', 'developer_api'],
    },
  ];

  const mockSubscription = {
    plan: {
      tier_code: 'starter',
      name: 'Starter Plan',
      max_monthly_orders: 1500,
      max_outlets: 1,
      max_staff_accounts: 10,
    },
    subscription: {
      status: 'active',
      billing_cycle: 'monthly',
      current_period_end: '2026-11-20T00:00:00Z',
      cancel_at_period_end: false,
    },
  };

  const mockUsage = {
    orders: { used: 450, limit: 1500, percent: 30 },
    outlets: { used: 1, limit: 1, percent: 100 },
    staff: { used: 6, limit: 10, percent: 60 },
  };

  const mockFlags = [
    {
      id: 'flag-1',
      flag_key: 'advanced_kds',
      is_enabled: true,
      description: 'Multi-station KDS routing',
      source: 'tenant_override',
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    api.getSaasPlans.mockResolvedValue({ plans: mockPlans });
    api.getTenantSubscription.mockResolvedValue(mockSubscription);
    api.getSubscriptionUsage.mockResolvedValue({ usage: mockUsage });
    api.getFeatureFlags.mockResolvedValue({ feature_flags: mockFlags });
  });

  it('renders SaaS Subscription & Quota Governance header and current plan status', async () => {
    render(<SubscriptionBilling />);

    expect(screen.getByText(/SaaS Subscription & Quota Governance/i)).toBeInTheDocument();
    expect(screen.getByText('Phase 4.12')).toBeInTheDocument();

    await waitFor(() => {
      expect(api.getTenantSubscription).toHaveBeenCalled();
      expect(screen.getAllByText('Starter Plan')[0]).toBeInTheDocument();
      expect(screen.getByText(/Monthly Quota Consumption & Usage Meters/i)).toBeInTheDocument();
    });
  });

  it('renders quota usage numbers and limits', async () => {
    render(<SubscriptionBilling />);

    await waitFor(() => {
      expect(screen.getByText('450')).toBeInTheDocument();
      expect(screen.getByText(/of 1,500 limit/i)).toBeInTheDocument();
      expect(screen.getByText('30% consumed')).toBeInTheDocument();
    });
  });

  it('switches billing cycle to annual and updates pricing display', async () => {
    render(<SubscriptionBilling />);

    await waitFor(() => {
      expect(screen.getByText('Monthly Billing')).toBeInTheDocument();
    });

    const annualBtn = screen.getByText(/Annual Billing/i);
    fireEvent.click(annualBtn);

    await waitFor(() => {
      // Annual price for Growth plan: ₹69,990 /year
      expect(screen.getByText(/₹69,990/)).toBeInTheDocument();
    });
  });

  it('triggers tier upgrade to Growth plan', async () => {
    api.updateTenantSubscription.mockResolvedValue({
      status: 'success',
      subscription: { tier_code: 'growth', billing_cycle: 'monthly' },
    });

    render(<SubscriptionBilling />);

    await waitFor(() => {
      expect(screen.getByText('Growth Plan')).toBeInTheDocument();
    });

    const upgradeBtns = screen.getAllByRole('button', { name: /Switch to Growth Plan/i });
    fireEvent.click(upgradeBtns[0]);

    await waitFor(() => {
      expect(api.updateTenantSubscription).toHaveBeenCalledWith('growth', 'monthly');
    });
  });

  it('toggles a dynamic feature flag', async () => {
    api.setFeatureFlag.mockResolvedValue({
      status: 'updated',
      flag_key: 'advanced_kds',
      is_enabled: false,
    });

    render(<SubscriptionBilling />);

    await waitFor(() => {
      expect(screen.getByText('advanced_kds')).toBeInTheDocument();
    });

    const toggleBtn = screen.getByTitle('Toggle Override');
    fireEvent.click(toggleBtn);

    await waitFor(() => {
      expect(api.setFeatureFlag).toHaveBeenCalledWith('advanced_kds', false);
    });
  });
});
