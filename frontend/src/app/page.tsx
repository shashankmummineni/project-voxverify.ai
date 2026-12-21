'use client';

import React from 'react';
import Link from 'next/link';
import { motion } from 'framer-motion';
import {
  ShieldCheck,
  Mic,
  Film,
  Layers,
  Shield,
  Lock,
  ArrowRight,
  Cpu,
  Eye,
  FileSearch,
  CheckCircle2,
  Activity,
  Trash2,
  AlertTriangle,
} from 'lucide-react';
import { PublicNavbar } from '@/components/PublicNavbar';
import { Footer } from '@/components/Footer';
import { useAuth } from '@/context/AuthContext';

const FEATURES = [
  {
    icon: Mic,
    title: 'Voice Deepfake Analysis',
    desc: 'Evaluates 3-second overlapping speech windows using pretrained Wav2Vec2 with energy VAD, SNR estimation, and segment-level flagging.',
    accent: 'text-blue-400 bg-blue-500/10',
  },
  {
    icon: Film,
    title: 'Video Manipulation Detection',
    desc: 'Samples frames, detects and tracks faces with OpenCV, and scores crops using a pretrained Vision Transformer (ViT) classifier.',
    accent: 'text-violet-400 bg-violet-500/10',
  },
  {
    icon: Layers,
    title: 'Multimodal Late Fusion',
    desc: 'Combines voice and video scores using reliability weights plus a mouth-motion vs. speech-energy sync indicator.',
    accent: 'text-emerald-400 bg-emerald-500/10',
  },
  {
    icon: Shield,
    title: 'LiveCall Shield Companion',
    desc: 'Consent-based real-time monitoring with a floating transparent shield icon, GREEN/YELLOW/RED/GREY status, and Android Kotlin companion.',
    accent: 'text-cyan-400 bg-cyan-500/10',
  },
  {
    icon: FileSearch,
    title: 'Explainable AI Reports',
    desc: 'Every report details why media was flagged, suspicious timestamps, signal quality, model versions, and printable PDF/JSON export.',
    accent: 'text-amber-300 bg-amber-500/10',
  },
  {
    icon: Lock,
    title: 'Zero-Trust Privacy & RBAC',
    desc: 'Argon2id hashing, HTTP-only sessions, streaming upload validation, automatic media deletion, and strict admin privacy walls.',
    accent: 'text-rose-400 bg-rose-500/10',
  },
];

const STEPS = [
  { step: '01', title: 'Upload or Capture', desc: 'Drag and drop audio/video (up to 100 MB), record via microphone, or enable consented LiveCall Shield capture.' },
  { step: '02', title: 'Secure Preprocessing', desc: 'Magic-byte MIME validation, streaming size enforcement, face crop alignment, and 16 kHz audio segmentation.' },
  { step: '03', title: 'Real Neural Inference', desc: 'Genuine PyTorch forward passes on pretrained Hugging Face models—never random numbers or hidden mocks.' },
  { step: '04', title: 'Explainable Report & Purge', desc: 'Inspect timestamps, modality scores, and fusion reasoning while raw media is deleted immediately.' },
];

const FAQS = [
  {
    q: 'Can VoxVerifyAI guarantee 100% accuracy?',
    a: 'No. Deepfake detection is probabilistic and can produce false positives and false negatives depending on compression, lighting, noise, or unseen generators. We always surface uncalibrated model scores and clear disclaimers.',
  },
  {
    q: 'Are uploaded audio and video files stored on the server?',
    a: 'No. Uploaded files are streamed into isolated temporary directories and automatically deleted immediately after inference completes. Only structured verification metadata is stored in your account history.',
  },
  {
    q: 'Can LiveCall Shield silently monitor WhatsApp calls?',
    a: 'No. WhatsApp and Android restrict direct access to internal VoIP streams and protect sensitive surfaces. LiveCall Shield works strictly through explicit user consent, supported screen/media capture APIs, and visible monitoring indicators.',
  },
  {
    q: 'Can platform administrators view my private recordings or reports?',
    a: 'No. By default, administrators only see account and operational metadata (counts, service health, error logs). Viewing a single report requires an explicit, time-limited consent grant from the user and is recorded in the audit log.',
  },
];

export default function LandingPage() {
  const { aiStatus } = useAuth();

  return (
    <div className="min-h-screen bg-[#07080a] text-zinc-100">
      <PublicNavbar />

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-white/[0.06]">
        <div className="pointer-events-none absolute inset-0 bg-grid-subtle bg-[size:48px_48px] opacity-60" />
        <div className="pointer-events-none absolute left-1/2 top-0 h-[420px] w-[720px] -translate-x-1/2 rounded-full bg-gradient-to-b from-blue-600/20 via-violet-600/10 to-transparent blur-3xl" />

        <div className="relative mx-auto max-w-7xl px-4 pb-20 pt-20 sm:px-6 lg:px-8 lg:pt-28">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mx-auto max-w-3xl text-center"
          >
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/[0.1] bg-white/[0.04] px-3 py-1 text-xs text-zinc-300">
              <span className={`h-1.5 w-1.5 rounded-full ${aiStatus?.real_ai_active ? 'bg-emerald-400' : 'bg-amber-400'}`} />
              <span>VoxVerifyAI 3.0 · Next-Gen Deepfake &amp; LiveCall Security</span>
            </div>

            <h1 className="text-4xl font-bold tracking-tight text-white sm:text-6xl">
              Verify voice, video &amp; live calls with{' '}
              <span className="bg-gradient-to-r from-blue-400 via-violet-400 to-emerald-400 bg-clip-text text-transparent">
                honest AI
              </span>
            </h1>

            <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-zinc-400 sm:text-lg">
              Multimodal deepfake detection built for cybersecurity, journalism, and digital identity protection—powered by real PyTorch models, explainable reports, and privacy-first ephemeral processing.
            </p>

            <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link href="/register" className="btn-accent w-full !px-6 !py-3 sm:w-auto">
                Start verifying free
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/dashboard/livecall" className="btn-secondary w-full !px-6 !py-3 sm:w-auto">
                <Shield className="h-4 w-4 text-emerald-400" />
                Explore LiveCall Shield
              </Link>
            </div>
          </motion.div>

          {/* Realistic Product Preview Window */}
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.15 }}
            className="mx-auto mt-16 max-w-5xl"
          >
            <div className="surface-card overflow-hidden p-1.5">
              <div className="rounded-xl border border-white/[0.06] bg-[#0a0c11] p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06] pb-4">
                  <div className="flex items-center gap-2 text-xs text-zinc-400">
                    <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
                    <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
                    <span className="h-2.5 w-2.5 rounded-full bg-zinc-700" />
                    <span className="ml-2 font-mono text-[11px] text-zinc-500">
                      voxverify.ai/dashboard/multimodal
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 ${
                      aiStatus?.audio_model_status === 'ACTIVE'
                        ? 'border-emerald-500/25 bg-emerald-500/10 text-emerald-400'
                        : 'border-amber-500/25 bg-amber-500/10 text-amber-300'
                    }`}>
                      <Mic className="h-3 w-3" /> Voice: {aiStatus?.audio_model_status || 'CHECKING'}
                    </span>
                    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 ${
                      aiStatus?.video_model_status === 'ACTIVE'
                        ? 'border-emerald-500/25 bg-emerald-500/10 text-emerald-400'
                        : 'border-amber-500/25 bg-amber-500/10 text-amber-300'
                    }`}>
                      <Film className="h-3 w-3" /> Video: {aiStatus?.video_model_status || 'CHECKING'}
                    </span>
                  </div>
                </div>

                <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="surface-panel space-y-2 p-4">
                    <div className="flex items-center gap-2 text-xs font-medium text-blue-400">
                      <Mic className="h-4 w-4" /> Voice Engine
                    </div>
                    <p className="font-mono text-xs text-zinc-300 break-all">
                      {aiStatus?.audio_model || 'mo-thecreator/Deepfake-audio-detection'}
                    </p>
                    <p className="text-[11px] text-zinc-500">Wav2Vec2 · 16 kHz · Energy VAD · 3s windows</p>
                  </div>

                  <div className="surface-panel space-y-2 p-4">
                    <div className="flex items-center gap-2 text-xs font-medium text-violet-400">
                      <Film className="h-4 w-4" /> Vision Engine
                    </div>
                    <p className="font-mono text-xs text-zinc-300 break-all">
                      {aiStatus?.video_model || 'dima806/deepfake_vs_real_image_detection'}
                    </p>
                    <p className="text-[11px] text-zinc-500">ViT · OpenCV face track · 224×224 crops</p>
                  </div>

                  <div className="surface-panel space-y-2 p-4">
                    <div className="flex items-center gap-2 text-xs font-medium text-emerald-400">
                      <Activity className="h-4 w-4" /> Privacy Guarantee
                    </div>
                    <p className="text-xs font-semibold text-zinc-200">Ephemeral Media Processing</p>
                    <p className="text-[11px] text-zinc-500">
                      Zero raw audio/video saved. Temp files purged immediately in finally blocks.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Features Grid */}
      <section id="features" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-widest text-blue-400">Capabilities</p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-white">
            Built like a real security platform
          </h2>
          <p className="mt-3 text-sm text-zinc-400">
            Every feature is wired to real APIs, persistent database records, and transparent model diagnostics.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="surface-card p-6 transition hover:border-white/[0.15]">
                <div className={`mb-4 flex h-10 w-10 items-center justify-center rounded-xl ${f.accent}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-base font-semibold text-white">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-400">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-y border-white/[0.06] bg-[#0a0c11]/70 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-semibold uppercase tracking-widest text-violet-400">Pipeline</p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-white">How VoxVerifyAI works</h2>
          </div>

          <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((s) => (
              <div key={s.step} className="surface-panel p-5">
                <span className="font-mono text-xs font-semibold text-blue-400">{s.step}</span>
                <h3 className="mt-2 text-sm font-semibold text-white">{s.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-400">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* LiveCall Shield Highlight */}
      <section id="livecall" className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="surface-card grid grid-cols-1 items-center gap-10 p-8 lg:grid-cols-2 lg:p-12">
          <div className="space-y-5">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-violet-500/30 bg-violet-500/10 px-3 py-1 text-xs font-medium text-violet-300">
              <Shield className="h-3.5 w-3.5" /> VoxVerifyAI LiveCall Shield
            </span>
            <h2 className="text-3xl font-bold tracking-tight text-white">
              Real-time call risk indicators with strict consent
            </h2>
            <p className="text-sm leading-relaxed text-zinc-400">
              An optional floating security companion for supported browser screen-share and Android overlay workflows. Displays honest GREEN / YELLOW / RED / GREY status with timestamps and immediate pause/stop controls.
            </p>
            <ul className="space-y-2.5 text-xs text-zinc-300">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Draggable semi-transparent floating shield icon
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                Web live monitor + Kotlin/Jetpack Compose Android companion
              </li>
              <li className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                Honest OS limits: never bypasses WhatsApp or Android protections
              </li>
            </ul>
            <Link href="/dashboard/livecall" className="btn-accent">
              Open LiveCall Shield
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-3">
            {[
              { state: 'GREEN', label: 'No strong indicators', ring: 'border-emerald-500/30 bg-emerald-500/5 text-emerald-400' },
              { state: 'YELLOW', label: 'Suspicious / uncertain', ring: 'border-amber-500/30 bg-amber-500/5 text-amber-300' },
              { state: 'RED', label: 'Strong indicators', ring: 'border-rose-500/30 bg-rose-500/5 text-rose-400' },
              { state: 'GREY', label: 'Not monitoring', ring: 'border-white/[0.1] bg-white/[0.03] text-zinc-400' },
            ].map((item) => (
              <div key={item.state} className={`rounded-2xl border p-5 ${item.ring}`}>
                <Shield className="mb-3 h-7 w-7" />
                <p className="font-mono text-sm font-bold">{item.state}</p>
                <p className="mt-1 text-xs opacity-80">{item.label}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Security & Privacy */}
      <section id="security" className="border-t border-white/[0.06] bg-[#0a0c11]/70 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            <div className="surface-panel space-y-2 p-5">
              <Lock className="h-5 w-5 text-emerald-400" />
              <h3 className="text-sm font-semibold text-white">Argon2id &amp; HttpOnly Sessions</h3>
              <p className="text-xs text-zinc-400">
                Passwords hashed with Argon2id; opaque session tokens stored SHA-256 hashed in PostgreSQL with revocation and optional admin TOTP MFA.
              </p>
            </div>
            <div className="surface-panel space-y-2 p-5">
              <Trash2 className="h-5 w-5 text-blue-400" />
              <h3 className="text-sm font-semibold text-white">Ephemeral Uploads &amp; Magic-Byte Validation</h3>
              <p className="text-xs text-zinc-400">
                Streaming chunked size caps prevent memory exhaustion. File headers are verified against real MIME signatures and purged immediately after processing.
              </p>
            </div>
            <div className="surface-panel space-y-2 p-5">
              <Eye className="h-5 w-5 text-violet-400" />
              <h3 className="text-sm font-semibold text-white">Admin Privacy Wall</h3>
              <p className="text-xs text-zinc-400">
                Admins monitor service health and operational counts only—never private recordings or passwords without explicit, logged user consent.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="mx-auto max-w-4xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="mb-10 text-center">
          <h2 className="text-2xl font-bold text-white sm:text-3xl">Frequently asked questions</h2>
        </div>
        <div className="space-y-3">
          {FAQS.map((f) => (
            <div key={f.q} className="surface-panel p-5">
              <h3 className="text-sm font-semibold text-white">{f.q}</h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-400">{f.a}</p>
            </div>
          ))}
        </div>
      </section>

      <Footer />
    </div>
  );
}
