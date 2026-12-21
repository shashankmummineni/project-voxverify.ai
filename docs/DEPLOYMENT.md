# VoxVerifyAI 3.0 — Production Deployment Guide

## Architecture (Owner-Controlled)

- **Frontend:** Next.js 15 deployed on **Vercel** (your GitHub & Vercel account)
- **Backend + AI Inference:** FastAPI container deployed on **Railway / Render / Fly.io / AWS ECS** (Docker image in `backend/Dockerfile`, ≥ 4 GB RAM recommended for PyTorch ViT + Wav2Vec2)
- **Database:** Managed **PostgreSQL** (Neon, Supabase, or RDS)
- **Android Companion:** Kotlin/Jetpack Compose project in `android-companion/` built in Android Studio

## Pre-Deployment Checklist

1. Generate a strong `SECRET_KEY` (at least 32 random chars) in your backend host's secret manager.
2. Set `ENVIRONMENT=production`, `DATABASE_URL=postgresql+psycopg://...`, `CORS_ORIGINS=https://your-frontend.vercel.app`, and `FRONTEND_URL=https://your-frontend.vercel.app`.
3. Optionally set `BOOTSTRAP_OWNER_EMAIL` and `BOOTSTRAP_OWNER_PASSWORD` once to create the initial owner account, then remove them after enabling **TOTP MFA** in `/dashboard/privacy`.
4. In Vercel project settings: set **Root Directory** to `frontend` and configure `BACKEND_API_URL=https://your-backend-host.example.com` (and optionally `NEXT_PUBLIC_API_URL`).
5. Never commit `.env` files, API tokens, or private keys.

## Rollback & Backups

- **Git baseline:** `v2.0.0-audit-baseline` tag and `backup/v2.0.0-pre-upgrade` branch preserve the original v2.0.0 codebase.
- **Database backups:** Enable automated daily snapshots on your managed PostgreSQL provider.
- **Health verification:** After deploy, check `GET /api/health`, `GET /api/health/ready`, and `GET /api/status` on the live backend URL.
