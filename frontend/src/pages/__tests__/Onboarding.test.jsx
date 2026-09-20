import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import Onboarding from '../Onboarding';
import api from '../../api';

// Mock the API module
vi.mock('../../api', () => ({
  default: {
    getSaaSPlans: vi.fn(),
    provisionTenant: vi.fn()
  }
}));

// Mock react-router-dom useNavigate
const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom');
  return {
    ...actual,
    useNavigate: () => mockNavigate
  };
});

describe('Onboarding Wizard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const renderOnboarding = () => {
    return render(
      <BrowserRouter>
        <Onboarding />
      </BrowserRouter>
    );
  };

  it('renders Step 1 initially and handles input', async () => {
    api.getSaaSPlans.mockResolvedValue({ plans: [] });
    renderOnboarding();
    
    // Check if we are on step 1
    expect(screen.getByText(/Tell us about your business/i)).toBeInTheDocument();
    
    const tenantNameInput = screen.getByPlaceholderText('e.g. Global Foods Inc.');
    const subdomainInput = screen.getByPlaceholderText('global-foods');
    const emailInput = screen.getByPlaceholderText('admin@example.com');
    const continueBtn = screen.getByRole('button', { name: /continue/i });

    // Initial state: continue button should be disabled
    expect(continueBtn).toBeDisabled();

    // Type tenant name, subdomain should auto-fill
    fireEvent.change(tenantNameInput, { target: { name: 'tenant_name', value: 'My Awesome Tenant' } });
    
    await waitFor(() => {
      expect(subdomainInput).toHaveValue('my-awesome-tenant');
    });

    fireEvent.change(emailInput, { target: { name: 'admin_email', value: 'admin@awesome.com' } });
    
    // Now continue button should be enabled
    expect(continueBtn).not.toBeDisabled();
  });

  it('navigates through all steps and successfully provisions tenant', async () => {
    const mockPlans = [
      { tier_code: 'starter', name: 'Starter', price_monthly: 49, max_outlets: 1 },
      { tier_code: 'enterprise', name: 'Enterprise', price_monthly: 999, max_outlets: 999 }
    ];
    
    api.getSaaSPlans.mockResolvedValue({ plans: mockPlans });
    api.provisionTenant.mockResolvedValue({
      tenant_id: 't-12345',
      default_outlet_id: 'o-67890'
    });

    renderOnboarding();

    // Step 1: Input details
    fireEvent.change(screen.getByPlaceholderText('e.g. Global Foods Inc.'), { target: { name: 'tenant_name', value: 'Global Foods' } });
    fireEvent.change(screen.getByPlaceholderText('global-foods'), { target: { name: 'subdomain', value: 'global' } });
    fireEvent.change(screen.getByPlaceholderText('admin@example.com'), { target: { name: 'admin_email', value: 'admin@global.com' } });
    
    fireEvent.click(screen.getByRole('button', { name: /continue/i }));

    // Step 2: Plan Selection
    await waitFor(() => {
      expect(screen.getByText(/Select a Subscription/i)).toBeInTheDocument();
    });
    
    // Click on Enterprise plan
    fireEvent.click(screen.getByText('Enterprise'));
    
    // Continue
    fireEvent.click(screen.getByRole('button', { name: /continue/i }));

    // Step 3: Template Configuration
    await waitFor(() => {
      expect(screen.getByText(/Select a Template/i)).toBeInTheDocument();
    });

    // Click on QSR template
    fireEvent.click(screen.getByText('QSR'));

    // Submit
    const submitBtn = screen.getByRole('button', { name: /complete setup/i });
    fireEvent.click(submitBtn);

    // Verify API called with correct payload
    await waitFor(() => {
      expect(api.provisionTenant).toHaveBeenCalledWith({
        tenant_name: 'Global Foods',
        subdomain: 'global',
        admin_email: 'admin@global.com',
        plan_tier: 'enterprise',
        template_type: 'qsr'
      });
    });

    // Verify Success Step 4
    await waitFor(() => {
      expect(screen.getByText(/Tenant Provisioned!/i)).toBeInTheDocument();
      expect(screen.getByText('t-12345')).toBeInTheDocument();
    });

    // Click Go to Admin Dashboard
    fireEvent.click(screen.getByRole('button', { name: /go to admin dashboard/i }));
    
    expect(mockNavigate).toHaveBeenCalledWith('/admin/login');
  });

  it('displays an error if provisioning fails', async () => {
    api.getSaaSPlans.mockResolvedValue({ plans: [] });
    api.provisionTenant.mockRejectedValue(new Error('Subdomain already in use'));

    renderOnboarding();

    // Skip quickly to step 3
    fireEvent.change(screen.getByPlaceholderText('e.g. Global Foods Inc.'), { target: { name: 'tenant_name', value: 'Global Foods' } });
    fireEvent.change(screen.getByPlaceholderText('global-foods'), { target: { name: 'subdomain', value: 'global' } });
    fireEvent.change(screen.getByPlaceholderText('admin@example.com'), { target: { name: 'admin_email', value: 'a@a.com' } });
    fireEvent.click(screen.getByRole('button', { name: /continue/i }));
    
    await waitFor(() => screen.getByText(/Select a Subscription/i));
    fireEvent.click(screen.getByText('Starter'));
    fireEvent.click(screen.getByRole('button', { name: /continue/i }));
    
    await waitFor(() => screen.getByText(/Select a Template/i));
    fireEvent.click(screen.getByText('Fine Dining'));
    
    fireEvent.click(screen.getByRole('button', { name: /complete setup/i }));

    await waitFor(() => {
      expect(screen.getByText(/Subdomain already in use/i)).toBeInTheDocument();
    });
  });
});
