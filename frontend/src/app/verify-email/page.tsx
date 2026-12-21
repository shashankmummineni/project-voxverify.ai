'use client';

import React, { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import { apiFetch } from '@/lib/api';

function VerifyEmailContent() {
  const params = useSearchParams();
  const token = params.get('token') || '';
  const [status, setStatus] = useState<'loading' | 'ok' | 'error'>('loading');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (!token) {
      setStatus('error');
      setMsg('Missing verification token.');
      return;
    }
    apiFetch('/api/auth/verify-email', {
      method: 'POST',
      body: JSON.stringify({ token }),
    })
      .then(() => setStatus('ok'))
      .catch((err: any) => {
        setStatus('error');
        setMsg(err?.message || 'Verification failed.');
      });
  }, [token]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#07080a] p-4">
      <div className="surface-card w-full max-w-md space-y-4 p-8 text-center">
        {status === 'loading' && <Loader2 className="mx-auto h-8 w-8 animate-spin text-blue-400" />}
        {status === 'ok' && (
          <>
            <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-400" />
            <h1 className="text-lg font-bold text-white">Email verified</h1>
            <Link href="/dashboard" className="btn-primary w-full">Go to dashboard</Link>
          </>
        )}
        {status === 'error' && (
          <>
            <AlertCircle className="mx-auto h-10 w-10 text-rose-400" />
            <h1 className="text-lg font-bold text-white">Verification failed</h1>
            <p className="text-xs text-zinc-400">{msg}</p>
            <Link href="/login" className="btn-secondary w-full">Back to sign in</Link>
          </>
        )}
      </div>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#07080a]" />}>
      <VerifyEmailContent />
    </Suspense>
  );
}
