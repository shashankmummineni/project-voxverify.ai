'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import {
  ShieldAlert,
  Users,
  Activity,
  Server,
  FileText,
  Lock,
  Search,
  AlertCircle,
} from 'lucide-react';
import { DashboardShell } from '@/components/DashboardShell';
import { apiFetch, formatBytes, formatDate } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';

type Tab = 'overview' | 'users' | 'system' | 'analytics' | 'audit';

function AdminContent() {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>('overview');
  const [overview, setOverview] = useState<any>(null);
  const [usersData, setUsersData] = useState<any>(null);
  const [searchQ, setSearchQ] = useState('');
  const [system, setSystem] = useState<any>(null);
  const [analytics, setAnalytics] = useState<any>(null);
  const [audit, setAudit] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const isAdmin = user?.role === 'admin' || user?.role === 'owner';

  useEffect(() => {
    if (!isAdmin) return;
    setError(null);
    if (tab === 'overview') apiFetch('/api/admin/overview').then(setOverview).catch((e) => setError(e.message));
    if (tab === 'users') apiFetch(`/api/admin/users?q=${encodeURIComponent(searchQ)}`).then(setUsersData).catch((e) => setError(e.message));
    if (tab === 'system') apiFetch('/api/admin/system').then(setSystem).catch((e) => setError(e.message));
    if (tab === 'analytics') apiFetch('/api/admin/analytics?days=14').then(setAnalytics).catch((e) => setError(e.message));
    if (tab === 'audit') apiFetch('/api/admin/audit-logs?limit=50').then(setAudit).catch((e) => setError(e.message));
  }, [tab, isAdmin, searchQ]);

  if (!isAdmin) {
    return (
      <div className="surface-card mx-auto max-w-md space-y-3 p-8 text-center">
        <Lock className="mx-auto h-10 w-10 text-rose-400" />
        <h1 className="text-lg font-bold text-white">Administrator access required</h1>
        <p className="text-xs text-zinc-400">Your current account role ({user?.role}) is not authorized for the Owner/Admin Control Panel.</p>
        <Link href="/dashboard" className="btn-secondary w-full !text-xs">Return to dashboard</Link>
      </div>
    );
  }

  const toggleSuspend = async (uid: string, isSuspended: boolean) => {
    await apiFetch(`/api/admin/users/${uid}/${isSuspended ? 'reactivate' : 'suspend'}`, {
      method: 'POST',
      body: isSuspended ? undefined : JSON.stringify({ reason: 'Admin action' }),
    });
    apiFetch(`/api/admin/users?q=${encodeURIComponent(searchQ)}`).then(setUsersData);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
            <ShieldAlert className="h-5 w-5 text-emerald-400" /> Owner &amp; Admin Control Panel
          </h1>
          <p className="text-xs text-zinc-400">
            Operational &amp; account metadata only. Private recordings, passwords, and tokens are strictly inaccessible.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ['overview', 'Overview', Activity],
            ['users', 'Users', Users],
            ['system', 'System & Models', Server],
            ['analytics', 'Analytics', Activity],
            ['audit', 'Audit Logs', FileText],
          ] as [Tab, string, React.ComponentType<{ className?: string }>][]
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
              tab === id ? 'bg-white text-zinc-950' : 'border border-white/[0.1] bg-white/[0.03] text-zinc-400 hover:text-white'
            }`}
          >
            <Icon className="h-3.5 w-3.5" /> {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {tab === 'overview' && overview && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="surface-card p-5">
            <p className="text-xs text-zinc-400">Total users</p>
            <p className="mt-1 font-mono text-3xl font-bold text-white">{overview.users.total}</p>
            <p className="text-[11px] text-zinc-500">{overview.users.active} active · +{overview.users.new_24h} (24h)</p>
          </div>
          <div className="surface-card p-5">
            <p className="text-xs text-zinc-400">Total verifications</p>
            <p className="mt-1 font-mono text-3xl font-bold text-white">{overview.verifications.total}</p>
            <p className="text-[11px] text-zinc-500">
              V:{overview.verifications.voice} · Vid:{overview.verifications.video} · MM:{overview.verifications.multimodal}
            </p>
          </div>
          <div className="surface-card p-5">
            <p className="text-xs text-zinc-400">LiveCall sessions</p>
            <p className="mt-1 font-mono text-3xl font-bold text-white">{overview.livecall.total_sessions}</p>
            <p className="text-[11px] text-zinc-500">{overview.livecall.active_sessions} active now</p>
          </div>
          <div className="surface-card p-5">
            <p className="text-xs text-zinc-400">Processed volume</p>
            <p className="mt-1 font-mono text-2xl font-bold text-white">{formatBytes(overview.verifications.bytes_processed_total)}</p>
            <p className="text-[11px] text-zinc-500">Avg {overview.verifications.avg_processing_ms} ms · {overview.verifications.failed} failed</p>
          </div>
        </div>
      )}

      {tab === 'users' && (
        <div className="surface-card space-y-4 p-5">
          <div className="relative max-w-sm">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
            <input
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search users by email or name…"
              className="input-field !pl-9 !text-xs"
            />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/[0.06] text-[11px] uppercase text-zinc-500">
                <tr>
                  <th className="py-2 pr-4">User</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Usage</th>
                  <th className="py-2 pr-4">Joined</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {(usersData?.items || []).map((u: any) => (
                  <tr key={u.id}>
                    <td className="py-3 pr-4">
                      <p className="font-medium text-white">{u.full_name}</p>
                      <p className="font-mono text-[11px] text-zinc-500">{u.email}</p>
                    </td>
                    <td className="py-3 pr-4 capitalize text-zinc-300">{u.role}</td>
                    <td className="py-3 pr-4">
                      <span className={u.is_suspended ? 'text-rose-400' : 'text-emerald-400'}>
                        {u.is_suspended ? 'Suspended' : 'Active'}
                      </span>
                    </td>
                    <td className="py-3 pr-4 font-mono text-zinc-300">
                      {u.verification_count} scans · {u.livecall_count} live
                    </td>
                    <td className="py-3 pr-4 text-zinc-500">{formatDate(u.created_at)}</td>
                    <td className="py-3">
                      {u.role !== 'owner' && (
                        <button
                          type="button"
                          onClick={() => toggleSuspend(u.id, u.is_suspended)}
                          className="text-xs text-blue-400 hover:underline"
                        >
                          {u.is_suspended ? 'Reactivate' : 'Suspend'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'system' && system && (
        <div className="surface-card space-y-4 p-5 text-xs">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="surface-panel p-3"><span className="text-zinc-500">Version</span><p className="font-mono text-white">{system.version}</p></div>
            <div className="surface-panel p-3"><span className="text-zinc-500">Env</span><p className="font-mono text-white">{system.environment}</p></div>
            <div className="surface-panel p-3"><span className="text-zinc-500">Database</span><p className="font-mono text-white">{system.database_dialect}</p></div>
            <div className="surface-panel p-3"><span className="text-zinc-500">Auto-purge</span><p className="font-mono text-emerald-400">{system.auto_purge_temp_files ? 'Enabled' : 'Off'}</p></div>
          </div>
          <div className="space-y-2">
            {system.models.map((m: any) => (
              <div key={m.id} className="surface-panel flex items-center justify-between p-3">
                <div>
                  <p className="font-semibold text-white">{m.id} ({m.modality})</p>
                  <p className="font-mono text-[11px] text-zinc-400">{m.model_id}</p>
                </div>
                <span className={m.is_loaded ? 'text-emerald-400' : 'text-amber-300'}>{m.status.toUpperCase()}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'analytics' && analytics && (
        <div className="surface-card p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">14-day platform usage &amp; registrations</h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={analytics.series}>
                <CartesianGrid stroke="rgba(255,255,255,0.05)" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#71717a', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis allowDecimals={false} tick={{ fill: '#71717a', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0e1117', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '10px', fontSize: '12px' }} />
                <Line type="monotone" dataKey="voice" stroke="#10b981" strokeWidth={2} />
                <Line type="monotone" dataKey="video" stroke="#3b82f6" strokeWidth={2} />
                <Line type="monotone" dataKey="multimodal" stroke="#8b5cf6" strokeWidth={2} />
                <Line type="monotone" dataKey="registrations" stroke="#f59e0b" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {tab === 'audit' && audit && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="surface-card space-y-2 p-5">
            <h2 className="text-sm font-semibold text-white">Admin Audit Logs</h2>
            <div className="max-h-96 divide-y divide-white/[0.06] overflow-y-auto text-xs">
              {audit.admin_audit_logs.length === 0 ? (
                <p className="py-4 text-zinc-500">No admin actions recorded yet.</p>
              ) : (
                audit.admin_audit_logs.map((a: any) => (
                  <div key={a.id} className="py-2">
                    <p className="font-mono text-zinc-200">{a.action} → {a.target_type}:{a.target_id}</p>
                    <p className="text-[10px] text-zinc-500">{formatDate(a.created_at)} · {a.ip_address}</p>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="surface-card space-y-2 p-5">
            <h2 className="text-sm font-semibold text-white">Security Events</h2>
            <div className="max-h-96 divide-y divide-white/[0.06] overflow-y-auto text-xs">
              {audit.security_events.map((e: any) => (
                <div key={e.id} className="py-2">
                  <p className="font-mono text-zinc-200">
                    [{e.severity}] {e.event_type}
                  </p>
                  <p className="text-[10px] text-zinc-500">{formatDate(e.created_at)} · {e.ip_address}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function AdminPage() {
  return (
    <DashboardShell>
      <AdminContent />
    </DashboardShell>
  );
}
