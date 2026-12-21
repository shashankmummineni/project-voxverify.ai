'use client';

import React, { useState } from 'react';
import { User, CheckCircle2, Loader2 } from 'lucide-react';
import { apiFetch, formatDate } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const onSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaved(false);
    try {
      await apiFetch('/api/account/profile', {
        method: 'PATCH',
        body: JSON.stringify({ full_name: fullName }),
      });
      await refreshUser();
      setSaved(true);
    } finally {
      setSaving(false);
    }
  };

  if (!user) return null;

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <User className="h-5 w-5 text-blue-400" /> User Profile
        </h1>
        <p className="text-sm text-zinc-400">Manage your identity and account details.</p>
      </div>

      <form onSubmit={onSave} className="surface-card space-y-4 p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-zinc-300">Full name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="input-field" required />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-zinc-300">Email</label>
            <input value={user.email} disabled className="input-field opacity-60" />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
          <div className="surface-panel p-3">
            <span className="text-zinc-500">Role</span>
            <p className="mt-0.5 font-semibold capitalize text-white">{user.role}</p>
          </div>
          <div className="surface-panel p-3">
            <span className="text-zinc-500">Email verified</span>
            <p className={`mt-0.5 font-semibold ${user.is_email_verified ? 'text-emerald-400' : 'text-amber-300'}`}>
              {user.is_email_verified ? 'Yes' : 'Pending'}
            </p>
          </div>
          <div className="surface-panel p-3">
            <span className="text-zinc-500">Daily quota</span>
            <p className="mt-0.5 font-mono font-semibold text-white">{user.daily_quota}</p>
          </div>
          <div className="surface-panel p-3">
            <span className="text-zinc-500">Joined</span>
            <p className="mt-0.5 font-mono text-[11px] text-zinc-300">{formatDate(user.created_at)}</p>
          </div>
        </div>

        <div className="flex items-center gap-3 pt-2">
          <button type="submit" disabled={saving} className="btn-primary !py-2 !text-xs">
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Save changes'}
          </button>
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
              <CheckCircle2 className="h-3.5 w-3.5" /> Saved
            </span>
          )}
        </div>
      </form>
    </div>
  );
}
