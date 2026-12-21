'use client';

import React from 'react';
import Link from 'next/link';
import { ShieldCheck } from 'lucide-react';

export function Footer() {
  return (
    <footer className="border-t border-white/[0.06] bg-[#07080a] py-12">
      <div className="mx-auto flex max-w-7xl flex-col justify-between gap-8 px-4 sm:px-6 md:flex-row lg:px-8">
        <div className="max-w-sm space-y-3">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 text-white">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <span className="text-sm font-semibold text-white">VoxVerifyAI 3.0</span>
          </div>
          <p className="text-xs leading-relaxed text-zinc-500">
            Privacy-first multimodal deepfake verification and digital identity security platform.
            Scores are probabilistic indicators and may produce false positives or false negatives.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-8 text-xs sm:grid-cols-3">
          <div className="space-y-2.5">
            <p className="font-semibold text-zinc-200">Platform</p>
            <div className="flex flex-col gap-2 text-zinc-500">
              <Link href="/dashboard/voice" className="hover:text-zinc-200">Voice Verification</Link>
              <Link href="/dashboard/video" className="hover:text-zinc-200">Video Verification</Link>
              <Link href="/dashboard/multimodal" className="hover:text-zinc-200">Multimodal Fusion</Link>
              <Link href="/dashboard/livecall" className="hover:text-zinc-200">LiveCall Shield</Link>
            </div>
          </div>

          <div className="space-y-2.5">
            <p className="font-semibold text-zinc-200">Account</p>
            <div className="flex flex-col gap-2 text-zinc-500">
              <Link href="/login" className="hover:text-zinc-200">Sign in</Link>
              <Link href="/register" className="hover:text-zinc-200">Create account</Link>
              <Link href="/dashboard/history" className="hover:text-zinc-200">History</Link>
              <Link href="/dashboard/privacy" className="hover:text-zinc-200">Privacy &amp; Security</Link>
            </div>
          </div>

          <div className="space-y-2.5">
            <p className="font-semibold text-zinc-200">Trust</p>
            <div className="flex flex-col gap-2 text-zinc-500">
              <Link href="/#security" className="hover:text-zinc-200">Security Architecture</Link>
              <Link href="/#faq" className="hover:text-zinc-200">Limitations &amp; FAQ</Link>
              <Link href="/admin" className="hover:text-zinc-200">Admin Console</Link>
            </div>
          </div>
        </div>
      </div>

      <div className="mx-auto mt-10 flex max-w-7xl flex-col items-center justify-between gap-2 border-t border-white/[0.05] px-4 pt-6 text-[11px] text-zinc-600 sm:flex-row sm:px-6 lg:px-8">
        <span>© {new Date().getFullYear()} VoxVerifyAI 3.0. Built with transparency &amp; user consent.</span>
        <span>Zero raw media retention by default</span>
      </div>
    </footer>
  );
}
