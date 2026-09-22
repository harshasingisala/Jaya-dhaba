import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import PinEntryPad from '../PinEntryPad';
import { StaffProvider } from '../../../../context/StaffContext';
import api from '../../../../api';

vi.mock('../../../../api', () => ({
  default: {
    authenticateStaffPin: vi.fn(),
  },
}));

function renderPinEntryPad(props = {}) {
  return render(
    <StaffProvider>
      <PinEntryPad {...props} />
    </StaffProvider>
  );
}

describe('PinEntryPad (Phase 4.5B)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders employee code input step initially', () => {
    renderPinEntryPad();

    expect(screen.getByText('Staff Sign-In')).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/Employee Code/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Continue/i })).toBeInTheDocument();
  });

  it('validates employee code is not empty before advancing to PIN step', () => {
    renderPinEntryPad();

    const continueBtn = screen.getByRole('button', { name: /Continue/i });
    fireEvent.click(continueBtn);

    expect(screen.getByText('Enter employee code')).toBeInTheDocument();
    expect(screen.queryByText(/Enter PIN for/i)).not.toBeInTheDocument();
  });

  it('advances to PIN step when employee code is entered and accepts keypad input', async () => {
    renderPinEntryPad();

    const input = screen.getByPlaceholderText(/Employee Code/i);
    fireEvent.change(input, { target: { value: 'E001' } });
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));

    expect(screen.getByText(/Enter PIN for E001/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '1' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'CLR' })).toBeInTheDocument();
  });

  it('handles successful PIN authentication and calls onAuthenticated', async () => {
    const onAuthenticatedMock = vi.fn();
    api.authenticateStaffPin.mockResolvedValueOnce({
      success: true,
      staff_token: 'valid.token.jwt',
      staff: {
        id: 'u-1',
        name: 'Staff One',
        role_title: 'Cashier',
        employee_code: 'E001',
      },
    });

    renderPinEntryPad({ onAuthenticated: onAuthenticatedMock });

    // Step 1: Code
    fireEvent.change(screen.getByPlaceholderText(/Employee Code/i), { target: { value: 'E001' } });
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));

    // Step 2: PIN (4 digits: 1, 2, 3, 4)
    fireEvent.click(screen.getByRole('button', { name: '1' }));
    fireEvent.click(screen.getByRole('button', { name: '2' }));
    fireEvent.click(screen.getByRole('button', { name: '3' }));
    fireEvent.click(screen.getByRole('button', { name: '4' }));

    await waitFor(() => {
      expect(api.authenticateStaffPin).toHaveBeenCalledWith('E001', '1234');
      expect(onAuthenticatedMock).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Staff One' })
      );
    });
  });

  it('displays error message on invalid PIN (401)', async () => {
    const error = new Error('Invalid PIN');
    error.status = 401;
    api.authenticateStaffPin.mockRejectedValueOnce(error);

    renderPinEntryPad();

    fireEvent.change(screen.getByPlaceholderText(/Employee Code/i), { target: { value: 'E001' } });
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));

    // Type 4 digits
    fireEvent.click(screen.getByRole('button', { name: '9' }));
    fireEvent.click(screen.getByRole('button', { name: '9' }));
    fireEvent.click(screen.getByRole('button', { name: '9' }));
    fireEvent.click(screen.getByRole('button', { name: '9' }));

    await waitFor(() => {
      expect(screen.getByText('Invalid PIN')).toBeInTheDocument();
    });
  });

  it('displays rate limiting message on 429 status', async () => {
    const error = new Error('Too many requests');
    error.status = 429;
    api.authenticateStaffPin.mockRejectedValueOnce(error);

    renderPinEntryPad();

    fireEvent.change(screen.getByPlaceholderText(/Employee Code/i), { target: { value: 'E001' } });
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));

    // Type 4 digits
    fireEvent.click(screen.getByRole('button', { name: '1' }));
    fireEvent.click(screen.getByRole('button', { name: '2' }));
    fireEvent.click(screen.getByRole('button', { name: '3' }));
    fireEvent.click(screen.getByRole('button', { name: '4' }));

    await waitFor(() => {
      expect(screen.getByText('Too many attempts. Please wait.')).toBeInTheDocument();
    });
  });

  it('allows navigating back to employee code step', () => {
    renderPinEntryPad();

    fireEvent.change(screen.getByPlaceholderText(/Employee Code/i), { target: { value: 'E001' } });
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));

    const backBtn = screen.getByRole('button', { name: /Change employee code/i });
    fireEvent.click(backBtn);

    expect(screen.getByPlaceholderText(/Employee Code/i)).toBeInTheDocument();
  });
});
