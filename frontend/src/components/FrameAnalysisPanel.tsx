'use client';

import React from 'react';
import { CheckCircle2, UserCheck, UserX } from 'lucide-react';
import type { TimelineItem } from '@/lib/types';

interface FrameAnalysisPanelProps {
  timeline: TimelineItem[];
  onSeek?: (timestampSec: number) => void;
}

export const FrameAnalysisPanel: React.FC<FrameAnalysisPanelProps> = ({ timeline, onSeek }) => {
  const flagged = timeline.filter((item) => item.score > 0.5);

  return (
    <div className="surface-panel space-y-4 p-4">
      <div className="flex items-center justify-between border-b border-white/[0.06] pb-3">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
          Flagged Segments &amp; Frame Evidence
        </h4>
        <span className="rounded-full border border-white/[0.08] bg-white/[0.04] px-2.5 py-0.5 text-[11px] font-medium text-zinc-300">
          {flagged.length} segment{flagged.length === 1 ? '' : 's'} &gt; 0.50
        </span>
      </div>

      {flagged.length === 0 ? (
        <div className="flex items-center gap-2.5 rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3.5 text-xs text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>No segments scored above 0.50 in this analysis.</span>
        </div>
      ) : (
        <div className="grid max-h-96 grid-cols-1 gap-3 overflow-y-auto pr-1 sm:grid-cols-2">
          {flagged.map((item, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => onSeek && onSeek(item.timestamp_sec)}
              className="flex items-center gap-3 rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 text-left transition hover:border-blue-500/40 hover:bg-white/[0.04]"
            >
              {item.face_crop_b64 ? (
                <img
                  src={item.face_crop_b64}
                  alt={`Face crop at ${item.timestamp_str}`}
                  className="h-14 w-14 shrink-0 rounded-lg border border-white/[0.1] object-cover"
                />
              ) : (
                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg border border-white/[0.08] bg-white/[0.03] font-mono text-[10px] text-zinc-500">
                  {item.timestamp_str}
                </div>
              )}

              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-white">{item.timestamp_str}</span>
                  <span
                    className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${
                      item.score > 0.65
                        ? 'bg-rose-500/15 text-rose-400'
                        : 'bg-amber-500/15 text-amber-300'
                    }`}
                  >
                    {item.score.toFixed(2)}
                  </span>
                </div>

                <div className="flex items-center gap-1.5 text-[11px] text-zinc-500">
                  {item.face_detected ? (
                    <>
                      <UserCheck className="h-3 w-3 text-emerald-400" />
                      <span>Face detected</span>
                    </>
                  ) : (
                    <>
                      <UserX className="h-3 w-3 text-zinc-500" />
                      <span>No face crop</span>
                    </>
                  )}
                </div>

                <p className="line-clamp-2 text-[11px] text-zinc-400">{item.observation}</p>
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
