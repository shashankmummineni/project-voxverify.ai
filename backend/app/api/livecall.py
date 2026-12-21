"""VoxVerifyAI LiveCall Shield API.

Consent-first real-time monitoring companion supporting:
- Session lifecycle: start, pause, resume, stop, status, history
- Real frame analysis (`POST /api/livecall/{id}/analyze-frame`) using the ViT detector
- Real audio-window analysis (`POST /api/livecall/{id}/analyze-audio`) using Wav2Vec2
- Honest GREEN / YELLOW / RED / GREY risk state machine (never fabricates live scores)
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone
from typing import List, Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_client_ip, get_current_user
from app.core.upload import save_validated_upload
from app.db.models import ConsentRecord, LiveCallSession, User
from app.db.session import get_db
from app.models.schemas import LiveCallStartRequest, LiveCallStateResponse
from app.processing.audio import AudioDecodeError, load_and_preprocess_audio
from app.services.usage import record_usage

router = APIRouter(prefix="/livecall", tags=["LiveCall Shield"])

STANDARD_LIMITATIONS = [
    "Does not access WhatsApp internal call streams or bypass OS/FLAG_SECURE protections.",
    "Detection scores are uncalibrated probabilistic indicators; verify suspicious callers via another trusted channel.",
    "Audio analysis requires user-permitted capture or speakerphone mic signal.",
]


def _compute_risk_state(
    status: str,
    video_score: Optional[float],
    audio_score: Optional[float],
    audio_model_ok: bool,
    video_model_ok: bool,
) -> tuple[str, List[str]]:
    if status != "active":
        return "GREY", ["Monitoring is currently paused or stopped."]
    if not video_model_ok and not audio_model_ok:
        return "GREY", ["Required AI models are unavailable; no analysis is being performed."]
    scores = [s for s in (video_score, audio_score) if s is not None]
    if not scores:
        return "GREY", ["Waiting for usable video or audio sample."]

    indicators: List[str] = []
    high_count = sum(1 for s in scores if s >= 0.65)
    mid_count = sum(1 for s in scores if 0.35 <= s < 0.65)
    max_score = max(scores)

    if video_score is not None:
        indicators.append(f"Latest video manipulation score: {video_score:.2f}")
    if audio_score is not None:
        indicators.append(f"Latest audio synthetic-speech score: {audio_score:.2f}")

    if high_count >= 2 or max_score >= 0.80:
        indicators.append("Strong manipulation indicators detected; verify caller via a separate trusted channel.")
        return "RED", indicators
    if high_count == 1 or mid_count >= 1:
        indicators.append("Some unusual or uncertain signals detected; additional verification recommended.")
        return "YELLOW", indicators

    indicators.append("Available samples have not shown significant manipulation indicators.")
    return "GREEN", indicators


def _serialize_session(s: LiveCallSession, request: Request) -> LiveCallStateResponse:
    audio_det = getattr(request.app.state, "audio_detector", None)
    video_det = getattr(request.app.state, "video_detector", None)
    state, indicators = _compute_risk_state(
        s.status,
        s.latest_video_score,
        s.latest_audio_score,
        bool(audio_det and audio_det.is_loaded),
        bool(video_det and video_det.is_loaded),
    )
    return LiveCallStateResponse(
        id=s.id,
        source_platform=s.source_platform,
        capture_mode=s.capture_mode,
        status=s.status,
        current_risk_state=s.current_risk_state if s.status != "stopped" else "GREY",
        latest_video_score=s.latest_video_score,
        latest_audio_score=s.latest_audio_score,
        latest_lipsync_score=s.latest_lipsync_score,
        frames_evaluated=s.frames_evaluated,
        audio_windows_evaluated=s.audio_windows_evaluated,
        alerts_triggered=s.alerts_triggered,
        started_at=s.started_at.isoformat(),
        last_analysis_at=s.last_analysis_at.isoformat() if s.last_analysis_at else None,
        ended_at=s.ended_at.isoformat() if s.ended_at else None,
        supporting_indicators=indicators,
        limitations=STANDARD_LIMITATIONS,
    )


def _get_owned_session(db: Session, session_id: str, user: User) -> LiveCallSession:
    row = db.scalar(
        select(LiveCallSession).where(
            LiveCallSession.id == session_id,
            LiveCallSession.user_id == user.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="LiveCall Shield session not found.")
    return row


@router.post("/sessions", response_model=LiveCallStateResponse)
def start_session(
    payload: LiveCallStartRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.consent_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Explicit user consent is required before enabling LiveCall Shield monitoring.",
        )

    db.add(
        ConsentRecord(
            user_id=user.id,
            consent_type="livecall_capture",
            policy_version="3.0",
            granted=True,
            ip_address=get_client_ip(request),
        )
    )
    session = LiveCallSession(
        user_id=user.id,
        source_platform=payload.source_platform,
        capture_mode=payload.capture_mode,
        status="active",
        current_risk_state="GREY",
        consent_confirmed=True,
    )
    db.add(session)
    record_usage(db, user.id, "livecall")
    db.commit()
    db.refresh(session)
    return _serialize_session(session, request)


@router.get("/sessions", response_model=list[LiveCallStateResponse])
def list_sessions(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(LiveCallSession)
        .where(LiveCallSession.user_id == user.id)
        .order_by(LiveCallSession.started_at.desc())
        .limit(20)
    ).all()
    return [_serialize_session(r, request) for r in rows]


@router.post("/sessions/{session_id}/pause", response_model=LiveCallStateResponse)
def pause_session(
    session_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = _get_owned_session(db, session_id, user)
    if s.status == "stopped":
        raise HTTPException(status_code=400, detail="Stopped sessions cannot be paused.")
    s.status = "paused"
    s.current_risk_state = "GREY"
    db.commit()
    db.refresh(s)
    return _serialize_session(s, request)


@router.post("/sessions/{session_id}/resume", response_model=LiveCallStateResponse)
def resume_session(
    session_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = _get_owned_session(db, session_id, user)
    if s.status == "stopped":
        raise HTTPException(status_code=400, detail="Stopped sessions cannot be resumed.")
    s.status = "active"
    db.commit()
    db.refresh(s)
    return _serialize_session(s, request)


@router.post("/sessions/{session_id}/stop", response_model=LiveCallStateResponse)
def stop_session(
    session_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = _get_owned_session(db, session_id, user)
    s.status = "stopped"
    s.current_risk_state = "GREY"
    s.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(s)
    return _serialize_session(s, request)


@router.post("/sessions/{session_id}/analyze-frame", response_model=LiveCallStateResponse)
async def analyze_live_frame(
    session_id: str,
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    s = _get_owned_session(db, session_id, user)
    if s.status != "active":
        raise HTTPException(status_code=409, detail="Session is not actively monitoring.")

    video_det = getattr(request.app.state, "video_detector", None)
    audio_det = getattr(request.app.state, "audio_detector", None)
    if not video_det or not video_det.is_loaded:
        s.current_risk_state = "GREY"
        db.commit()
        raise HTTPException(status_code=503, detail="Video AI model is unavailable.")

    temp_dir = tempfile.mkdtemp(prefix="vv_lc_frame_")
    disk_path: Optional[str] = None
    try:
        disk_path, _, _, _ = await save_validated_upload(
            file, temp_dir, kind="image", max_bytes=settings.max_livecall_frame_mb * 1024 * 1024
        )
        frame_bgr = cv2.imread(disk_path)
        if frame_bgr is None:
            raise HTTPException(status_code=400, detail="Could not decode image frame.")

        res = video_det.predict_frame_bgr(frame_bgr)
        if res["is_black_frame"] or res["score"] is None:
            s.notes = res["note"]
            db.commit()
            db.refresh(s)
            resp = _serialize_session(s, request)
            resp.supporting_indicators.insert(0, res["note"])
            return resp

        s.latest_video_score = res["score"]
        s.frames_evaluated += 1
        s.last_analysis_at = datetime.now(timezone.utc)
        risk, _ = _compute_risk_state(
            s.status,
            s.latest_video_score,
            s.latest_audio_score,
            bool(audio_det and audio_det.is_loaded),
            True,
        )
        if risk == "RED" and s.current_risk_state != "RED":
            s.alerts_triggered += 1
        s.current_risk_state = risk
        db.commit()
        db.refresh(s)

        resp = _serialize_session(s, request)
        resp.supporting_indicators.insert(0, res["note"])
        return resp
    finally:
        if disk_path and os.path.exists(disk_path):
            try:
                os.remove(disk_path)
            except OSError:
                pass
        if os.path.exists(temp_dir):
            try:
                os.rmdir(temp_dir)
            except OSError:
                pass


@router.post("/sessions/{session_id}/analyze-audio", response_model=LiveCallStateResponse)
async def analyze_live_audio(
    session_id: str,
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    s = _get_owned_session(db, session_id, user)
    if s.status != "active":
        raise HTTPException(status_code=409, detail="Session is not actively monitoring.")

    audio_det = getattr(request.app.state, "audio_detector", None)
    video_det = getattr(request.app.state, "video_detector", None)
    if not audio_det or not audio_det.is_loaded:
        s.current_risk_state = "GREY"
        db.commit()
        raise HTTPException(status_code=503, detail="Audio AI model is unavailable.")

    temp_dir = tempfile.mkdtemp(prefix="vv_lc_audio_")
    disk_path: Optional[str] = None
    try:
        disk_path, _, _, _ = await save_validated_upload(
            file, temp_dir, kind="audio", max_bytes=settings.max_livecall_audio_mb * 1024 * 1024
        )
        try:
            waveform, _, quality = load_and_preprocess_audio(disk_path, target_sr=16000, max_duration_sec=12.0)
        except AudioDecodeError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        if quality["quality_status"] == "low_signal":
            resp = _serialize_session(s, request)
            resp.supporting_indicators.insert(0, "Captured audio window has insufficient speech energy.")
            return resp

        score = round(audio_det.score_waveform_window(waveform, sample_rate=16000), 4)
        s.latest_audio_score = score
        s.audio_windows_evaluated += 1
        s.last_analysis_at = datetime.now(timezone.utc)
        risk, _ = _compute_risk_state(
            s.status,
            s.latest_video_score,
            s.latest_audio_score,
            True,
            bool(video_det and video_det.is_loaded),
        )
        if risk == "RED" and s.current_risk_state != "RED":
            s.alerts_triggered += 1
        s.current_risk_state = risk
        db.commit()
        db.refresh(s)
        return _serialize_session(s, request)
    finally:
        if disk_path and os.path.exists(disk_path):
            try:
                os.remove(disk_path)
            except OSError:
                pass
        if os.path.exists(temp_dir):
            try:
                os.rmdir(temp_dir)
            except OSError:
                pass
