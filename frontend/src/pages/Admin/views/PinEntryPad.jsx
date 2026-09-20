/**
 * PinEntryPad — Secure numeric PIN entry for POS staff authentication.
 * 
 * Design: Full-screen overlay with a premium numeric keypad.
 * Features:
 * - Employee code input + 4-6 digit PIN
 * - Masked PIN display (dots)
 * - Haptic-style key animations
 * - Rate limit feedback (429)
 * - Auto-submit on PIN length
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import { KeyRound, User, Loader2, X, AlertCircle, ShieldCheck } from 'lucide-react';
import api from '../../../api';
import { useStaff } from '../../../context/StaffContext';

const PIN_LENGTH = 4;

const NUM_KEYS = [
  ['1', '2', '3'],
  ['4', '5', '6'],
  ['7', '8', '9'],
  ['CLR', '0', '⌫'],
];

export default function PinEntryPad({ onAuthenticated, onCancel }) {
  const { setStaffSession, activeStaff } = useStaff();
  const [employeeCode, setEmployeeCode] = useState('');
  const [pin, setPin] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [step, setStep] = useState('code'); // 'code' | 'pin'
  const [shakeKey, setShakeKey] = useState(false);
  const codeInputRef = useRef(null);

  useEffect(() => {
    if (step === 'code' && codeInputRef.current) {
      codeInputRef.current.focus();
    }
  }, [step]);

  const handleCodeSubmit = useCallback(() => {
    const trimmed = employeeCode.trim();
    if (!trimmed) {
      setError('Enter employee code');
      return;
    }
    setError('');
    setStep('pin');
    setPin('');
  }, [employeeCode]);

  const handlePinKey = useCallback((key) => {
    setError('');
    if (key === 'CLR') {
      setPin('');
      return;
    }
    if (key === '⌫') {
      setPin(p => p.slice(0, -1));
      return;
    }
    setPin(p => {
      const next = p + key;
      if (next.length > 6) return p; // Max 6 digits
      return next;
    });
  }, []);

  // Auto-submit when PIN reaches expected length
  useEffect(() => {
    if (pin.length >= PIN_LENGTH && step === 'pin' && !loading) {
      handleSubmit();
    }
  }, [pin]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSubmit = useCallback(async () => {
    if (loading) return;
    if (pin.length < PIN_LENGTH) {
      setError(`PIN must be at least ${PIN_LENGTH} digits`);
      return;
    }

    setLoading(true);
    setError('');
    try {
      const result = await api.authenticateStaffPin(employeeCode.trim(), pin);
      
      if (result.success && result.staff_token && result.staff) {
        setStaffSession(result.staff, result.staff_token);
        onAuthenticated?.(result.staff);
      } else {
        setError(result.message || 'Authentication failed');
        setShakeKey(true);
        setTimeout(() => setShakeKey(false), 500);
        setPin('');
      }
    } catch (err) {
      const msg = err?.payload?.message || err?.message || 'Authentication failed';
      if (err?.status === 429) {
        setError('Too many attempts. Please wait.');
      } else if (err?.status === 401) {
        setError('Invalid PIN');
      } else {
        setError(msg);
      }
      setShakeKey(true);
      setTimeout(() => setShakeKey(false), 500);
      setPin('');
    } finally {
      setLoading(false);
    }
  }, [pin, employeeCode, loading, setStaffSession, onAuthenticated]);

  const handleKeyDown = useCallback((e) => {
    if (step === 'code' && e.key === 'Enter') {
      handleCodeSubmit();
    }
  }, [step, handleCodeSubmit]);

  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center"
         style={{ background: 'linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%)' }}>
      
      {/* Cancel button */}
      {onCancel && (
        <button
          onClick={onCancel}
          className="absolute top-6 right-6 text-white/50 hover:text-white/90 transition-colors"
          aria-label="Cancel PIN entry"
        >
          <X size={28} />
        </button>
      )}

      <div className="w-full max-w-sm mx-4">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl mb-4"
               style={{ background: 'linear-gradient(135deg, #e94560, #c23616)' }}>
            <ShieldCheck size={32} className="text-white" />
          </div>
          <h2 className="text-2xl font-bold text-white tracking-tight">
            Staff Sign-In
          </h2>
          <p className="text-white/50 text-sm mt-1">
            {step === 'code' ? 'Enter your employee code' : `Enter PIN for ${employeeCode}`}
          </p>
        </div>

        {/* Employee Code Step */}
        {step === 'code' && (
          <div className="space-y-4">
            <div className="relative">
              <User size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-white/40" />
              <input
                ref={codeInputRef}
                type="text"
                value={employeeCode}
                onChange={(e) => { setEmployeeCode(e.target.value.toUpperCase()); setError(''); }}
                onKeyDown={handleKeyDown}
                placeholder="Employee Code (e.g. E001)"
                className="w-full pl-12 pr-4 py-4 rounded-xl text-white text-lg font-mono tracking-wider
                           border border-white/10 focus:border-white/30 focus:ring-2 focus:ring-white/10
                           outline-none transition-all"
                style={{ background: 'rgba(255,255,255,0.06)' }}
                autoComplete="off"
                spellCheck="false"
              />
            </div>
            <button
              onClick={handleCodeSubmit}
              className="w-full py-4 rounded-xl text-white font-semibold text-lg transition-all
                         hover:opacity-90 active:scale-[0.98]"
              style={{ background: 'linear-gradient(135deg, #e94560, #c23616)' }}
            >
              Continue
            </button>
          </div>
        )}

        {/* PIN Entry Step */}
        {step === 'pin' && (
          <div className="space-y-6">
            {/* PIN Dots Display */}
            <div className={`flex justify-center gap-3 ${shakeKey ? 'animate-[shake_0.5s_ease-in-out]' : ''}`}>
              {Array.from({ length: 6 }).map((_, i) => (
                <div
                  key={i}
                  className={`w-4 h-4 rounded-full transition-all duration-200 ${
                    i < pin.length
                      ? 'bg-white scale-110'
                      : 'bg-white/15 border border-white/20'
                  }`}
                />
              ))}
            </div>

            {/* Numeric Keypad */}
            <div className="grid grid-cols-3 gap-3">
              {NUM_KEYS.flat().map((key) => (
                <button
                  key={key}
                  onClick={() => handlePinKey(key)}
                  disabled={loading}
                  className={`py-5 rounded-xl text-xl font-semibold transition-all
                    active:scale-95 select-none
                    ${key === 'CLR' || key === '⌫'
                      ? 'text-white/60 hover:text-white hover:bg-white/10 text-base'
                      : 'text-white hover:bg-white/15'
                    }`}
                  style={{ background: key === 'CLR' || key === '⌫' ? 'transparent' : 'rgba(255,255,255,0.06)' }}
                >
                  {key}
                </button>
              ))}
            </div>

            {/* Back to code */}
            <button
              onClick={() => { setStep('code'); setPin(''); setError(''); }}
              className="w-full py-3 text-white/50 hover:text-white/80 text-sm transition-colors"
            >
              ← Change employee code
            </button>
          </div>
        )}

        {/* Error Display */}
        {error && (
          <div className="mt-4 flex items-center gap-2 text-red-400 text-sm justify-center animate-[fadeIn_0.2s_ease-out]">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        {/* Loading Indicator */}
        {loading && (
          <div className="mt-4 flex items-center gap-2 text-white/60 text-sm justify-center">
            <Loader2 size={16} className="animate-spin" />
            <span>Verifying...</span>
          </div>
        )}

        {/* Currently logged in staff indicator */}
        {activeStaff && (
          <div className="mt-6 text-center text-white/30 text-xs">
            Currently: {activeStaff.name} ({activeStaff.employee_code})
          </div>
        )}
      </div>

      {/* Shake animation keyframes */}
      <style>{`
        @keyframes shake {
          0%, 100% { transform: translateX(0); }
          20% { transform: translateX(-8px); }
          40% { transform: translateX(8px); }
          60% { transform: translateX(-6px); }
          80% { transform: translateX(6px); }
        }
        @keyframes fadeIn {
          from { opacity: 0; transform: translateY(-4px); }
          to { opacity: 1; transform: translateY(0); }
        }
      `}</style>
    </div>
  );
}
