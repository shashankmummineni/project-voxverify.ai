'use client';

import React from 'react';
import { Loader2 } from 'lucide-react';

interface AnalysisProgressProps {
  stage: string;
}

export const AnalysisProgress: React.FC<AnalysisProgressProps> = ({ stage }) => {
  return (
    <div className="surface-card flex items-center gap-4 p-5">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-500/10 text-blue-400">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="text-sm font-semibold text-white">Running neural inference…</p>
        <p className="text-xs text-zinc-400">
          {stage} — temporary files are deleted automatically immediately after processing.
        </p>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
          <div className="h-full w-2/3 animate-pulse rounded-full bg-gradient-to-r from-blue-500 to-violet-500" />
        </div>
      </div>
    </div>
  );
};
