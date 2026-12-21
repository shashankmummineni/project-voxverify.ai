'use client';

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch, ApiError } from '@/lib/api';
import type { AiStatusResponse, UserProfile } from '@/lib/types';

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  aiStatus: AiStatusResponse | null;
  refreshUser: () => Promise<void>;
  refreshStatus: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  aiStatus: null,
  refreshUser: async () => {},
  refreshStatus: async () => {},
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [aiStatus, setAiStatus] = useState<AiStatusResponse | null>(null);

  const refreshUser = useCallback(async () => {
    try {
      const profile = await apiFetch<UserProfile>('/api/auth/me');
      setUser(profile);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setUser(null);
      } else {
        setUser(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshStatus = useCallback(async () => {
    try {
      const st = await apiFetch<AiStatusResponse>('/api/status');
      setAiStatus(st);
    } catch {
      // Honestly mark status unavailable when backend is unreachable — NEVER fake active
      setAiStatus({
        real_ai_active: false,
        demo_mode: false,
        audio_model: 'Unavailable',
        video_model: 'Unavailable',
        hardware: 'Backend unreachable',
        audio_model_status: 'UNAVAILABLE',
        video_model_status: 'UNAVAILABLE',
        models: [],
      });
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch('/api/auth/logout', { method: 'POST' });
    } catch {
      // ignore
    } finally {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    refreshUser();
    refreshStatus();
  }, [refreshUser, refreshStatus]);

  return (
    <AuthContext.Provider value={{ user, loading, aiStatus, refreshUser, refreshStatus, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
