'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { History, Trash2, Mic, Film, Layers, ExternalLink, FileSearch } from 'lucide-react';
import { apiFetch, formatDate, riskBadgeClasses } from '@/lib/api';
import type { PaginatedHistory } from '@/lib/types';

export default function HistoryPage() {
  const [data, setData] = useState<PaginatedHistory | null>(null);
  const [filter, setFilter] = useState<string>('');
  const [page, setPage] = useState(1);

  const load = useCallback(() => {
    const params = new URLSearchParams({ page: String(page), page_size: '15' });
    if (filter) params.set('verification_type', filter);
    apiFetch<PaginatedHistory>(`/api/history?${params.toString()}`)
      .then(setData)
      .catch(() => setData({ items: [], total: 0, page: 1, page_size: 15 }));
  }, [page, filter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDelete = async (id: string) => {
    await apiFetch(`/api/history/${id}`, { method: 'DELETE' });
    load();
  };

  const handleClearAll = async () => {
    if (!confirm('Delete all verification metadata from your history? This cannot be undone.')) return;
    await apiFetch('/api/history', { method: 'DELETE' });
    load();
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-white">
            <History className="h-5 w-5 text-blue-400" /> Verification History
          </h1>
          <p className="text-sm text-zinc-400">Persistent account-scoped verification metadata (no raw media retained).</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {['', 'voice', 'video', 'multimodal'].map((t) => (
            <button
              key={t || 'all'}
              type="button"
              onClick={() => {
                setPage(1);
                setFilter(t);
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize transition ${
                filter === t ? 'bg-white text-zinc-950' : 'border border-white/[0.1] bg-white/[0.03] text-zinc-400 hover:text-white'
              }`}
            >
              {t || 'All'}
            </button>
          ))}
          {data && data.total > 0 && (
            <button type="button" onClick={handleClearAll} className="btn-secondary !border-rose-500/30 !px-3 !py-1.5 !text-xs !text-rose-300">
              <Trash2 className="h-3.5 w-3.5" /> Clear all
            </button>
          )}
        </div>
      </div>

      {!data ? (
        <div className="surface-card h-48 animate-pulse bg-white/[0.03]" />
      ) : data.items.length === 0 ? (
        <div className="surface-card flex flex-col items-center justify-center gap-2 py-14 text-center text-zinc-500">
          <FileSearch className="h-9 w-9 stroke-[1.5]" />
          <p className="text-sm font-medium text-zinc-300">No verification records found</p>
          <p className="text-xs">Run a Voice, Video, or Multimodal verification to populate your history.</p>
        </div>
      ) : (
        <div className="surface-card divide-y divide-white/[0.06] overflow-hidden">
          {data.items.map((item) => {
            const Icon = item.verification_type === 'voice' ? Mic : item.verification_type === 'video' ? Film : Layers;
            return (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-4 p-4 transition hover:bg-white/[0.02]">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/[0.05] text-blue-400">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-white">{item.filename}</p>
                    <p className="text-[11px] capitalize text-zinc-500">
                      {item.verification_type} · {item.duration_sec.toFixed(1)}s · {formatDate(item.created_at)}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <span className="font-mono text-xs text-zinc-300">
                    {item.overall_score !== null ? `${(item.overall_score * 100).toFixed(1)}%` : '—'}
                  </span>
                  <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${riskBadgeClasses(item.overall_assessment)}`}>
                    {item.overall_assessment}
                  </span>
                  <Link
                    href={`/reports/${item.id}`}
                    className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/[0.06] hover:text-white"
                    title="View report"
                  >
                    <ExternalLink className="h-4 w-4" />
                  </Link>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/[0.06] hover:text-rose-400"
                    title="Delete record"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {data && totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-zinc-400">
          <span>
            Page {data.page} of {totalPages} ({data.total} total)
          </span>
          <div className="flex gap-2">
            <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="btn-secondary !px-3 !py-1.5 !text-xs">
              Previous
            </button>
            <button type="button" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="btn-secondary !px-3 !py-1.5 !text-xs">
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
