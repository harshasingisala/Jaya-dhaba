import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import FinancialCommandCenter from '../FinancialCommandCenter';
import api from '../../../../api';

vi.mock('../../../../api', () => ({
  default: {
    getEodSummary: vi.fn(),
    executeEodClose: vi.fn(),
    getCashReconciliation: vi.fn(),
    getPaymentReconciliation: vi.fn(),
    getFinancialPnl: vi.fn(),
  },
}));

describe('Phase 4.8 - FinancialCommandCenter', () => {
  const mockEodSummary = {
    outlet_id: 'outlet-1',
    date: '2026-10-20',
    can_close: true,
    blockers: [],
    financial_summary: {
      total_orders: 85,
      gross_sales_rupees: 45000,
      discount_rupees: 2500,
      tax_rupees: 2125,
      net_sales_rupees: 42500,
    },
    cash_drawer: {
      opening_cash_rupees: 5000,
      cash_sales_rupees: 22000,
      additions_rupees: 0,
      drops_rupees: 10000,
      payouts_rupees: 1200,
      expected_cash_rupees: 15800,
    },
    tender_breakdown: {
      cash_rupees: 22000,
      upi_rupees: 18000,
      card_rupees: 2500,
      aggregator_rupees: 0,
      other_rupees: 0,
    },
    existing_closure: null,
  };

  const mockCashRecon = {
    outlet_id: 'outlet-1',
    date: '2026-10-20',
    summary: {
      opening_float_rupees: 5000,
      total_cash_sales_rupees: 22000,
      total_safe_drops_rupees: 10000,
      net_variance_rupees: 0,
      is_balanced: true,
    },
    shifts: [
      {
        id: 'shift-1',
        opened_by_name: 'Cashier Aman',
        opened_at: '2026-10-20T09:00:00Z',
        opening_cash: 5000,
        total_sales_cash: 22000,
        closing_cash_declared: 27000,
        variance: 0,
        status: 'closed',
      },
    ],
  };

  const mockPaymentRecon = {
    outlet_id: 'outlet-1',
    date: '2026-10-20',
    summary: {
      total_pos_recorded_rupees: 42500,
      total_settlement_expected_rupees: 42500,
      net_discrepancy_rupees: 0,
      is_reconciled: true,
    },
    tenders: {
      UPI: {
        tx_count: 35,
        pos_total_rupees: 18000,
        settled_total_rupees: 18000,
        discrepancy: 0,
      },
      Cash: {
        tx_count: 45,
        pos_total_rupees: 22000,
        settled_total_rupees: 22000,
        discrepancy: 0,
      },
    },
  };

  const mockPnlData = {
    month: '2026-10',
    gross_sales: 450000,
    discounts: 15000,
    net_sales: 435000,
    cogs: 130500,
    payroll_expenses: 95000,
    net_operating_profit: 209500,
    provenance: {
      is_cogs_estimated: false,
      recipe_snapshot_count: 42,
    },
  };

  beforeEach(() => {
    vi.clearAllMocks();
    api.getEodSummary.mockResolvedValue(mockEodSummary);
    api.getCashReconciliation.mockResolvedValue(mockCashRecon);
    api.getPaymentReconciliation.mockResolvedValue(mockPaymentRecon);
    api.getFinancialPnl.mockResolvedValue({ financial_summary: mockPnlData });
  });

  it('renders Financial Command Center header and EOD summary metrics', async () => {
    render(<FinancialCommandCenter />);

    expect(screen.getByText(/Financial Command Center & EOD/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(api.getEodSummary).toHaveBeenCalled();
      expect(screen.getByText(/42500/)).toBeInTheDocument();
    });
  });

  it('submits EOD closure form successfully', async () => {
    api.executeEodClose.mockResolvedValue({
      success: true,
      z_report: {
        z_report_number: 'ZR-20261020-001',
        financial_summary: { gross_sales_rupees: 45000, net_sales_rupees: 42500, tax_rupees: 2125, total_orders: 85 },
        tender_breakdown: { cash_rupees: 22000, upi_rupees: 18000, card_rupees: 2500, aggregator_rupees: 0 },
        cash_drawer_reconciliation: { opening_cash_rupees: 5000, cash_sales_rupees: 22000, expected_cash_rupees: 15800, declared_cash_rupees: 15800, variance_rupees: 0 },
      },
    });

    render(<FinancialCommandCenter />);

    await waitFor(() => {
      expect(screen.getByText(/42500/)).toBeInTheDocument();
    });

    // Enter ₹500 denomination notes (31 * 500 = 15500)
    const inputs = screen.getAllByRole('spinbutton');
    fireEvent.change(inputs[0], { target: { value: '31' } });

    const executeBtn = screen.getByRole('button', { name: /Execute EOD & Generate Z-Report/i });
    await waitFor(() => {
      expect(executeBtn).not.toBeDisabled();
    });

    fireEvent.click(executeBtn);

    await waitFor(() => {
      expect(api.executeEodClose).toHaveBeenCalledWith(
        expect.objectContaining({
          closing_cash_declared_rupees: 15500,
        })
      );
    });
  });

  it('switches to Cash Drawer Reconciliation tab and renders cash shifts', async () => {
    render(<FinancialCommandCenter />);

    const cashTab = screen.getByRole('button', { name: /^Cash Drawer Reconciliation$/i });
    fireEvent.click(cashTab);

    await waitFor(() => {
      expect(api.getCashReconciliation).toHaveBeenCalled();
      expect(screen.getByText('Cashier Aman')).toBeInTheDocument();
      expect(screen.getAllByText(/22000/)[0]).toBeInTheDocument();
    });
  });

  it('switches to Payment Tender Audit tab and displays tender discrepancy audit', async () => {
    render(<FinancialCommandCenter />);

    const paymentTab = screen.getByRole('button', { name: /^Payment Tender Audit$/i });
    fireEvent.click(paymentTab);

    await waitFor(() => {
      expect(api.getPaymentReconciliation).toHaveBeenCalled();
      expect(screen.getAllByText(/18000/)[0]).toBeInTheDocument();
    });
  });

  it('switches to P&L Statement tab and displays audited exact provenance', async () => {
    render(<FinancialCommandCenter />);

    const pnlTab = screen.getByRole('button', { name: /P&L Statement \(Provenance Audited\)/i });
    fireEvent.click(pnlTab);

    await waitFor(() => {
      expect(api.getFinancialPnl).toHaveBeenCalled();
      expect(screen.getByText(/100% AUDITED EXACT DATA/i)).toBeInTheDocument();
      expect(screen.getByText(/435000/)).toBeInTheDocument();
      expect(screen.getByText('Audited Exact')).toBeInTheDocument();
    });
  });
});
