'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { ShieldCheck, Loader2, CheckCircle2 } from 'lucide-react';
import { apiFetch } from '@/lib/api';

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [devUrl, setDevUrl] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string; dev_reset_url?: string }>('/api/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email }),
      });
      setMessage(res.message);
      setDevUrl(res.dev_reset_url || null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#07080a] p-4">
      <div className="surface-card w-full max-w-md space-y-6 p-8">
        <div className="space-y-2 text-center">
          <div className="mx-auto inline-flex h-11 w-11 items-center justify-center rounded-xl bg-blue-500/10 text-blue-400">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <h1 className="text-xl font-bold text-white">Reset your password</h1>
          <p className="text-xs text-zinc-400">We&apos;ll issue a secure, single-use reset link.</p>
        </div>

        {message ? (
          <div className="space-y-3 rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-4 text-xs text-emerald-200">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>{message}</span>
            </div>
            {devUrl && (
              <p className="break-all font-mono text-[11px] text-zinc-300">
                Dev preview link: <Link href={devUrl} className="text-blue-400 underline">{devUrl}</Link>
              </p>
            )}
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-4">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-field"
              placeholder="you@company.com"
            />
            <button type="submit" disabled={loading} className="btn-accent w-full">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Send reset link'}
            </button>
          </form>
        )}

        <p className="text-center text-xs text-zinc-500">
          <Link href="/login" className="text-blue-400 hover:underline">Back to sign in</Link>
        </p>
      </div>
    </div>
  );
}
