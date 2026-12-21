'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Lock, Download, Trash2, Shield, Laptop, CheckCircle2, AlertCircle } from 'lucide-react';
import { apiFetch, formatDate } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';

interface SessionRow {
  id: string;
  user_agent: string;
  ip_address: string;
  created_at: string;
  is_current: boolean;
}

export default function PrivacySecurityPage() {
  const { user, refreshUser, logout } = useAuth();
  const router = useRouter();
  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [qr, setQr] = useState<string | null>(null);
  const [mfaCode, setMfaCode] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadSessions = () => {
    apiFetch<SessionRow[]>('/api/auth/sessions').then(setSessions).catch(() => {});
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const setupMfa = async () => {
    setErr(null);
    setMsg(null);
    const res = await apiFetch<{ qr_code_b64: string }>('/api/auth/mfa/setup', { method: 'POST' });
    setQr(res.qr_code_b64);
  };

  const enableMfa = async () => {
    setErr(null);
    try {
      await apiFetch('/api/auth/mfa/enable', { method: 'POST', body: JSON.stringify({ code: mfaCode }) });
      setQr(null);
      setMfaCode('');
      setMsg('TOTP MFA enabled successfully.');
      await refreshUser();
    } catch (e: any) {
      setErr(e?.message || 'Invalid MFA code.');
    }
  };

  const disableMfa = async () => {
    setErr(null);
    try {
      await apiFetch('/api/auth/mfa/disable', { method: 'POST', body: JSON.stringify({ code: mfaCode }) });
      setMfaCode('');
      setMsg('MFA disabled.');
      await refreshUser();
    } catch (e: any) {
      setErr(e?.message || 'Invalid MFA code.');
    }
  };

  const exportData = async () => {
    const data = await apiFetch<Record<string, unknown>>('/api/account/export');
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `voxverify-data-export.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const revokeSession = async (id: string) => {
    await apiFetch(`/api/auth/sessions/${id}`, { method: 'DELETE' });
    loadSessions();
  };

  const deleteAccount = async () => {
    if (!confirm('Permanently delete your account and all verification records?')) return;
    try {
      await apiFetch('/api/account', { method: 'DELETE' });
      await logout();
      router.push('/');
    } catch (e: any) {
      setErr(e?.message || 'Could not delete account.');
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <Lock className="h-5 w-5 text-emerald-400" /> Privacy &amp; Security
        </h1>
        <p className="text-sm text-zinc-400">Manage MFA, active sessions, data exports, and permanent account deletion.</p>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4" /> {msg}
        </div>
      )}
      {err && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
          <AlertCircle className="h-4 w-4" /> {err}
        </div>
      )}

      {/* MFA */}
      <div className="surface-card space-y-4 p-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Shield className="h-4 w-4 text-violet-400" /> Two-Factor Authentication (TOTP MFA)
            </h2>
            <p className="text-xs text-zinc-400">Protect your account and admin console with an authenticator app.</p>
          </div>
          <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${user?.mfa_enabled ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400' : 'border-white/[0.1] bg-white/[0.04] text-zinc-400'}`}>
            {user?.mfa_enabled ? 'Enabled' : 'Disabled'}
          </span>
        </div>

        {!user?.mfa_enabled ? (
          qr ? (
            <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center">
              <img src={qr} alt="MFA QR code" className="h-36 w-36 rounded-xl bg-white p-2" />
              <div className="space-y-2">
                <p className="text-xs text-zinc-300">Scan with Google Authenticator / Authy and enter the 6-digit code:</p>
                <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="123456" className="input-field max-w-[180px] font-mono" />
                <button type="button" onClick={enableMfa} className="btn-primary !py-2 !text-xs">Verify &amp; enable MFA</button>
              </div>
            </div>
          ) : (
            <button type="button" onClick={setupMfa} className="btn-secondary !py-2 !text-xs">Setup TOTP MFA</button>
          )
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="Current 6-digit code" className="input-field max-w-[200px] font-mono" />
            <button type="button" onClick={disableMfa} className="btn-secondary !border-rose-500/30 !py-2 !text-xs !text-rose-300">Disable MFA</button>
          </div>
        )}
      </div>

      {/* Active Sessions */}
      <div className="surface-card space-y-3 p-6">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
          <Laptop className="h-4 w-4 text-blue-400" /> Active Sessions
        </h2>
        <div className="divide-y divide-white/[0.06] text-xs">
          {sessions.map((s) => (
            <div key={s.id} className="flex items-center justify-between gap-4 py-2.5">
              <div className="min-w-0">
                <p className="truncate text-zinc-200">
                  {s.user_agent || 'Browser session'} {s.is_current && <span className="ml-1 rounded bg-blue-500/20 px-1.5 py-0.5 text-[10px] text-blue-300">Current</span>}
                </p>
                <p className="font-mono text-[11px] text-zinc-500">{s.ip_address || 'local'} · {formatDate(s.created_at)}</p>
              </div>
              {!s.is_current && (
                <button type="button" onClick={() => revokeSession(s.id)} className="text-xs text-rose-400 hover:underline">
                  Revoke
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Data Export & Deletion */}
      <div className="surface-card flex flex-col justify-between gap-4 p-6 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-sm font-semibold text-white">Export or delete your data</h2>
          <p className="text-xs text-zinc-400">Download all account metadata as JSON or permanently delete your account.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={exportData} className="btn-secondary !py-2 !text-xs">
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
          <button type="button" onClick={deleteAccount} className="btn-secondary !border-rose-500/40 !py-2 !text-xs !text-rose-300">
            <Trash2 className="h-3.5 w-3.5" /> Delete account
          </button>
        </div>
      </div>
    </div>
  );
}
