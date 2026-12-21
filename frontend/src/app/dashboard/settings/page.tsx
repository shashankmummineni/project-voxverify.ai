'use client';

import React, { useState } from 'react';
import { Settings, Cpu, CheckCircle2, Loader2 } from 'lucide-react';
import { apiFetch } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';

export default function SettingsPage() {
  const { user, aiStatus, refreshUser } = useAuth();
  const [retainReports, setRetainReports] = useState(user?.retain_reports ?? true);
  const [autoPurge, setAutoPurge] = useState(user?.auto_purge_media ?? true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const savePrefs = async () => {
    setSaving(true);
    setSaved(false);
    try {
      await apiFetch('/api/account/profile', {
        method: 'PATCH',
        body: JSON.stringify({ retain_reports: retainReports, auto_purge_media: autoPurge }),
      });
      await refreshUser();
      setSaved(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <Settings className="h-5 w-5 text-blue-400" /> Account Settings
        </h1>
        <p className="text-sm text-zinc-400">Control data retention preferences and inspect live AI engine status.</p>
      </div>

      <div className="surface-card space-y-4 p-6">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
          <Cpu className="h-4 w-4 text-blue-400" /> Active AI Model Configuration
        </h2>
        <div className="space-y-2.5 text-xs">
          {(aiStatus?.models || []).map((m) => (
            <div key={m.model_id} className="surface-panel flex flex-wrap items-center justify-between gap-2 p-3.5">
              <div>
                <p className="font-semibold capitalize text-white">{m.modality} detector</p>
                <p className="font-mono text-[11px] text-zinc-400">{m.model_id}</p>
                {m.load_error && <p className="mt-1 text-[11px] text-amber-300">{m.load_error}</p>}
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold ${
                  m.is_loaded
                    ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400'
                    : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                }`}
              >
                {m.status.toUpperCase()} · {m.device}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="surface-card space-y-4 p-6">
        <h2 className="text-sm font-semibold text-white">Retention Preferences</h2>
        <label className="flex items-start justify-between gap-4 text-xs">
          <div>
            <p className="font-medium text-zinc-200">Store verification metadata in history</p>
            <p className="text-zinc-500">When disabled, reports are returned once and not saved to PostgreSQL.</p>
          </div>
          <input type="checkbox" checked={retainReports} onChange={(e) => setRetainReports(e.target.checked)} className="mt-1 rounded" />
        </label>

        <label className="flex items-start justify-between gap-4 border-t border-white/[0.06] pt-4 text-xs">
          <div>
            <p className="font-medium text-zinc-200">Auto-purge temporary media buffers</p>
            <p className="text-zinc-500">Raw audio/video is always removed immediately after inference on the server.</p>
          </div>
          <input type="checkbox" checked={autoPurge} onChange={(e) => setAutoPurge(e.target.checked)} className="mt-1 rounded" />
        </label>

        <div className="flex items-center gap-3 pt-2">
          <button type="button" onClick={savePrefs} disabled={saving} className="btn-primary !py-2 !text-xs">
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Save preferences'}
          </button>
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
              <CheckCircle2 className="h-3.5 w-3.5" /> Preferences updated
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
