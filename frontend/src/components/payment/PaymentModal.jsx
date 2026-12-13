import React, { useState } from 'react';
import { X, FlaskConical } from 'lucide-react';
import Button from '../ui/Button';
import { formatINR } from '../../utils/currency';

/** Stand-in for Razorpay while no keys are configured (DEMO_PAYMENTS). No money moves. */
export default function PaymentModal({ amount, orderNumber, onConfirm, onClose }) {
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState('');

  const handlePay = async () => {
    setProcessing(true);
    setError('');
    try {
      await onConfirm();
    } catch {
      setError('The demo payment failed. Please try again.');
      setProcessing(false);
    }
  };

  return (
    <div role="dialog" aria-modal="true" aria-label="Demo payment" className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/80 backdrop-blur">
      <div className="w-full max-w-sm rounded-2xl border border-white/15 bg-neutral-950">
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10">
          <div>
            <div className="text-xs uppercase tracking-widest text-gray-400">Order {orderNumber}</div>
            <div className="text-2xl font-bold text-white">{formatINR(amount)}</div>
          </div>
          <button onClick={onClose} disabled={processing} aria-label="Close" className="text-gray-500 hover:text-white p-1"><X size={20} /></button>
        </div>
        <div className="p-6 space-y-5 text-center">
          <FlaskConical className="mx-auto text-yellow-400" size={36} />
          <p className="text-yellow-400 font-bold uppercase tracking-widest text-sm">Demo payment</p>
          <p className="text-gray-400 text-sm">Online payments are in test mode. No real money is charged.</p>
          {error && <p className="text-red-400 text-sm">{error}</p>}
          <Button className="w-full" onClick={handlePay} isLoading={processing}>Simulate payment</Button>
        </div>
      </div>
    </div>
  );
}
