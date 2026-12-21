'use client';

import React, { useEffect, useRef, useState } from 'react';
import {
  Shield,
  Play,
  Pause,
  Square,
  MonitorUp,
  Camera,
  AlertTriangle,
  Smartphone,
  Info,
  X,
} from 'lucide-react';
import { apiFetch, formatDate } from '@/lib/api';
import type { LiveCallState } from '@/lib/types';

const RISK_STYLES = {
  GREEN: {
    ring: 'border-emerald-500/60 bg-emerald-500/15 text-emerald-300 shadow-emerald-500/20',
    dot: 'bg-emerald-400',
    label: 'No significant indicators',
  },
  YELLOW: {
    ring: 'border-amber-500/60 bg-amber-500/15 text-amber-200 shadow-amber-500/20',
    dot: 'bg-amber-400',
    label: 'Suspicious / inconclusive',
  },
  RED: {
    ring: 'border-rose-500/70 bg-rose-500/20 text-rose-200 shadow-rose-500/30',
    dot: 'bg-rose-400 animate-ping',
    label: 'Strong manipulation indicators',
  },
  GREY: {
    ring: 'border-white/20 bg-zinc-900/70 text-zinc-300 shadow-black/40',
    dot: 'bg-zinc-500',
    label: 'Not monitoring',
  },
};

export default function LiveCallShieldPage() {
  const [consentChecked, setConsentChecked] = useState(false);
  const [captureMode, setCaptureMode] = useState<'screen_share' | 'camera'>('screen_share');
  const [session, setSession] = useState<LiveCallState | null>(null);
  const [history, setHistory] = useState<LiveCallState[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [panelOpen, setPanelOpen] = useState(true);
  const [floatingPos, setFloatingPos] = useState({ x: 24, y: 24 });

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const dragRef = useRef<{ dragging: boolean; startX: number; startY: number; origX: number; origY: number }>({
    dragging: false,
    startX: 0,
    startY: 0,
    origX: 0,
    origY: 0,
  });

  const loadHistory = () => {
    apiFetch<LiveCallState[]>('/api/livecall/sessions').then(setHistory).catch(() => {});
  };

  useEffect(() => {
    loadHistory();
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const stopStreams = () => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  };

  const captureAndAnalyzeFrame = async (sessionId: string) => {
    const vid = videoRef.current;
    const canvas = canvasRef.current;
    if (!vid || !canvas || vid.readyState < 2) return;
    canvas.width = Math.min(640, vid.videoWidth || 640);
    canvas.height = Math.min(360, vid.videoHeight || 360);
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(vid, 0, 0, canvas.width, canvas.height);

    const blob: Blob | null = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.8));
    if (!blob) return;

    const fd = new FormData();
    fd.append('file', new File([blob], 'live_frame.jpg', { type: 'image/jpeg' }));
    try {
      const updated = await apiFetch<LiveCallState>(`/api/livecall/sessions/${sessionId}/analyze-frame`, {
        method: 'POST',
        body: fd,
      });
      setSession(updated);
    } catch (err: any) {
      setError(err?.message || 'Frame analysis unavailable.');
    }
  };

  const startMonitoring = async () => {
    if (!consentChecked) {
      setError('Please confirm explicit consent before starting LiveCall Shield.');
      return;
    }
    setError(null);
    try {
      const stream =
        captureMode === 'screen_share'
          ? await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false })
          : await navigator.mediaDevices.getUserMedia({ video: true, audio: false });

      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      const created = await apiFetch<LiveCallState>('/api/livecall/sessions', {
        method: 'POST',
        body: JSON.stringify({
          source_platform: 'web',
          capture_mode: captureMode,
          consent_confirmed: true,
        }),
      });
      setSession(created);
      setPanelOpen(true);

      // Stop cleanly if user clicks browser "Stop sharing"
      stream.getVideoTracks()[0]?.addEventListener('ended', () => {
        stopMonitoring(created.id);
      });

      intervalRef.current = setInterval(() => {
        captureAndAnalyzeFrame(created.id);
      }, 3000);
      loadHistory();
    } catch (err: any) {
      stopStreams();
      setError(err?.message || 'Capture permission denied or unsupported in this browser.');
    }
  };

  const pauseMonitoring = async () => {
    if (!session) return;
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    const updated = await apiFetch<LiveCallState>(`/api/livecall/sessions/${session.id}/pause`, { method: 'POST' });
    setSession(updated);
  };

  const resumeMonitoring = async () => {
    if (!session) return;
    const updated = await apiFetch<LiveCallState>(`/api/livecall/sessions/${session.id}/resume`, { method: 'POST' });
    setSession(updated);
    intervalRef.current = setInterval(() => captureAndAnalyzeFrame(session.id), 3000);
  };

  const stopMonitoring = async (idOverride?: string) => {
    const id = idOverride || session?.id;
    stopStreams();
    if (id) {
      try {
        const updated = await apiFetch<LiveCallState>(`/api/livecall/sessions/${id}/stop`, { method: 'POST' });
        setSession(updated);
      } catch {
        // ignore
      }
    }
    loadHistory();
  };

  const riskState = session?.current_risk_state || 'GREY';
  const style = RISK_STYLES[riskState];

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-500/15 text-violet-300">
            <Shield className="h-5 w-5" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">LiveCall Shield</h1>
        </div>
        <p className="mt-1 text-sm text-zinc-400">
          Consent-based real-time call deepfake companion using your actual PyTorch ViT vision model.
        </p>
      </div>

      {/* Honest Platform Restriction Notice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/25 bg-amber-500/10 p-4 text-xs text-amber-200">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
        <div className="space-y-1">
          <p className="font-semibold">Honest Technical Limitations</p>
          <p className="text-amber-200/80">
            WhatsApp and Android do not expose internal call audio/video streams to third-party apps. This web monitor uses explicit browser screen-share or camera consent (`getDisplayMedia` / `getUserMedia`) and samples 1 frame every 3 seconds with zero raw frame retention.
          </p>
        </div>
      </div>

      {/* Setup & Live Preview */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="surface-card space-y-5 p-6 lg:col-span-2">
          <div className="relative aspect-video w-full overflow-hidden rounded-xl border border-white/[0.08] bg-[#050608]">
            <video ref={videoRef} muted playsInline className="h-full w-full object-contain" />
            {!session || session.status === 'stopped' ? (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-zinc-500">
                <Shield className="h-10 w-10 stroke-[1.25]" />
                <p className="text-xs">Start a consented monitoring session to inspect live frames</p>
              </div>
            ) : (
              <div className={`absolute left-3 top-3 inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold backdrop-blur-md ${style.ring}`}>
                <span className={`h-2 w-2 rounded-full ${style.dot}`} />
                {riskState} · {session.status.toUpperCase()}
              </div>
            )}
          </div>
          <canvas ref={canvasRef} className="hidden" />

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => setCaptureMode('screen_share')}
              disabled={session?.status === 'active'}
              className={`flex items-center gap-3 rounded-xl border p-3.5 text-left text-xs transition ${
                captureMode === 'screen_share'
                  ? 'border-blue-500/50 bg-blue-500/10 text-white'
                  : 'border-white/[0.08] bg-white/[0.02] text-zinc-400 hover:border-white/[0.18]'
              }`}
            >
              <MonitorUp className="h-5 w-5 text-blue-400" />
              <div>
                <p className="font-semibold">Screen / Window Share</p>
                <p className="text-[11px] text-zinc-500">Browser call tab or window</p>
              </div>
            </button>

            <button
              type="button"
              onClick={() => setCaptureMode('camera')}
              disabled={session?.status === 'active'}
              className={`flex items-center gap-3 rounded-xl border p-3.5 text-left text-xs transition ${
                captureMode === 'camera'
                  ? 'border-blue-500/50 bg-blue-500/10 text-white'
                  : 'border-white/[0.08] bg-white/[0.02] text-zinc-400 hover:border-white/[0.18]'
              }`}
            >
              <Camera className="h-5 w-5 text-violet-400" />
              <div>
                <p className="font-semibold">Local Camera Test</p>
                <p className="text-[11px] text-zinc-500">Live webcam verification demo</p>
              </div>
            </button>
          </div>

          <label className="flex items-start gap-2.5 text-xs text-zinc-300">
            <input
              type="checkbox"
              checked={consentChecked}
              onChange={(e) => setConsentChecked(e.target.checked)}
              className="mt-0.5 rounded border-zinc-700 bg-zinc-900"
            />
            <span>
              I explicitly consent to sampling frames during this session for real-time AI analysis. Raw frames are deleted immediately after scoring.
            </span>
          </label>

          {error && (
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
              {error}
            </div>
          )}

          <div className="flex flex-wrap gap-2.5">
            {(!session || session.status === 'stopped') && (
              <button type="button" onClick={startMonitoring} className="btn-accent">
                <Play className="h-4 w-4" /> Enable LiveCall Shield
              </button>
            )}
            {session?.status === 'active' && (
              <button type="button" onClick={pauseMonitoring} className="btn-secondary">
                <Pause className="h-4 w-4" /> Pause
              </button>
            )}
            {session?.status === 'paused' && (
              <button type="button" onClick={resumeMonitoring} className="btn-primary">
                <Play className="h-4 w-4" /> Resume
              </button>
            )}
            {session && session.status !== 'stopped' && (
              <button type="button" onClick={() => stopMonitoring()} className="btn-secondary !border-rose-500/40 !text-rose-300">
                <Square className="h-3.5 w-3.5 fill-current" /> Stop monitoring
              </button>
            )}
          </div>
        </div>

        {/* Android Companion Card */}
        <div className="surface-card flex flex-col justify-between space-y-4 p-6">
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Smartphone className="h-4 w-4 text-emerald-400" />
              Android Companion App
            </div>
            <p className="text-xs leading-relaxed text-zinc-400">
              A separate Kotlin + Jetpack Compose companion project is included in <code className="rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-[11px] text-zinc-200">/android-companion</code> implementing:
            </p>
            <ul className="space-y-1.5 text-xs text-zinc-300">
              <li>• Draggable <code className="font-mono text-[11px]">SYSTEM_ALERT_WINDOW</code> overlay</li>
              <li>• Foreground service + persistent notification</li>
              <li>• Per-session <code className="font-mono text-[11px]">MediaProjection</code> consent</li>
              <li>• <code className="font-mono text-[11px]">FLAG_SECURE</code> black-frame detection</li>
              <li>• Retrofit/TLS API integration</li>
            </ul>
          </div>
          <div className="flex items-start gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] p-3 text-[11px] text-zinc-400">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-400" />
            <span>Open in Android Studio to compile APK and test on a physical Android device.</span>
          </div>
        </div>
      </div>

      {/* Session History */}
      <div className="surface-card p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Recent LiveCall Shield sessions</h2>
        {history.length === 0 ? (
          <p className="py-4 text-center text-xs text-zinc-500">No monitoring sessions recorded yet.</p>
        ) : (
          <div className="divide-y divide-white/[0.06] text-xs">
            {history.map((s) => (
              <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <div>
                  <span className="font-medium capitalize text-white">{s.source_platform} · {s.capture_mode.replace('_', ' ')}</span>
                  <p className="text-[11px] text-zinc-500">{formatDate(s.started_at)} · {s.frames_evaluated} frames analyzed</p>
                </div>
                <span className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold ${RISK_STYLES[s.current_risk_state].ring}`}>
                  {s.current_risk_state}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Draggable Semi-Transparent Floating Shield Icon + Compact Panel */}
      {session && session.status !== 'stopped' && (
        <div
          style={{ right: `${floatingPos.x}px`, bottom: `${floatingPos.y}px` }}
          className="fixed z-50 flex flex-col items-end gap-2"
        >
          {panelOpen && (
            <div className="w-72 rounded-2xl border border-white/[0.14] bg-[#0e1117]/90 p-4 shadow-2xl backdrop-blur-xl">
              <div className="flex items-center justify-between border-b border-white/[0.07] pb-2.5">
                <div className="flex items-center gap-2">
                  <span className={`h-2 w-2 rounded-full ${style.dot}`} />
                  <span className="text-xs font-semibold text-white">LiveCall Shield · {riskState}</span>
                </div>
                <button type="button" onClick={() => setPanelOpen(false)} className="text-zinc-400 hover:text-white" aria-label="Collapse panel">
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="mt-3 space-y-2 text-[11px]">
                <p className="text-zinc-300">{style.label}</p>
                <div className="grid grid-cols-2 gap-2 font-mono">
                  <div className="rounded-lg bg-white/[0.04] p-2">
                    <span className="text-zinc-500">Video</span>
                    <p className="text-white">{session.latest_video_score !== null ? session.latest_video_score.toFixed(2) : '—'}</p>
                  </div>
                  <div className="rounded-lg bg-white/[0.04] p-2">
                    <span className="text-zinc-500">Audio</span>
                    <p className="text-white">{session.latest_audio_score !== null ? session.latest_audio_score.toFixed(2) : '—'}</p>
                  </div>
                </div>
                <p className="text-[10px] text-zinc-500">
                  Frames: {session.frames_evaluated} · Last: {session.last_analysis_at ? formatDate(session.last_analysis_at) : 'Waiting…'}
                </p>
                <div className="flex gap-1.5 pt-1">
                  {session.status === 'active' ? (
                    <button type="button" onClick={pauseMonitoring} className="btn-secondary flex-1 !py-1.5 !text-[11px]">
                      Pause
                    </button>
                  ) : (
                    <button type="button" onClick={resumeMonitoring} className="btn-primary flex-1 !py-1.5 !text-[11px]">
                      Resume
                    </button>
                  )}
                  <button type="button" onClick={() => stopMonitoring()} className="btn-secondary flex-1 !border-rose-500/40 !py-1.5 !text-[11px] !text-rose-300">
                    Stop
                  </button>
                </div>
              </div>
            </div>
          )}

          <button
            type="button"
            onPointerDown={(e) => {
              dragRef.current = {
                dragging: true,
                startX: e.clientX,
                startY: e.clientY,
                origX: floatingPos.x,
                origY: floatingPos.y,
              };
            }}
            onPointerMove={(e) => {
              if (!dragRef.current.dragging) return;
              const dx = dragRef.current.startX - e.clientX;
              const dy = dragRef.current.startY - e.clientY;
              setFloatingPos({
                x: Math.max(12, Math.min(window.innerWidth - 72, dragRef.current.origX + dx)),
                y: Math.max(12, Math.min(window.innerHeight - 72, dragRef.current.origY + dy)),
              });
            }}
            onPointerUp={() => {
              dragRef.current.dragging = false;
            }}
            onClick={() => setPanelOpen((v) => !v)}
            title="Drag to reposition · Click to toggle LiveCall Shield panel"
            className={`flex h-12 w-12 items-center justify-center rounded-full border backdrop-blur-xl shadow-lg transition hover:scale-105 ${style.ring}`}
          >
            <Shield className="h-5 w-5" />
          </button>
        </div>
      )}
    </div>
  );
}
