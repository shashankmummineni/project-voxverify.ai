'use client';

import React from 'react';
import Link from 'next/link';
import {
  ShieldCheck,
  ShieldAlert,
  AlertCircle,
  Download,
  Printer,
  RefreshCw,
  Info,
  ExternalLink,
  CheckCircle2,
  Waves,
  Activity,
} from 'lucide-react';
import type { VerificationResult as ResultData } from '@/lib/types';
import { formatBytes, formatDate, riskBadgeClasses } from '@/lib/api';
import { VideoTimeline } from './VideoTimeline';
import { FrameAnalysisPanel } from './FrameAnalysisPanel';

interface VerificationResultProps {
  result: ResultData;
  onSeek?: (timestampSec: number) => void;
  onReset?: () => void;
  showReportLink?: boolean;
}

export const VerificationResult: React.FC<VerificationResultProps> = ({
  result,
  onSeek,
  onReset,
  showReportLink = true,
}) => {
  const isManipulated = result.overall_assessment === 'Potentially manipulated';
  const isAuthentic = result.overall_assessment === 'Likely authentic';
  const scorePct = result.overall_score !== null ? `${(result.overall_score * 100).toFixed(1)}%` : 'N/A';

  const handleDownloadJson = () => {
    const clean = {
      ...result,
      timeline: result.timeline.map(({ face_crop_b64, ...rest }) => rest),
      suspicious_segments: result.suspicious_segments.map(({ face_crop_b64, ...rest }) => rest),
    };
    const blob = new Blob([JSON.stringify(clean, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `voxverify-report-${result.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      {/* Header Summary Card */}
      <div className="surface-card space-y-5 p-6">
        <div className="flex flex-col justify-between gap-4 border-b border-white/[0.07] pb-5 md:flex-row md:items-center">
          <div className="flex items-start gap-3.5">
            <div
              className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border ${
                isManipulated
                  ? 'border-rose-500/30 bg-rose-500/10 text-rose-400'
                  : isAuthentic
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400'
                  : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
              }`}
            >
              {isManipulated ? (
                <ShieldAlert className="h-6 w-6" />
              ) : isAuthentic ? (
                <ShieldCheck className="h-6 w-6" />
              ) : (
                <AlertCircle className="h-6 w-6" />
              )}
            </div>

            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                  {result.verification_type} verification
                </span>
                <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${riskBadgeClasses(result.overall_assessment)}`}>
                  {result.modality_status}
                </span>
                {result.is_demo && (
                  <span className="rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-bold text-amber-300">
                    DEMO RESULT — NOT REAL AI
                  </span>
                )}
              </div>
              <h2 className="text-2xl font-bold tracking-tight text-white">{result.overall_assessment}</h2>
              <p className="font-mono text-[11px] text-zinc-500">
                {result.file_name} · {result.file_type || 'media'} · {formatBytes(result.file_size_bytes)} · {formatDate(result.created_at)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 print:hidden">
            <button type="button" onClick={handleDownloadJson} className="btn-secondary !px-3 !py-2 !text-xs">
              <Download className="h-3.5 w-3.5" /> JSON
            </button>
            <button type="button" onClick={() => window.print()} className="btn-secondary !px-3 !py-2 !text-xs">
              <Printer className="h-3.5 w-3.5" /> Print / PDF
            </button>
            {showReportLink && result.id !== 'ephemeral' && (
              <Link href={`/reports/${result.id}`} className="btn-secondary !px-3 !py-2 !text-xs">
                <ExternalLink className="h-3.5 w-3.5" /> Full report
              </Link>
            )}
            {onReset && (
              <button type="button" onClick={onReset} className="btn-primary !px-3 !py-2 !text-xs">
                <RefreshCw className="h-3.5 w-3.5" /> Verify another
              </button>
            )}
          </div>
        </div>

        {/* Metrics Grid */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="surface-panel p-3.5">
            <p className="text-[11px] text-zinc-500">Uncalibrated score</p>
            <p className="mt-1 font-mono text-2xl font-bold text-white">{scorePct}</p>
            <p className="font-mono text-[10px] text-zinc-500">
              raw: {result.overall_score !== null ? result.overall_score.toFixed(4) : '—'}
            </p>
          </div>

          <div className="surface-panel p-3.5">
            <p className="text-[11px] text-zinc-500">
              {result.verification_type === 'voice' ? 'Audio segments' : 'Frames analyzed'}
            </p>
            <p className="mt-1 font-mono text-2xl font-bold text-white">
              {result.verification_type === 'voice' ? result.segments_analyzed : result.frames_analyzed}
            </p>
            <p className="font-mono text-[10px] text-zinc-500">{result.processing_time_ms} ms</p>
          </div>

          <div className="surface-panel p-3.5">
            <p className="text-[11px] text-zinc-500">Duration</p>
            <p className="mt-1 font-mono text-2xl font-bold text-white">{result.duration_sec.toFixed(1)}s</p>
            <p className="text-[10px] text-zinc-500">
              {result.verification_type === 'voice' ? 'Audio stream' : result.face_detected ? 'Face detected' : 'No face detected'}
            </p>
          </div>

          <div className="surface-panel p-3.5">
            <p className="text-[11px] text-zinc-500">Modality breakdown</p>
            <div className="mt-1.5 space-y-1 font-mono text-xs text-zinc-300">
              <div className="flex justify-between">
                <span className="text-zinc-500">Voice</span>
                <span>{result.audio_score !== null ? result.audio_score.toFixed(2) : '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-zinc-500">Video</span>
                <span>{result.video_score !== null ? result.video_score.toFixed(2) : '—'}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Models Used */}
        <div className="flex flex-wrap gap-3 text-[11px] text-zinc-400">
          {result.audio_model_used && (
            <span className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-2.5 py-1 font-mono">
              Voice model: {result.audio_model_used}
            </span>
          )}
          {result.video_model_used && (
            <span className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-2.5 py-1 font-mono">
              Video model: {result.video_model_used}
            </span>
          )}
        </div>

        {/* Explainable AI Reasons */}
        {result.explainability_reasons.length > 0 && (
          <div className="surface-panel space-y-2 p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-zinc-200">
              Why this result was produced
            </p>
            <ul className="space-y-1.5">
              {result.explainability_reasons.map((reason, idx) => (
                <li key={idx} className="flex items-start gap-2 text-xs text-zinc-300">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-400" />
                  <span>{reason}</span>
                </li>
              ))}
            </ul>
            {result.fusion_explanation && (
              <p className="border-t border-white/[0.06] pt-2 text-[11px] text-zinc-500">
                {result.fusion_explanation}
              </p>
            )}
          </div>
        )}

        {/* Signal Quality & Lip-Sync */}
        {(result.signal_quality || result.lip_sync?.available) && (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {result.signal_quality && (
              <div className="surface-panel space-y-2 p-4">
                <div className="flex items-center gap-2 text-xs font-semibold text-zinc-200">
                  <Waves className="h-4 w-4 text-blue-400" />
                  Audio Signal Quality
                </div>
                <div className="grid grid-cols-2 gap-2 font-mono text-[11px] text-zinc-400">
                  <span>Status: <strong className="text-zinc-200">{result.signal_quality.quality_status}</strong></span>
                  <span>SNR est.: <strong className="text-zinc-200">{result.signal_quality.snr_estimate_db} dB</strong></span>
                  <span>Speech ratio: <strong className="text-zinc-200">{Math.round((result.signal_quality.speech_activity_ratio || 0) * 100)}%</strong></span>
                  <span>RMS level: <strong className="text-zinc-200">{result.signal_quality.rms_db} dB</strong></span>
                </div>
              </div>
            )}

            {result.lip_sync && (
              <div className="surface-panel space-y-2 p-4">
                <div className="flex items-center gap-2 text-xs font-semibold text-zinc-200">
                  <Activity className="h-4 w-4 text-violet-400" />
                  Lip-Sync Consistency Indicator
                </div>
                <p className="text-xs text-zinc-300">{result.lip_sync.note}</p>
                {result.lip_sync.available && (
                  <p className="font-mono text-[11px] text-zinc-500">
                    Correlation r={result.lip_sync.correlation} · Samples={result.lip_sync.samples_compared}
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Timelines */}
      {result.timeline.length > 0 && (
        <VideoTimeline
          timeline={result.timeline}
          title={result.verification_type === 'voice' ? 'Audio Segment Score Timeline' : 'Frame-Level Manipulation Score Timeline'}
          onSeek={onSeek}
        />
      )}

      {result.verification_type === 'multimodal' && result.audio_timeline.length > 0 && (
        <VideoTimeline
          timeline={result.audio_timeline}
          title="Audio Stream Segment Score Timeline"
        />
      )}

      {/* Frame / Segment Evidence */}
      {result.timeline.length > 0 && <FrameAnalysisPanel timeline={result.timeline} onSeek={onSeek} />}

      {/* Honest Disclaimer */}
      <div className="flex items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3.5 text-xs text-zinc-400">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-zinc-500" />
        <span>{result.disclaimer}</span>
      </div>
    </div>
  );
};
