import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import IntegrationHub from '../IntegrationHub';
import { api } from '../../../../api';

vi.mock('../../../../api', () => ({
  api: {
    getApiKeys: vi.fn(),
    createApiKey: vi.fn(),
    revokeApiKey: vi.fn(),
    getWebhooks: vi.fn(),
    createWebhook: vi.fn(),
    deleteWebhook: vi.fn(),
    getWebhookDeliveries: vi.fn(),
    redeliverWebhook: vi.fn(),
    testDispatchWebhook: vi.fn(),
    getAggregatorChannels: vi.fn(),
  },
  default: {
    getApiKeys: vi.fn(),
    createApiKey: vi.fn(),
    revokeApiKey: vi.fn(),
    getWebhooks: vi.fn(),
    createWebhook: vi.fn(),
    deleteWebhook: vi.fn(),
    getWebhookDeliveries: vi.fn(),
    redeliverWebhook: vi.fn(),
    testDispatchWebhook: vi.fn(),
    getAggregatorChannels: vi.fn(),
  },
}));

describe('Phase 4.9 - IntegrationHub Component', () => {
  const mockApiKeys = [
    {
      id: 'key-123',
      name: 'ERP Data Syncer',
      key_prefix: 'jaya_live_sec_9f8a',
      scopes: ['orders:read', 'inventory:sync'],
      is_active: true,
      created_at: '2026-10-20T10:00:00Z',
    },
  ];

  const mockWebhooks = [
    {
      id: 'sub-456',
      target_url: 'https://erp.enterprise.com/webhooks',
      subscribed_events: ['order.created', 'inventory.depleted'],
      is_active: true,
      created_at: '2026-10-20T11:00:00Z',
    },
  ];

  const mockDeliveries = [
    {
      id: 'del-789',
      event_type: 'order.created',
      status: 'delivered',
      attempt_count: 1,
      response_status_code: 200,
      dispatched_at: '2026-10-20T11:05:00Z',
      created_at: '2026-10-20T11:05:00Z',
      payload: { order_id: 'TEST-1234', amount: 499.0 },
    },
  ];

  const mockChannels = [
    {
      channel_name: 'Zomato',
      is_active: true,
      last_sync_at: '2026-10-20T11:00:00Z',
      status: 'HEALTHY',
    },
    {
      channel_name: 'Swiggy',
      is_active: true,
      last_sync_at: '2026-10-20T11:00:00Z',
      status: 'HEALTHY',
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    api.getApiKeys.mockResolvedValue({ api_keys: mockApiKeys });
    api.getWebhooks.mockResolvedValue({ subscriptions: mockWebhooks });
    api.getWebhookDeliveries.mockResolvedValue({ deliveries: mockDeliveries });
    api.getAggregatorChannels.mockResolvedValue({ channels: mockChannels });
  });

  it('renders Integration Platform header and initial webhook subscriptions', async () => {
    render(<IntegrationHub />);

    expect(screen.getByText(/Integration Platform & Webhook Hub/i)).toBeInTheDocument();
    expect(screen.getByText('Phase 4.9')).toBeInTheDocument();

    await waitFor(() => {
      expect(api.getWebhooks).toHaveBeenCalled();
      expect(screen.getByText('https://erp.enterprise.com/webhooks')).toBeInTheDocument();
    });
  });

  it('switches to API Keys tab and renders active keys', async () => {
    render(<IntegrationHub />);

    const keysTab = screen.getByRole('button', { name: /Developer API Keys/i });
    fireEvent.click(keysTab);

    await waitFor(() => {
      expect(api.getApiKeys).toHaveBeenCalled();
      expect(screen.getByText('ERP Data Syncer')).toBeInTheDocument();
      expect(screen.getByText(/jaya_live_sec_9f8a/)).toBeInTheDocument();
    });
  });

  it('creates a new scoped API key and displays plaintext key warning', async () => {
    api.createApiKey.mockResolvedValue({
      status: 'created',
      api_key: 'jaya_live_sec_abcdef1234567890',
      key_record: {
        id: 'key-new',
        name: 'Mobile App Gateway',
        scopes: ['orders:read'],
      },
    });

    render(<IntegrationHub />);

    const keysTab = screen.getByRole('button', { name: /Developer API Keys/i });
    fireEvent.click(keysTab);

    const newKeyBtn = await screen.findByRole('button', { name: /New API Key/i });
    fireEvent.click(newKeyBtn);

    const nameInput = screen.getByPlaceholderText(/Tally ERP Sync/i);
    fireEvent.change(nameInput, { target: { value: 'Mobile App Gateway' } });
    expect(nameInput.value).toBe('Mobile App Gateway');

    const form = nameInput.closest('form');
    fireEvent.submit(form);

    await waitFor(() => {
      expect(api.createApiKey).toHaveBeenCalledWith({
        name: 'Mobile App Gateway',
        scopes: expect.arrayContaining(['orders:read']),
      });
      expect(screen.getByDisplayValue('jaya_live_sec_abcdef1234567890')).toBeInTheDocument();
    });
  });

  it('fires a test webhook dispatch event', async () => {
    api.testDispatchWebhook.mockResolvedValue({
      status: 'dispatched',
      event_type: 'order.created',
      dispatched_count: 1,
      deliveries: [{ id: 'del-new', status: 'delivered' }],
    });

    render(<IntegrationHub />);

    await waitFor(() => {
      expect(screen.getByText('https://erp.enterprise.com/webhooks')).toBeInTheDocument();
    });

    const testBtn = screen.getByRole('button', { name: /Fire Test Event/i });
    fireEvent.click(testBtn);

    await waitFor(() => {
      expect(api.testDispatchWebhook).toHaveBeenCalledWith(
        expect.objectContaining({
          event_type: 'order.created',
          simulate_success: true,
        })
      );
    });
  });

  it('switches to Delivery Logs tab and triggers manual redelivery', async () => {
    api.redeliverWebhook.mockResolvedValue({
      message: 'Webhook redelivered successfully',
      delivery: {
        id: 'del-789',
        attempt_count: 2,
        status: 'delivered',
      },
    });

    render(<IntegrationHub />);

    const logsTab = screen.getByRole('button', { name: /Delivery Logs/i });
    fireEvent.click(logsTab);

    await waitFor(() => {
      expect(api.getWebhookDeliveries).toHaveBeenCalled();
      expect(screen.getByText('order.created')).toBeInTheDocument();
      expect(screen.getByText('delivered')).toBeInTheDocument();
    });

    const retryBtn = screen.getByRole('button', { name: /Redeliver/i });
    fireEvent.click(retryBtn);

    await waitFor(() => {
      expect(api.redeliverWebhook).toHaveBeenCalledWith('del-789', { simulate_success: true });
    });
  });
});
