'use client';

import React from 'react';
import Link from 'next/link';
import { ShieldCheck, ArrowRight } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';

export function PublicNavbar() {
  const { user, aiStatus } = useAuth();
  const active = aiStatus?.real_ai_active;

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-[#07080a]/80 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 text-white shadow-md shadow-blue-500/20">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <span className="text-sm font-semibold tracking-tight text-white">
            VoxVerify<span className="text-zinc-400">AI</span>
          </span>
          <span className="hidden rounded-full border border-white/[0.1] bg-white/[0.04] px-2 py-0.5 text-[10px] font-medium text-zinc-400 sm:inline-block">
            3.0
          </span>
        </Link>

        <nav className="hidden items-center gap-7 text-sm text-zinc-400 md:flex">
          <Link href="/#features" className="transition hover:text-white">
            Features
          </Link>
          <Link href="/#how-it-works" className="transition hover:text-white">
            How it works
          </Link>
          <Link href="/#livecall" className="transition hover:text-white">
            LiveCall Shield
          </Link>
          <Link href="/#security" className="transition hover:text-white">
            Security
          </Link>
          <Link href="/#faq" className="transition hover:text-white">
            FAQ
          </Link>
        </nav>

        <div className="flex items-center gap-3">
          {aiStatus && (
            <div className="hidden items-center gap-1.5 rounded-full border border-white/[0.08] bg-white/[0.03] px-2.5 py-1 text-[11px] text-zinc-300 lg:flex">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  active ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              <span>{active ? 'Models active' : 'Models offline'}</span>
            </div>
          )}

          {user ? (
            <Link href="/dashboard" className="btn-primary !px-3.5 !py-2 !text-xs">
              Dashboard
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          ) : (
            <>
              <Link href="/login" className="text-xs font-medium text-zinc-300 transition hover:text-white">
                Sign in
              </Link>
              <Link href="/register" className="btn-primary !px-3.5 !py-2 !text-xs">
                Get started
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
