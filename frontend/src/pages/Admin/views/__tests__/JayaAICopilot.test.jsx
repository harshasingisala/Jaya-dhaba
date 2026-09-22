import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import JayaAICopilot from '../JayaAICopilot';
import api from '../../../../api';

vi.mock('../../../../api', () => ({
  default: {
    executeAiQuery: vi.fn(),
    explainAiMetric: vi.fn(),
    previewAiAction: vi.fn(),
    confirmAiAction: vi.fn(),
    rollbackAiAction: vi.fn(),
    getAiForecast: vi.fn(),
    getAiMenuMatrix: vi.fn(),
    getAiChurnRisks: vi.fn(),
    getAiUpsellRules: vi.fn(),
    getAiActionLogs: vi.fn(),
  },
}));

vi.mock('../../../../components/Toast', () => ({
  useToast: () => ({ show: vi.fn() }),
}));

// Mock recharts ResponsiveContainer to avoid size measuring issues in jsdom
vi.mock('recharts', async () => {
  const original = await vi.importActual('recharts');
  return {
    ...original,
    ResponsiveContainer: ({ children }) => <div className="recharts-responsive-container">{children}</div>,
  };
});

describe('Phase 4.11 - JayaAICopilot Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it('renders JayaAI Copilot header and initial chat state', () => {
    render(<JayaAICopilot />);

    expect(screen.getByText('JayaAI Copilot')).toBeInTheDocument();
    expect(screen.getByText('Enterprise v4.11')).toBeInTheDocument();
    expect(screen.getByText(/Namaste! I am JayaAI/i)).toBeInTheDocument();
    expect(screen.getByText("Today's Sales")).toBeInTheDocument();
    expect(screen.getByText('Peak Hours')).toBeInTheDocument();
  });

  it('submits a query via quick chip and renders query result', async () => {
    api.executeAiQuery.mockResolvedValue({
      query_title: 'Peak Rush Hours',
      explanation: 'Peak rush hour observed between 20:00 - 21:00 with 54 orders.',
      metrics: {
        peak_hour: '20:00 - 21:00',
        orders_analyzed: 142,
      },
      is_estimated: false,
      source_data_references: 'Order Table (Audited)',
    });

    render(<JayaAICopilot />);

    const peakHoursChip = screen.getByText('Peak Hours');
    fireEvent.click(peakHoursChip);

    await waitFor(() => {
      expect(api.executeAiQuery).toHaveBeenCalledWith('What are our peak rush hours?');
      expect(screen.getByText('20:00 - 21:00')).toBeInTheDocument();
      expect(screen.getByText(/Audited Exact/i)).toBeInTheDocument();
    });
  });

  it('switches to Demand Forecasting tab and renders forecast data', async () => {
    api.getAiForecast.mockResolvedValue({
      forecasts: [
        {
          forecast_date: '2026-10-21',
          predicted_order_volume: 48,
          confidence_lower: 45,
          confidence_upper: 51,
          model: 'Holt-Winters',
        },
        {
          forecast_date: '2026-10-22',
          predicted_order_volume: 52,
          confidence_lower: 48,
          confidence_upper: 55,
          model: 'Holt-Winters',
        },
      ],
    });

    render(<JayaAICopilot />);

    const forecastTab = screen.getByRole('button', { name: /Demand Forecasting/i });
    fireEvent.click(forecastTab);

    await waitFor(() => {
      expect(api.getAiForecast).toHaveBeenCalledWith(7);
      expect(screen.getByText('2026-10-21')).toBeInTheDocument();
      expect(screen.getByText('48 orders')).toBeInTheDocument();
    });
  });

  it('switches to BCG Menu Matrix tab and displays menu quadrants', async () => {
    api.getAiMenuMatrix.mockResolvedValue({
      quadrant_breakdown: {
        stars: [{ id: '1' }],
        plowhorses: [{ id: '2' }],
        puzzles: [],
        dogs: [],
      },
      matrix: [
        {
          item_name: 'Paneer Butter Masala',
          quadrant: 'STAR',
          sales_volume: 85,
          total_revenue: 35000,
          gross_profit: 22000,
          recommended_action: 'Maintain consistency',
        },
        {
          item_name: 'Tandoori Roti',
          quadrant: 'PLOWHORSE',
          sales_volume: 320,
          total_revenue: 16000,
          gross_profit: 7200,
          recommended_action: 'Optimize flour margin',
        },
      ],
    });

    render(<JayaAICopilot />);

    const matrixTab = screen.getByRole('button', { name: /BCG Menu Matrix/i });
    fireEvent.click(matrixTab);

    await waitFor(() => {
      expect(api.getAiMenuMatrix).toHaveBeenCalled();
      expect(screen.getByText('Paneer Butter Masala')).toBeInTheDocument();
      expect(screen.getByText('Tandoori Roti')).toBeInTheDocument();
      expect(screen.getByText('STAR')).toBeInTheDocument();
    });
  });

  it('switches to Action Audit Ledger tab and displays audit log entries', async () => {
    api.getAiActionLogs.mockResolvedValue({
      action_logs: [
        {
          action_id: 'act-001',
          action_type: 'ITEM_86',
          status: 'EXECUTED',
          actor_role: 'manager',
          created_at: '2026-10-20T12:00:00Z',
          executed_at: '2026-10-20T12:00:00Z',
          rollback_available: true,
        },
      ],
    });

    render(<JayaAICopilot />);

    const logsTab = screen.getByRole('button', { name: /Action Audit Ledger/i });
    fireEvent.click(logsTab);

    await waitFor(() => {
      expect(api.getAiActionLogs).toHaveBeenCalled();
      expect(screen.getByText('act-001')).toBeInTheDocument();
      expect(screen.getByText('ITEM_86')).toBeInTheDocument();
      expect(screen.getByText('EXECUTED')).toBeInTheDocument();
    });
  });
});
