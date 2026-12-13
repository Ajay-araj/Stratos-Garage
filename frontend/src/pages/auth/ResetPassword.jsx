import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import api from '../../services/api';
import { getErrorMessage } from '../../utils/errors';
import GlassCard from '../../components/ui/GlassCard';
import Input from '../../components/ui/Input';
import Button from '../../components/ui/Button';

/** Opened from the link in the password reset email: /reset-password?token=... */
export default function ResetPassword() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';
  const navigate = useNavigate();
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');

  const reset = useMutation({
    mutationFn: () => api.post('users/auth/reset-password/', {
      token, new_password: password, new_password2: confirm,
    }),
    onSuccess: () => navigate('/login', { state: { message: 'Password changed. You can now sign in.' } }),
  });
  const mismatch = confirm && password !== confirm ? 'Passwords do not match.' : '';

  return (
    <div className="min-h-screen flex items-center justify-center bg-black px-4">
      <GlassCard className="w-full max-w-md p-8">
        <h2 className="text-2xl font-bold text-white mb-4">CHOOSE A NEW PASSWORD</h2>
        {token ? (
          <form onSubmit={(e) => { e.preventDefault(); if (!mismatch) reset.mutate(); }} className="space-y-4">
            <Input label="New password" type="password" minLength={8} required autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            <Input label="Repeat password" type="password" minLength={8} required autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} error={mismatch} />
            {reset.isError && <p className="text-red-400 text-sm">{getErrorMessage(reset.error)}</p>}
            <Button type="submit" className="w-full" isLoading={reset.isPending}>SAVE PASSWORD</Button>
          </form>
        ) : (
          <p className="text-red-400">This reset link is incomplete.</p>
        )}
        <Link to="/forgot-password" className="block mt-6 text-center text-xs tracking-widest text-gray-500 hover:text-white">REQUEST A NEW LINK</Link>
      </GlassCard>
    </div>
  );
}
