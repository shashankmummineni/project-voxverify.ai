'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import {
  Activity,
  Mic,
  Film,
  Layers,
  Shield,
  ArrowRight,
  AlertCircle,
} from 'lucide-react';
import { apiFetch, formatDate, riskBadgeClasses } from '@/lib/api';
import type { DashboardOverview } from '@/lib/types';

export default function DashboardOverviewPage() {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<DashboardOverview>('/api/dashboard/overview')
      .then(setData)
      .catch((err: any) => setError(err?.message || 'Unable to load dashboard overview.'));
  }, []);

  if (error) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
        <AlertCircle className="h-4 w-4" /> {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="surface-card h-28 animate-pulse bg-white/[0.03]" />
        ))}
      </div>
    );
  }

  const quotaPct = data.daily_quota > 0 ? Math.min(100, (data.daily_usage_used / data.daily_quota) * 100) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Overview Dashboard</h1>
          <p className="text-sm text-zinc-400">Live verification metrics backed by your persistent database records.</p>
        </div>
        <div className="flex gap-2">
          <Link href="/dashboard/voice" className="btn-secondary !px-3 !py-2 !text-xs">
            <Mic className="h-3.5 w-3.5" /> Voice
          </Link>
          <Link href="/dashboard/video" className="btn-secondary !px-3 !py-2 !text-xs">
            <Film className="h-3.5 w-3.5" /> Video
          </Link>
          <Link href="/dashboard/multimodal" className="btn-accent !px-3 !py-2 !text-xs">
            <Layers className="h-3.5 w-3.5" /> Multimodal
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Total verifications</span>
            <Activity className="h-4 w-4 text-blue-400" />
          </div>
          <p className="mt-2 font-mono text-3xl font-bold text-white">{data.total_verifications}</p>
          <p className="mt-1 text-[11px] text-zinc-500">
            {data.authentic_count} authentic · {data.suspicious_count} flagged · {data.inconclusive_count} uncertain
          </p>
        </div>

        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Voice scans</span>
            <Mic className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-2 font-mono text-3xl font-bold text-white">{data.voice_count}</p>
          <p className="mt-1 text-[11px] text-zinc-500">
            Model: {data.models_available.audio ? 'Active' : 'Unavailable'}
          </p>
        </div>

        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Video &amp; Multimodal</span>
            <Film className="h-4 w-4 text-violet-400" />
          </div>
          <p className="mt-2 font-mono text-3xl font-bold text-white">
            {data.video_count + data.multimodal_count}
          </p>
          <p className="mt-1 text-[11px] text-zinc-500">
            {data.video_count} video · {data.multimodal_count} multimodal
          </p>
        </div>

        <div className="surface-card p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>LiveCall Shield</span>
            <Shield className="h-4 w-4 text-cyan-400" />
          </div>
          <p className="mt-2 font-mono text-3xl font-bold text-white">{data.livecall_sessions_count}</p>
          <p className="mt-1 text-[11px] text-zinc-500">Consented monitoring sessions</p>
        </div>
      </div>

      {/* Activity Chart & Daily Quota */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="surface-card p-5 lg:col-span-2">
          <h2 className="mb-4 text-sm font-semibold text-white">Last 7 days verification activity</h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.daily_trend}>
                <CartesianGrid stroke="rgba(255,255,255,0.05)" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: '#71717a', fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis allowDecimals={false} tick={{ fill: '#71717a', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0e1117',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="voice" stackId="a" fill="#10b981" radius={[0, 0, 0, 0]} />
                <Bar dataKey="video" stackId="a" fill="#3b82f6" radius={[0, 0, 0, 0]} />
                <Bar dataKey="multimodal" stackId="a" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card flex flex-col justify-between p-5">
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-white">Daily usage quota</h2>
            <div>
              <div className="flex justify-between font-mono text-xs">
                <span className="text-zinc-400">Used today</span>
                <span className="text-white">
                  {data.daily_usage_used} / {data.daily_quota}
                </span>
              </div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-white/[0.06]">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-blue-500 to-violet-500 transition-all"
                  style={{ width: `${quotaPct}%` }}
                />
              </div>
            </div>

            <div className="surface-panel space-y-2 p-3.5 text-xs">
              <p className="font-medium text-zinc-200">Classification breakdown</p>
              <div className="flex justify-between text-emerald-400">
                <span>Likely authentic</span>
                <span className="font-mono">{data.authentic_count}</span>
              </div>
              <div className="flex justify-between text-rose-400">
                <span>Potentially manipulated</span>
                <span className="font-mono">{data.suspicious_count}</span>
              </div>
              <div className="flex justify-between text-amber-300">
                <span>Inconclusive</span>
                <span className="font-mono">{data.inconclusive_count}</span>
              </div>
            </div>
          </div>

          <Link href="/dashboard/livecall" className="btn-secondary mt-5 w-full !text-xs">
            <Shield className="h-3.5 w-3.5 text-emerald-400" />
            Launch LiveCall Shield
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* Recent Activity */}
      <div className="surface-card p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Recent activity</h2>
          <Link href="/dashboard/history" className="text-xs text-blue-400 hover:underline">
            View all
          </Link>
        </div>

        {data.recent_activity.length === 0 ? (
          <p className="py-8 text-center text-xs text-zinc-500">
            No verifications yet. Upload an audio or video sample to see your first report here.
          </p>
        ) : (
          <div className="divide-y divide-white/[0.06]">
            {data.recent_activity.map((item) => (
              <Link
                key={item.id}
                href={`/reports/${item.id}`}
                className="flex items-center justify-between gap-4 py-3 text-xs transition hover:bg-white/[0.02]"
              >
                <div className="min-w-0">
                  <p className="truncate font-medium text-white">{item.filename}</p>
                  <p className="text-[11px] capitalize text-zinc-500">
                    {item.verification_type} · {formatDate(item.created_at)}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  <span className="font-mono text-zinc-300">
                    {item.overall_score !== null ? `${(item.overall_score * 100).toFixed(0)}%` : '—'}
                  </span>
                  <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${riskBadgeClasses(item.overall_assessment)}`}>
                    {item.overall_assessment}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
