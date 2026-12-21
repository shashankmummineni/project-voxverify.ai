'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  LayoutDashboard,
  Mic,
  Film,
  Layers,
  Shield,
  History,
  User,
  Settings,
  Lock,
  ShieldAlert,
  LogOut,
  Menu,
  X,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

const USER_NAV: NavItem[] = [
  { label: 'Overview', href: '/dashboard', icon: LayoutDashboard },
  { label: 'Voice Verify', href: '/dashboard/voice', icon: Mic },
  { label: 'Video Verify', href: '/dashboard/video', icon: Film },
  { label: 'Multimodal', href: '/dashboard/multimodal', icon: Layers },
  { label: 'LiveCall Shield', href: '/dashboard/livecall', icon: Shield, badge: 'NEW' },
  { label: 'History', href: '/dashboard/history', icon: History },
  { label: 'Profile', href: '/dashboard/profile', icon: User },
  { label: 'Settings', href: '/dashboard/settings', icon: Settings },
  { label: 'Privacy & Security', href: '/dashboard/privacy', icon: Lock },
];

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const { user, loading, aiStatus, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#07080a]">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-blue-500 border-t-transparent" />
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#07080a] p-6 text-center">
        <div className="surface-card max-w-md space-y-4 p-8">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-blue-500/10 text-blue-400">
            <Lock className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold text-white">Sign in required</h1>
          <p className="text-sm text-zinc-400">
            Access your verification workspace, history, and LiveCall Shield securely with your VoxVerifyAI account.
          </p>
          <div className="flex gap-3 pt-2">
            <Link href="/login" className="btn-primary flex-1">
              Sign in
            </Link>
            <Link href="/register" className="btn-secondary flex-1">
              Create account
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const isAdmin = user.role === 'admin' || user.role === 'owner';

  const handleLogout = async () => {
    await logout();
    router.push('/');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center gap-2.5 border-b border-white/[0.06] px-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 text-white">
          <ShieldCheck className="h-4 w-4" />
        </div>
        <Link href="/" className="text-sm font-semibold tracking-tight text-white">
          VoxVerify<span className="text-zinc-400">AI</span>
        </Link>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {USER_NAV.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center justify-between rounded-xl px-3 py-2 text-sm font-medium transition ${
                active
                  ? 'bg-white/[0.08] text-white'
                  : 'text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon className={`h-4 w-4 ${active ? 'text-blue-400' : 'text-zinc-500'}`} />
                {item.label}
              </span>
              {item.badge && (
                <span className="rounded-full bg-violet-500/15 px-2 py-0.5 text-[10px] font-semibold text-violet-300">
                  {item.badge}
                </span>
              )}
            </Link>
          );
        })}

        {isAdmin && (
          <div className="pt-4">
            <p className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
              Administration
            </p>
            <Link
              href="/admin"
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
                pathname.startsWith('/admin')
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100'
              }`}
            >
              <ShieldAlert className="h-4 w-4" />
              Admin Console
            </Link>
          </div>
        )}
      </nav>

      {/* Honest AI Status Widget */}
      <div className="border-t border-white/[0.06] p-3">
        <div className="surface-panel space-y-2 p-3 text-[11px]">
          <div className="flex items-center justify-between font-medium">
            <span className="text-zinc-400">AI Models</span>
            <span
              className={`inline-flex items-center gap-1 ${
                aiStatus?.real_ai_active ? 'text-emerald-400' : 'text-amber-400'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  aiStatus?.real_ai_active ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              {aiStatus?.real_ai_active ? 'Active' : 'Offline'}
            </span>
          </div>
          <div className="flex items-center justify-between text-zinc-500">
            <span>Voice</span>
            <span className={aiStatus?.audio_model_status === 'ACTIVE' ? 'text-emerald-400' : 'text-amber-400'}>
              {aiStatus?.audio_model_status || 'CHECK'}
            </span>
          </div>
          <div className="flex items-center justify-between text-zinc-500">
            <span>Video</span>
            <span className={aiStatus?.video_model_status === 'ACTIVE' ? 'text-emerald-400' : 'text-amber-400'}>
              {aiStatus?.video_model_status || 'CHECK'}
            </span>
          </div>
        </div>

        <div className="mt-3 flex items-center justify-between px-1">
          <div className="min-w-0">
            <p className="truncate text-xs font-medium text-white">{user.full_name}</p>
            <p className="truncate text-[11px] text-zinc-500">{user.email}</p>
          </div>
          <button
            onClick={handleLogout}
            className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/[0.06] hover:text-rose-400"
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#07080a]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-white/[0.06] bg-[#0a0c11] lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-64 bg-[#0a0c11] border-r border-white/[0.08]">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1 text-zinc-400 hover:text-white"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-white/[0.06] bg-[#07080a]/80 px-4 backdrop-blur-xl lg:hidden">
          <button
            onClick={() => setMobileOpen(true)}
            className="rounded-lg p-1.5 text-zinc-300 hover:bg-white/[0.06]"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-semibold text-white">VoxVerifyAI 3.0</span>
          <div className="w-8" />
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
