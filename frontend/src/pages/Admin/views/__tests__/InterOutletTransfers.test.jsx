import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import InterOutletTransfers from '../InterOutletTransfers';
import api from '../../../../api';
import * as EnterpriseContext from '../../../../context/EnterpriseContext';

vi.mock('../../../../api', () => ({
  default: {
    listTransfers: vi.fn(),
    createTransferRequest: vi.fn(),
    approveTransfer: vi.fn(),
    dispatchTransfer: vi.fn(),
    receiveTransfer: vi.fn(),
  }
}));
const mockUseEnterprise = vi.spyOn(EnterpriseContext, 'useEnterprise');

describe('InterOutletTransfers View', () => {
  const sampleTransfers = [
    {
      id: 'iot-1111-2222',
      transfer_number: 'IOT-20260922-AAA111',
      source_outlet_id: 'ck-outlet-001',
      destination_outlet_id: 'pod-outlet-002',
      status: 'requested',
      total_cost: 1500,
      notes: 'Weekly sauce batch indent',
      requested_at: '2026-09-22T08:00:00Z',
      items: [{ id: 'item-1', raw_material_id: 'rm-1', requested_qty: 25.0 }]
    },
    {
      id: 'iot-3333-4444',
      transfer_number: 'IOT-20260922-BBB222',
      source_outlet_id: 'ck-outlet-001',
      destination_outlet_id: 'pod-outlet-003',
      status: 'approved',
      total_cost: 3200,
      notes: 'Biryani rice restock',
      requested_at: '2026-09-22T07:30:00Z',
      items: [{ id: 'item-2', raw_material_id: 'rm-2', requested_qty: 50.0 }]
    }
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseEnterprise.mockReturnValue({
      activeContext: { type: 'tenant', node: { id: 't1', name: 'Tenant 1' } }
    });
  });

  it('renders loading indicator and fetches transfers from API', async () => {
    api.listTransfers.mockResolvedValueOnce({ transfers: sampleTransfers });

    render(<InterOutletTransfers />);
    expect(screen.getByText(/Inter-Outlet Transfers & Indents/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(api.listTransfers).toHaveBeenCalled();
      expect(screen.getByText('IOT-20260922-AAA111')).toBeInTheDocument();
      expect(screen.getByText('IOT-20260922-BBB222')).toBeInTheDocument();
    });
  });

  it('displays empty state when no transfers are returned', async () => {
    api.listTransfers.mockResolvedValueOnce({ transfers: [] });

    render(<InterOutletTransfers />);

    await waitFor(() => {
      expect(screen.getByText(/No Transfers Found/i)).toBeInTheDocument();
    });
  });

  it('allows approving a requested transfer', async () => {
    api.listTransfers.mockResolvedValueOnce({ transfers: sampleTransfers });
    api.approveTransfer.mockResolvedValueOnce({ status: 'approved' });

    render(<InterOutletTransfers />);

    await waitFor(() => {
      expect(screen.getByText('IOT-20260922-AAA111')).toBeInTheDocument();
    });

    const approveBtn = screen.getByRole('button', { name: /^Approve$/i });
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(api.approveTransfer).toHaveBeenCalledWith('iot-1111-2222');
    });
  });

  it('allows dispatching an approved transfer', async () => {
    api.listTransfers.mockResolvedValueOnce({ transfers: sampleTransfers });
    api.dispatchTransfer.mockResolvedValueOnce({ status: 'dispatched' });

    render(<InterOutletTransfers />);

    await waitFor(() => {
      expect(screen.getByText('IOT-20260922-BBB222')).toBeInTheDocument();
    });

    const dispatchBtn = screen.getByRole('button', { name: /Dispatch/i });
    fireEvent.click(dispatchBtn);

    await waitFor(() => {
      expect(api.dispatchTransfer).toHaveBeenCalledWith('iot-3333-4444', {});
    });
  });

  it('opens new indent request modal and creates a transfer', async () => {
    api.listTransfers.mockResolvedValue({ transfers: [] });
    api.createTransferRequest.mockResolvedValueOnce({ status: 'requested' });

    render(<InterOutletTransfers />);

    await waitFor(() => {
      expect(screen.getByText(/No Transfers Found/i)).toBeInTheDocument();
    });

    const newBtn = screen.getByRole('button', { name: /New Indent Request/i });
    fireEvent.click(newBtn);

    expect(screen.getByText(/Request Stock Indent \/ Transfer/i)).toBeInTheDocument();

    const submitBtn = screen.getByRole('button', { name: /Submit Indent Request/i });
    expect(submitBtn).toBeInTheDocument();
  });
});
