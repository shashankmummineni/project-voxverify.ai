'use client';

import React, { useEffect, useRef, useState } from 'react';
import { Upload, Mic, Film, Layers, Square, AlertCircle, Loader2, X } from 'lucide-react';
import { apiFetch, formatBytes } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import type { VerificationResult as ResultData } from '@/lib/types';
import { AudioPlayer } from './AudioPlayer';
import { VideoPlayer } from './VideoPlayer';
import { AnalysisProgress } from './AnalysisProgress';
import { VerificationResult } from './VerificationResult';

interface VerificationWorkspaceProps {
  mode: 'voice' | 'video' | 'multimodal';
}

const MODE_META = {
  voice: {
    title: 'Voice Deepfake Verification',
    subtitle: 'Analyze speech recordings or live microphone captures for synthetic speech and voice-cloning indicators.',
    accept: 'audio/*',
    formats: 'WAV, MP3, FLAC, OGG, M4A, AAC, WebM · Max 100 MB',
    endpoint: '/api/verify/voice',
    stage: 'Running Wav2Vec2 acoustic window inference',
    icon: Mic,
  },
  video: {
    title: 'Video Deepfake Verification',
    subtitle: 'Sample frames, detect & track faces, and inspect manipulation indicators with a pretrained ViT classifier.',
    accept: 'video/*',
    formats: 'MP4, MOV, WebM, AVI, MKV · Max 100 MB',
    endpoint: '/api/verify/video',
    stage: 'Extracting frames, detecting faces, and running ViT inference',
    icon: Film,
  },
  multimodal: {
    title: 'Multimodal Verification',
    subtitle: 'Analyze audio and video streams jointly with reliability-weighted late fusion and mouth-motion sync checks.',
    accept: 'video/*',
    formats: 'MP4, MOV, WebM, AVI, MKV (with audio track) · Max 100 MB',
    endpoint: '/api/verify/multimodal',
    stage: 'Running dual-stream audio + video inference and fusion',
    icon: Layers,
  },
};

export const VerificationWorkspace: React.FC<VerificationWorkspaceProps> = ({ mode }) => {
  const meta = MODE_META[mode];
  const Icon = meta.icon;
  const { aiStatus } = useAuth();

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState<ResultData | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      if (streamRef.current) streamRef.current.getTracks().forEach((t) => t.stop());
    };
  }, [previewUrl]);

  const selectFile = (next: File) => {
    if (next.size > 100 * 1024 * 1024) {
      setErrorMsg('File size exceeds the 100 MB limit.');
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(next);
    setPreviewUrl(URL.createObjectURL(next));
    setResult(null);
    setErrorMsg(null);
  };

  const reset = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(null);
    setPreviewUrl(null);
    setResult(null);
    setErrorMsg(null);
    setIsAnalyzing(false);
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream);
      const chunks: BlobPart[] = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
      };
      recorder.onstop = () => {
        const mime = recorder.mimeType || 'audio/webm';
        const ext = mime.includes('wav') ? 'wav' : mime.includes('ogg') ? 'ogg' : 'webm';
        const blob = new Blob(chunks, { type: mime });
        selectFile(new File([blob], `mic_recording_${Date.now()}.${ext}`, { type: mime }));
        stream.getTracks().forEach((t) => t.stop());
      };
      recorder.start();
      recorderRef.current = recorder;
      setIsRecording(true);
      setErrorMsg(null);
    } catch {
      setErrorMsg('Microphone permission denied or unsupported in this browser.');
    }
  };

  const stopRecording = () => {
    if (recorderRef.current && isRecording) {
      recorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const runVerification = async () => {
    if (!file) return;
    setIsAnalyzing(true);
    setErrorMsg(null);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const data = await apiFetch<ResultData>(meta.endpoint, { method: 'POST', body: fd });
      setResult(data);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Verification failed. Please verify backend status and try again.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleSeek = (sec: number) => {
    if (videoRef.current) {
      videoRef.current.currentTime = sec;
      videoRef.current.play().catch(() => {});
    }
  };

  const modelOffline =
    (mode === 'voice' && aiStatus?.audio_model_status === 'UNAVAILABLE') ||
    (mode === 'video' && aiStatus?.video_model_status === 'UNAVAILABLE');

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-500/10 text-blue-400">
            <Icon className="h-5 w-5" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">{meta.title}</h1>
        </div>
        <p className="text-sm text-zinc-400">{meta.subtitle}</p>
      </div>

      {modelOffline && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <span>
            The required pretrained AI model is currently unavailable. Uploads will return an honest unavailable status rather than fabricated scores.
          </span>
        </div>
      )}

      {!result ? (
        <div className="surface-card space-y-5 p-6">
          <div className={`grid grid-cols-1 gap-4 ${mode === 'voice' ? 'sm:grid-cols-2' : ''}`}>
            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                if (e.dataTransfer.files?.[0]) selectFile(e.dataTransfer.files[0]);
              }}
              className="group flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-white/[0.14] bg-white/[0.02] p-8 text-center transition hover:border-blue-500/50 hover:bg-white/[0.04]"
            >
              <Upload className="mb-2.5 h-7 w-7 text-zinc-400 transition group-hover:text-blue-400" />
              <span className="text-sm font-medium text-white">Drop file or click to upload</span>
              <span className="mt-1 text-[11px] text-zinc-500">{meta.formats}</span>
              <input
                type="file"
                accept={meta.accept}
                className="hidden"
                onChange={(e) => e.target.files?.[0] && selectFile(e.target.files[0])}
              />
            </label>

            {mode === 'voice' && (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-white/[0.14] bg-white/[0.02] p-8 text-center">
                {!isRecording ? (
                  <button type="button" onClick={startRecording} className="flex flex-col items-center gap-2">
                    <div className="flex h-11 w-11 items-center justify-center rounded-full bg-rose-500/15 text-rose-400 transition hover:bg-rose-500/25">
                      <Mic className="h-5 w-5" />
                    </div>
                    <span className="text-sm font-medium text-white">Record from microphone</span>
                    <span className="text-[11px] text-zinc-500">Uses browser MediaRecorder API</span>
                  </button>
                ) : (
                  <button type="button" onClick={stopRecording} className="flex flex-col items-center gap-2 text-rose-400">
                    <div className="flex h-11 w-11 animate-pulse items-center justify-center rounded-full bg-rose-600 text-white">
                      <Square className="h-4 w-4 fill-current" />
                    </div>
                    <span className="text-sm font-semibold">Stop recording</span>
                  </button>
                )}
              </div>
            )}
          </div>

          {file && (
            <div className="flex items-center justify-between rounded-xl border border-blue-500/25 bg-blue-500/5 px-4 py-2.5 text-xs">
              <div className="min-w-0 truncate text-zinc-200">
                <strong className="font-medium text-white">{file.name}</strong>{' '}
                <span className="text-zinc-400">({formatBytes(file.size)})</span>
              </div>
              <button type="button" onClick={reset} className="ml-3 rounded p-1 text-zinc-400 hover:text-white" aria-label="Clear file">
                <X className="h-4 w-4" />
              </button>
            </div>
          )}

          {mode === 'voice' ? <AudioPlayer src={previewUrl} /> : <VideoPlayer ref={videoRef} src={previewUrl} />}

          {errorMsg && (
            <div className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <button
            type="button"
            onClick={runVerification}
            disabled={!file || isAnalyzing}
            className="btn-accent w-full !py-3"
          >
            {isAnalyzing ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Analyzing…
              </>
            ) : (
              <>
                <Icon className="h-4 w-4" />
                Run {mode === 'multimodal' ? 'Multimodal' : mode === 'voice' ? 'Voice' : 'Video'} Verification
              </>
            )}
          </button>
        </div>
      ) : (
        <VerificationResult result={result} onSeek={handleSeek} onReset={reset} />
      )}

      {isAnalyzing && <AnalysisProgress stage={meta.stage} />}
    </div>
  );
};
