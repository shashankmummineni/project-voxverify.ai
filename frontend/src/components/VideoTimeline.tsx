'use client';

import React from 'react';
import { Clock } from 'lucide-react';
import type { TimelineItem } from '@/lib/types';

interface VideoTimelineProps {
  timeline: TimelineItem[];
  title?: string;
  currentTime?: number;
  onSeek?: (timestampSec: number) => void;
}

export const VideoTimeline: React.FC<VideoTimelineProps> = ({
  timeline,
  title = 'Temporal Manipulation Score Timeline',
  currentTime = 0,
  onSeek,
}) => {
  if (!timeline || timeline.length === 0) return null;

  return (
    <div className="surface-panel space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Clock className="h-4 w-4 text-blue-400" />
          <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-200">{title}</h4>
        </div>
        <div className="flex items-center gap-3 text-[10px] text-zinc-500">
          <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-emerald-500" /> &lt; 0.35</span>
          <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-amber-400" /> 0.35–0.65</span>
          <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-sm bg-rose-500" /> &gt; 0.65</span>
        </div>
      </div>

      <div className="flex h-20 w-full items-end gap-1 overflow-hidden rounded-lg border border-white/[0.06] bg-[#080a0f] p-2">
        {timeline.map((item, idx) => {
          const heightPct = Math.max(12, Math.min(100, item.score * 100));
          const color =
            item.score > 0.65
              ? 'bg-rose-500 hover:bg-rose-400'
              : item.score >= 0.35
              ? 'bg-amber-400 hover:bg-amber-300'
              : 'bg-emerald-500 hover:bg-emerald-400';
          const isSelected = onSeek && Math.abs(currentTime - item.timestamp_sec) < 1.25;

          return (
            <button
              key={idx}
              type="button"
              onClick={() => onSeek && onSeek(item.timestamp_sec)}
              title={`${item.timestamp_str} · Score ${item.score.toFixed(2)} — ${item.observation}`}
              className="group relative flex h-full flex-1 flex-col justify-end"
            >
              <div
                className={`w-full rounded-t transition-all ${color} ${
                  isSelected ? 'ring-2 ring-white/80' : ''
                }`}
                style={{ height: `${heightPct}%` }}
              />
            </button>
          );
        })}
      </div>

      <div className="flex items-center justify-between px-1 font-mono text-[10px] text-zinc-500">
        {timeline
          .filter((_, idx) => idx % Math.max(1, Math.floor(timeline.length / 5)) === 0 || idx === timeline.length - 1)
          .slice(0, 6)
          .map((item, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => onSeek && onSeek(item.timestamp_sec)}
              className="transition hover:text-zinc-200"
            >
              {item.timestamp_str}
            </button>
          ))}
      </div>
    </div>
  );
};
