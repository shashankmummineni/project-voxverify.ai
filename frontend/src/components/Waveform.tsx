'use client';

import React, { useEffect, useState } from 'react';

interface WaveformProps {
  src: string | null;
  progressRatio?: number;
  onSeek?: (ratio: number) => void;
}

const NUM_BARS = 56;

export const Waveform: React.FC<WaveformProps> = ({ src, progressRatio = 0, onSeek }) => {
  const [peaks, setPeaks] = useState<number[] | null>(null);
  const [decoding, setDecoding] = useState(false);

  useEffect(() => {
    if (!src) {
      setPeaks(null);
      return;
    }
    let cancelled = false;
    setDecoding(true);

    (async () => {
      try {
        const res = await fetch(src);
        const buf = await res.arrayBuffer();
        const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
        const ctx = new AudioCtx();
        const decoded = await ctx.decodeAudioData(buf);
        const channel = decoded.getChannelData(0);
        const blockSize = Math.max(1, Math.floor(channel.length / NUM_BARS));
        const nextPeaks: number[] = [];
        for (let i = 0; i < NUM_BARS; i++) {
          let max = 0;
          const start = i * blockSize;
          const end = Math.min(channel.length, start + blockSize);
          for (let j = start; j < end; j++) {
            const v = Math.abs(channel[j]);
            if (v > max) max = v;
          }
          nextPeaks.push(max);
        }
        const highest = Math.max(...nextPeaks, 0.01);
        if (!cancelled) {
          setPeaks(nextPeaks.map((p) => Math.max(0.08, p / highest)));
        }
        await ctx.close();
      } catch {
        if (!cancelled) setPeaks(null);
      } finally {
        if (!cancelled) setDecoding(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [src]);

  const handleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!onSeek) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    onSeek(ratio);
  };

  return (
    <div
      onClick={handleClick}
      className={`flex h-14 w-full items-center gap-[2px] overflow-hidden rounded-lg bg-white/[0.03] px-3 py-2 ${
        onSeek ? 'cursor-pointer' : ''
      }`}
      aria-label="Audio amplitude waveform"
    >
      {decoding ? (
        <span className="w-full text-center text-[11px] text-zinc-500">Decoding waveform...</span>
      ) : peaks ? (
        peaks.map((amp, idx) => {
          const ratio = idx / peaks.length;
          const played = ratio <= progressRatio;
          return (
            <div
              key={idx}
              className={`flex-1 rounded-full transition-colors ${
                played ? 'bg-blue-400' : 'bg-zinc-600/80'
              }`}
              style={{ height: `${Math.round(amp * 100)}%` }}
            />
          );
        })
      ) : (
        <span className="w-full text-center text-[11px] text-zinc-500">
          Waveform preview unavailable for this codec
        </span>
      )}
    </div>
  );
};
