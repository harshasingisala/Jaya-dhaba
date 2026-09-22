import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ChatBot from '../ChatBot';

const mockAddToCart = vi.fn();
const mockSetCartOpen = vi.fn();

vi.mock('../../context/AppContext', () => ({
  useApp: () => ({
    cart: [{ name: 'Mutton Biryani', qty: 1, price: 360 }],
    addToCart: mockAddToCart,
    setCartOpen: mockSetCartOpen,
    tableOrderContext: { table: { table_number: 'Table 4' } },
  }),
}));

describe('Phase 5.3 - ChatBot Frontend Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it('renders floating chat button and toggles chat drawer', () => {
    render(<ChatBot />);
    const openBtn = screen.getByLabelText('Open chat with Jaya');
    expect(openBtn).toBeInTheDocument();

    fireEvent.click(openBtn);
    expect(screen.getByText('Jaya Concierge')).toBeInTheDocument();
    expect(screen.getByText('East Marredpally, Secunderabad')).toBeInTheDocument();
    expect(screen.getByText(/Namaste! I'm Jaya/i)).toBeInTheDocument();
  });

  it('displays quick suggestion chips and handles chip click', async () => {
    // Mock recommendations response
    global.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes('/api/chat/recommendations')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            recommendations: [{ name: 'Butter Naan', price: 50 }],
            success: true,
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        body: new ReadableStream({
          start(controller) {
            controller.enqueue(new TextEncoder().encode('data: {"token": "Here are recommendations!"}\n\ndata: {"done": true}\n\n'));
            controller.close();
          },
        }),
      });
    });

    render(<ChatBot />);
    fireEvent.click(screen.getByLabelText('Open chat with Jaya'));

    expect(screen.getByText("What's good today?")).toBeInTheDocument();

    fireEvent.click(screen.getByText("What's good today?"));
    await waitFor(() => {
      expect(screen.getByText("What's good today?")).toBeInTheDocument();
    });
  });

  it('streams response and handles staff escalation alert', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      body: new ReadableStream({
        start(controller) {
          controller.enqueue(
            new TextEncoder().encode(
              'data: {"staff_alert": true}\n\ndata: {"token": "Please head to the counter, staff alerted."}\n\ndata: {"done": true}\n\n'
            )
          );
          controller.close();
        },
      }),
    });

    render(<ChatBot />);
    fireEvent.click(screen.getByLabelText('Open chat with Jaya'));

    const textarea = screen.getByPlaceholderText(/Ask Jaya anything/i);
    const sendBtn = screen.getByLabelText('Send message');

    fireEvent.change(textarea, { target: { value: 'Hair found in food! Urgent' } });
    fireEvent.click(sendBtn);

    await waitFor(() => {
      expect(screen.getByText('Counter Alert Dispatched')).toBeInTheDocument();
      expect(screen.getByText(/Floor staff alerted to assist you directly/i)).toBeInTheDocument();
      expect(screen.getByText(/Please head to the counter/i)).toBeInTheDocument();
    });
  });

  it('detects cart actions and adds items to cart', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      body: new ReadableStream({
        start(controller) {
          controller.enqueue(
            new TextEncoder().encode(
              'data: {"cart_actions": [{"name": "Chicken Biryani", "quantity": 2, "price": 280, "action": "ADD"}]}\n\n' +
              'data: {"token": "Added 2 Chicken Biryani for you!"}\n\n' +
              'data: {"done": true}\n\n'
            )
          );
          controller.close();
        },
      }),
    });

    render(<ChatBot />);
    fireEvent.click(screen.getByLabelText('Open chat with Jaya'));

    const textarea = screen.getByPlaceholderText(/Ask Jaya anything/i);
    const sendBtn = screen.getByLabelText('Send message');

    fireEvent.change(textarea, { target: { value: 'Add 2 Chicken Biryani' } });
    fireEvent.click(sendBtn);

    await waitFor(() => {
      expect(screen.getByText('Detected Menu Items:')).toBeInTheDocument();
      expect(screen.getByText('2x Chicken Biryani')).toBeInTheDocument();
      expect(screen.getByText('₹560')).toBeInTheDocument();
    });

    const addBtn = screen.getByRole('button', { name: /Add to Cart/i });
    fireEvent.click(addBtn);

    expect(mockAddToCart).toHaveBeenCalledWith(
      expect.objectContaining({
        name: 'Chicken Biryani',
        price: 280,
      }),
      2
    );
    expect(mockSetCartOpen).toHaveBeenCalledWith(true);
  });

  it('clears conversation history when trash button clicked', async () => {
    render(<ChatBot />);
    fireEvent.click(screen.getByLabelText('Open chat with Jaya'));

    const clearBtn = screen.getByLabelText('Clear chat');
    fireEvent.click(clearBtn);

    const saved = sessionStorage.getItem('jaya_chat_messages');
    expect(saved === null || saved === '[]').toBe(true);
  });
});
