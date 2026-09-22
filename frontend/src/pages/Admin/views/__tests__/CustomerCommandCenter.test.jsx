import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import CustomerCommandCenter from '../CustomerCommandCenter';
import api from '../../../../api';

vi.mock('../../../../api', () => ({
  default: {
    getCustomers: vi.fn(),
    mergeCustomers: vi.fn(),
  },
}));

vi.mock('../../../../components/Toast', () => ({
  useToast: () => ({ show: vi.fn() }),
}));

describe('Phase 4.10 - CustomerCommandCenter Component', () => {
  const mockCustomers = [
    {
      id: 'cust-101',
      name: 'Rohan Sharma',
      phone: '******7890',
      email: 'rohan@example.com',
      loyalty_tier: 'Gold',
      loyalty_balance: 450,
      total_spend_paise: 2500000, // ₹25,000
      total_orders: 14,
      marketing_consent: true,
      whatsapp_consent: true,
      sms_consent: false,
      email_consent: true,
    },
    {
      id: 'cust-102',
      name: 'Pooja Verma',
      phone: '******1234',
      email: 'pooja@example.com',
      loyalty_tier: 'Silver',
      loyalty_balance: 120,
      total_spend_paise: 800000, // ₹8,000
      total_orders: 5,
      marketing_consent: false,
      whatsapp_consent: false,
      sms_consent: false,
      email_consent: false,
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    api.getCustomers.mockResolvedValue({ customers: mockCustomers });
  });

  it('renders Customer Command Center header and loads customers', async () => {
    render(<CustomerCommandCenter />);

    expect(screen.getByText(/Customer Relationship Management/i)).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();

    await waitFor(() => {
      expect(api.getCustomers).toHaveBeenCalled();
      expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
      expect(screen.getByText('Pooja Verma')).toBeInTheDocument();
      expect(screen.getByText('******7890')).toBeInTheDocument();
      expect(screen.getByText('gold')).toBeInTheDocument();
    });
  });

  it('filters customers when query search input changes', async () => {
    render(<CustomerCommandCenter />);

    await waitFor(() => {
      expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
    });

    const searchInput = screen.getByPlaceholderText(/Search by name, phone/i);
    fireEvent.change(searchInput, { target: { value: 'Rohan' } });

    await waitFor(() => {
      expect(api.getCustomers).toHaveBeenCalledWith('Rohan');
    });
  });

  it('opens Customer 360 detail drawer and displays consent registry', async () => {
    render(<CustomerCommandCenter />);

    await waitFor(() => {
      expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
    });

    const view360Btns = screen.getAllByRole('button', { name: /View 360/i });
    fireEvent.click(view360Btns[0]);

    await waitFor(() => {
      expect(screen.getByText(/Customer 360 View/i)).toBeInTheDocument();
      expect(screen.getByText(/Authoritative Consent Registry/i)).toBeInTheDocument();
      expect(screen.getAllByText('450 pts')[0]).toBeInTheDocument();
      expect(screen.getByText('WhatsApp')).toBeInTheDocument();
    });
  });

  it('opens identity merge modal and executes customer merge', async () => {
    api.mergeCustomers.mockResolvedValue({
      status: 'merged',
      target_customer_id: 'cust-101',
      transferred_points: 120,
    });

    render(<CustomerCommandCenter />);

    await waitFor(() => {
      expect(screen.getByText('Rohan Sharma')).toBeInTheDocument();
    });

    const mergeBtn = screen.getByRole('button', { name: /Merge Identity/i });
    fireEvent.click(mergeBtn);

    expect(screen.getByText(/Merge Customer Identities/i)).toBeInTheDocument();

    const selects = screen.getAllByRole('combobox');
    expect(selects.length).toBe(2);

    // Source customer (cust-102) -> Target customer (cust-101)
    fireEvent.change(selects[0], { target: { value: 'cust-102' } });
    fireEvent.change(selects[1], { target: { value: 'cust-101' } });

    const confirmMergeBtn = screen.getByRole('button', { name: /Confirm Merge/i });
    fireEvent.click(confirmMergeBtn);

    await waitFor(() => {
      expect(api.mergeCustomers).toHaveBeenCalledWith('cust-102', 'cust-101');
    });
  });
});
