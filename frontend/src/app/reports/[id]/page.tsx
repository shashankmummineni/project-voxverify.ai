'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { ArrowLeft, AlertCircle } from 'lucide-react';
import { DashboardShell } from '@/components/DashboardShell';
import { VerificationResult } from '@/components/VerificationResult';
import { apiFetch } from '@/lib/api';
import type { VerificationResult as ResultData } from '@/lib/types';

export default function ReportDetailPage() {
  const params = useParams<{ id: string }>();
  const [report, setReport] = useState<ResultData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.id) return;
    apiFetch<ResultData>(`/api/reports/${params.id}`)
      .then(setReport)
      .catch((err: any) => setError(err?.message || 'Report not found.'));
  }, [params?.id]);

  return (
    <DashboardShell>
      <div className="space-y-5">
        <Link href="/dashboard/history" className="inline-flex items-center gap-1.5 text-xs text-zinc-400 hover:text-white print:hidden">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to history
        </Link>

        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-300">
            <AlertCircle className="h-4 w-4" /> {error}
          </div>
        )}

        {!report && !error && <div className="surface-card h-64 animate-pulse bg-white/[0.03]" />}
        {report && <VerificationResult result={report} showReportLink={false} />}
      </div>
    </DashboardShell>
  );
}
