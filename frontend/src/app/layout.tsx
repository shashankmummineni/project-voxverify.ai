import './globals.css';
import React from 'react';
import { AuthProvider } from '@/context/AuthContext';

export const metadata = {
  title: 'VoxVerifyAI 3.0 — AI Deepfake, Digital Identity & LiveCall Security',
  description:
    'Privacy-first multimodal deepfake verification platform powered by real PyTorch audio and vision models, explainable reports, and LiveCall Shield.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="font-sans bg-[#07080a] text-zinc-100 antialiased selection:bg-blue-500/30 selection:text-white">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
