"""VoxVerifyAI 3.0 FastAPI Application Entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.ai.audio.detector import VoiceAiDetector
from app.ai.video.detector import VideoAiDetector
from app.api.account import router as account_router
from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.endpoints import router as api_router
from app.api.livecall import router as livecall_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import limiter
from app.db.init_db import ensure_tables, seed_database
from app.db.models import ModelInfo
from app.db.session import SessionLocal

settings = get_settings()
configure_logging("DEBUG" if settings.debug else "INFO")
logger = get_logger(__name__)


def _sync_model_registry(audio_det: VoiceAiDetector, video_det: VideoAiDetector) -> None:
    db = SessionLocal()
    try:
        for rid, det in (("audio-primary", audio_det), ("video-primary", video_det)):
            row = db.get(ModelInfo, rid)
            if row is not None:
                row.model_id = det.model_id
                row.is_loaded = det.is_loaded
                row.is_calibrated = det.is_calibrated
                row.status = "active" if det.is_loaded else "unavailable"
                row.status_detail = "Loaded and ready" if det.is_loaded else (det.load_error[:450] or "Not loaded")
        fusion_row = db.get(ModelInfo, "multimodal-fusion")
        if fusion_row is not None:
            both = audio_det.is_loaded or video_det.is_loaded
            fusion_row.is_loaded = both
            fusion_row.status = "active" if both else "unavailable"
            fusion_row.status_detail = "Reliability-weighted late fusion ready" if both else "Awaiting models"
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_tables()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    auto_load = settings.load_models_on_startup
    audio_det = VoiceAiDetector(auto_load=auto_load)
    video_det = VideoAiDetector(auto_load=auto_load)
    app.state.audio_detector = audio_det
    app.state.video_detector = video_det
    _sync_model_registry(audio_det, video_det)
    logger.info(
        "VoxVerifyAI 3.0 started",
        extra={
            "extra_data": {
                "env": settings.environment,
                "audio_loaded": audio_det.is_loaded,
                "video_loaded": video_det.is_loaded,
            }
        },
    )
    yield


app = FastAPI(
    title="VoxVerifyAI 3.0 API",
    description="AI Deepfake, Digital Identity & LiveCall Security Platform",
    version=settings.app_version,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", settings.csrf_header_name],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), display-capture=(self)"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


app.include_router(api_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(account_router, prefix="/api")
app.include_router(livecall_router, prefix="/api")
app.include_router(admin_router, prefix="/api")


@app.get("/")
def read_root():
    return {
        "service": "VoxVerifyAI",
        "version": settings.app_version,
        "status": "online",
        "docs_url": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=(not settings.is_production))
