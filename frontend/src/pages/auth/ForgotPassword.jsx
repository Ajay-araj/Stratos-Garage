import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import api from '../../services/api';
import { getErrorMessage } from '../../utils/errors';
import GlassCard from '../../components/ui/GlassCard';
import Input from '../../components/ui/Input';
import Button from '../../components/ui/Button';

export default function ForgotPassword() {
  const [email, setEmail] = useState('');
  const request = useMutation({
    mutationFn: () => api.post('users/auth/forgot-password/', { email: email.trim() }),
  });

  return (
    <div className="min-h-screen flex items-center justify-center bg-black px-4">
      <GlassCard className="w-full max-w-md p-8">
        <h2 className="text-2xl font-bold text-white mb-4">RESET PASSWORD</h2>
        {request.isSuccess ? (
          <p className="text-green-400">If this email is registered, a reset link is on its way. Check your spam folder too.</p>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); request.mutate(); }} className="space-y-4">
            <Input label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
            {request.isError && <p className="text-red-400 text-sm">{getErrorMessage(request.error)}</p>}
            <Button type="submit" className="w-full" isLoading={request.isPending}>SEND LINK</Button>
          </form>
        )}
        <Link to="/login" className="block mt-6 text-center text-xs tracking-widest text-gray-500 hover:text-white">BACK TO LOGIN</Link>
      </GlassCard>
    </div>
  );
}
