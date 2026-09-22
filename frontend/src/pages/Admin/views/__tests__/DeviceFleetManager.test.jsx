import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DeviceFleetManager from '../DeviceFleetManager';
import api from '../../../../api';
import { syncEngine } from '../../../../utils/syncEngine';

vi.mock('../../../../api', () => ({
  default: {
    getDevices: vi.fn(),
    getPrinters: vi.fn(),
    getPrintJobs: vi.fn(),
    getSyncHealth: vi.fn(),
    generatePairingCode: vi.fn(),
    deactivateDevice: vi.fn(),
    mapPrinter: vi.fn(),
    deletePrinter: vi.fn(),
    testPrinter: vi.fn(),
    enqueuePrintJob: vi.fn(),
    updatePrintJobStatus: vi.fn(),
  },
}));

vi.mock('../../../../utils/syncEngine', () => ({
  syncEngine: {
    syncNow: vi.fn(),
  },
}));

describe('Phase 4.7 - DeviceFleetManager', () => {
  const mockDevices = [
    {
      id: 'dev-1',
      device_name: 'Counter Terminal 1',
      device_type: 'pos_terminal',
      device_id: 'POS-TERM-001',
      is_active: true,
      last_seen_at: '2026-10-20T10:00:00Z',
    },
  ];

  const mockPrinters = [
    {
      id: 'print-1',
      printer_name: 'Bill Printer 1',
      is_bill_printer: true,
      network_address: '192.168.1.200:9100',
      paper_width_mm: 80,
    },
  ];

  const mockPrintJobs = [
    {
      id: 'job-1',
      job_type: 'receipt',
      payload_text: 'TEST RECEIPT PRINT',
      attempts: 1,
      status: 'queued',
      created_at: '2026-10-20T10:05:00Z',
    },
    {
      id: 'job-2',
      job_type: 'kot',
      payload_text: 'KOT #120 - Tandoor Station',
      attempts: 1,
      status: 'completed',
      created_at: '2026-10-20T10:06:00Z',
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    api.getDevices.mockResolvedValue({ devices: mockDevices });
    api.getPrinters.mockResolvedValue({ printers: mockPrinters });
    api.getPrintJobs.mockResolvedValue({ print_jobs: mockPrintJobs });
    api.getSyncHealth.mockResolvedValue({
      ready: true,
      active_printers: 1,
      pending_print_jobs: 1,
      outlet_id: 'outlet-1',
    });
  });

  it('renders Hardware Fleet & Offline Sync Manager with sync health metrics', async () => {
    render(<DeviceFleetManager />);

    expect(screen.getByText(/Hardware Fleet & Offline Sync Manager/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('Ready & Online')).toBeInTheDocument();
      expect(screen.getByText('Counter Terminal 1')).toBeInTheDocument();
      expect(screen.getByText('Bill Printer 1')).toBeInTheDocument();
      expect(screen.getByText(/TEST RECEIPT PRINT/)).toBeInTheDocument();
    });
  });

  it('triggers manual offline sync via syncNow', async () => {
    syncEngine.syncNow.mockResolvedValue({ success: true, synced: [{ id: 'order-1' }] });

    render(<DeviceFleetManager />);

    const syncBtn = screen.getByRole('button', { name: /Sync Offline Queue/i });
    fireEvent.click(syncBtn);

    await waitFor(() => {
      expect(syncEngine.syncNow).toHaveBeenCalled();
    });
  });

  it('enqueues a manual test print ticket', async () => {
    api.enqueuePrintJob.mockResolvedValue({
      success: true,
      print_job: { id: 'job-test', status: 'queued' },
    });

    render(<DeviceFleetManager />);

    const enqueueBtn = screen.getByRole('button', { name: /Enqueue Test Ticket/i });
    fireEvent.click(enqueueBtn);

    await waitFor(() => {
      expect(api.enqueuePrintJob).toHaveBeenCalledWith(
        expect.objectContaining({ job_type: 'receipt' })
      );
    });
  });

  it('requeues a queued or failed print job', async () => {
    api.updatePrintJobStatus.mockResolvedValue({
      success: true,
      print_job: { id: 'job-1', status: 'queued' },
    });

    render(<DeviceFleetManager />);

    await waitFor(() => {
      expect(screen.getByText(/TEST RECEIPT PRINT/)).toBeInTheDocument();
    });

    const requeueBtn = screen.getByRole('button', { name: /Requeue/i });
    fireEvent.click(requeueBtn);

    await waitFor(() => {
      expect(api.updatePrintJobStatus).toHaveBeenCalledWith('job-1', 'queued');
    });
  });
});
