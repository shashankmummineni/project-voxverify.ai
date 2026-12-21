'use client';

import React, { useRef, useState } from 'react';
import { Play, Pause, Volume2, Mic } from 'lucide-react';
import { Waveform } from './Waveform';

interface AudioPlayerProps {
  src: string | null;
}

export const AudioPlayer: React.FC<AudioPlayerProps> = ({ src }) => {
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const togglePlay = () => {
    if (!audioRef.current || !src) return;
    if (isPlaying) {
      audioRef.current.pause();
      setIsPlaying(false);
    } else {
      audioRef.current.play().then(() => setIsPlaying(true)).catch(() => {});
    }
  };

  const handleSeek = (ratio: number) => {
    if (!audioRef.current || !duration) return;
    audioRef.current.currentTime = ratio * duration;
    setCurrentTime(ratio * duration);
  };

  const fmt = (sec: number) => {
    if (!Number.isFinite(sec) || sec <= 0) return '0:00';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s.toString().padStart(2, '0')}`;
  };

  if (!src) {
    return (
      <div className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4 text-xs text-zinc-500">
        <Mic className="h-4 w-4" />
        <span>No audio sample loaded</span>
      </div>
    );
  }

  return (
    <div className="surface-panel flex w-full items-center gap-3 p-3.5">
      <audio
        ref={audioRef}
        src={src}
        onLoadedMetadata={(e) => setDuration((e.target as HTMLAudioElement).duration)}
        onTimeUpdate={(e) => setCurrentTime((e.target as HTMLAudioElement).currentTime)}
        onEnded={() => setIsPlaying(false)}
      />

      <button
        type="button"
        onClick={togglePlay}
        aria-label={isPlaying ? 'Pause audio' : 'Play audio'}
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-blue-600 text-white transition hover:bg-blue-500"
      >
        {isPlaying ? <Pause className="h-4 w-4 fill-current" /> : <Play className="ml-0.5 h-4 w-4 fill-current" />}
      </button>

      <div className="min-w-0 flex-1 space-y-1">
        <Waveform src={src} progressRatio={duration > 0 ? currentTime / duration : 0} onSeek={handleSeek} />
        <div className="flex justify-between font-mono text-[10px] text-zinc-500">
          <span>{fmt(currentTime)}</span>
          <span>{fmt(duration)}</span>
        </div>
      </div>

      <Volume2 className="hidden h-4 w-4 shrink-0 text-zinc-500 sm:block" />
    </div>
  );
};
