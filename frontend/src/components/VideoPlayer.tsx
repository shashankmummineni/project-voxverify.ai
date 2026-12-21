'use client';

import React, { forwardRef } from 'react';
import { Film } from 'lucide-react';

interface VideoPlayerProps {
  src: string | null;
  onTimeUpdate?: (currentTime: number) => void;
}

export const VideoPlayer = forwardRef<HTMLVideoElement, VideoPlayerProps>(({ src, onTimeUpdate }, ref) => {
  if (!src) {
    return (
      <div className="flex aspect-video w-full flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-white/[0.1] bg-white/[0.02] text-zinc-500">
        <Film className="h-8 w-8 stroke-[1.5]" />
        <span className="text-xs">No video loaded</span>
      </div>
    );
  }

  return (
    <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-white/[0.08] bg-black">
      <video
        ref={ref}
        src={src}
        controls
        playsInline
        className="h-full w-full object-contain"
        onTimeUpdate={(e) => onTimeUpdate && onTimeUpdate((e.target as HTMLVideoElement).currentTime)}
      />
    </div>
  );
});

VideoPlayer.displayName = 'VideoPlayer';
