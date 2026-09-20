import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PurchaseOrderManager from '../PurchaseOrderManager';
import GoodsReceiptManager from '../GoodsReceiptManager';
import api from '../../../../api';
import { EnterpriseProvider } from '../../../../context/EnterpriseContext';
import { ToastProvider } from '../../../../context/ToastContext';

vi.mock('../../../../api', () => ({
  default: {
    listPurchaseOrders: vi.fn(),
    listSuppliers: vi.fn(),
    updatePurchaseOrderStatus: vi.fn(),
    createPurchaseOrder: vi.fn(),
    listGoodsReceipts: vi.fn(),
    createGoodsReceipt: vi.fn(),
  }
}));

vi.mock('../../../../context/AuthContext', () => ({
  useAuth: () => ({ user: { id: 'admin' }, accessToken: 'token' })
}));

global.fetch = vi.fn(() => 
  Promise.resolve({
    ok: true,
    json: () => Promise.resolve({ data: { hierarchy: [] } })
  })
);

const renderWithContext = (ui) => {
  return render(
    <ToastProvider>
      <EnterpriseProvider>
        {ui}
      </EnterpriseProvider>
    </ToastProvider>
  );
};

describe('PurchaseOrderManager', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders POs and supports state transitions', async () => {
    api.listPurchaseOrders.mockResolvedValue({
      data: [
        { id: 'po-1', po_number: 'PO-001', supplier_name: 'Fresh Farms', total_amount: 1500, status: 'draft' },
        { id: 'po-2', po_number: 'PO-002', supplier_name: 'Meat Co', total_amount: 3000, status: 'submitted' }
      ]
    });
    api.listSuppliers.mockResolvedValue({ suppliers: [] });
    api.updatePurchaseOrderStatus.mockResolvedValue({});

    renderWithContext(<PurchaseOrderManager />);

    await waitFor(() => {
      expect(screen.getByText('PO-001')).toBeInTheDocument();
      expect(screen.getByText('PO-002')).toBeInTheDocument();
    });

    // Check status badges
    expect(screen.getByText('draft')).toBeInTheDocument();
    expect(screen.getByText('submitted')).toBeInTheDocument();

    // Click submit on draft PO
    const submitBtn = screen.getByTitle('Submit');
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(api.updatePurchaseOrderStatus).toHaveBeenCalledWith('po-1', { status: 'submitted' });
    });
  });
});

describe('GoodsReceiptManager', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('handles partial GRN creation', async () => {
    api.listGoodsReceipts.mockResolvedValue({ data: [] });
    api.listPurchaseOrders.mockResolvedValue({
      data: [
        { id: 'po-2', po_number: 'PO-002', supplier_name: 'Meat Co', total_amount: 3000, status: 'approved' }
      ]
    });
    api.createGoodsReceipt.mockResolvedValue({});

    renderWithContext(<GoodsReceiptManager />);

    await waitFor(() => {
      expect(screen.getByText(/No Goods Receipts found/i)).toBeInTheDocument();
    });

    // Open receive goods modal
    fireEvent.click(screen.getByText(/Receive Goods/i));

    // Fill form
    await waitFor(() => {
      expect(screen.getByText(/Record Goods Receipt/i)).toBeInTheDocument();
    });

    fireEvent.change(document.querySelector('select[name="purchase_order_id"]'), { target: { value: 'po-2' } });
    fireEvent.change(document.querySelector('input[name="supplier_id"]'), { target: { name: 'supplier_id', value: 'sup-1' } });
    fireEvent.change(document.querySelector('input[name="supplier_invoice_ref"]'), { target: { value: 'INV-1001' } });
    fireEvent.change(document.querySelector('input[name="raw_material_id"]'), { target: { value: 'item-1' } });
    fireEvent.change(document.querySelector('input[name="received_quantity"]'), { target: { value: '10' } });
    fireEvent.change(document.querySelector('input[name="unit"]'), { target: { value: 'kg' } });
    fireEvent.change(document.querySelector('input[name="unit_cost"]'), { target: { value: '50' } });

    // Submit
    fireEvent.click(screen.getByRole('button', { name: /Record Receipt/i }));
    console.log(api.createGoodsReceipt.mock.calls);
    await waitFor(() => {
      expect(api.createGoodsReceipt).toHaveBeenCalledWith({
        purchase_order_id: 'po-2',
        supplier_id: 'sup-1',
        supplier_invoice_ref: 'INV-1001',
        notes: '',
        items: [{
          raw_material_id: 'item-1',
          received_quantity: 10,
          unit: 'kg',
          actual_unit_cost: 50,
          batch_number: '',
          expiry_date: null
        }]
      });
    });
  });
});
