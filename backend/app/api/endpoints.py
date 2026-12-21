"""Core verification, dashboard, history, model status, and health API endpoints.

All fabricated fallbacks and client-controlled demo overrides are removed.
Every result comes from genuine pretrained PyTorch inference or returns an honest
HTTP error (503 when model unavailable, 400/413 on invalid or oversized uploads).
"""

from __future__ import annotations

import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import torch
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.ai.audio.detector import ModelUnavailableError
from app.ai.multimodal.fusion import FuseMultimodalResults
from app.ai.video.detector import VideoModelUnavailableError
from app.core.config import get_settings
from app.core.deps import get_current_user, log_security_event
from app.core.logging import get_logger
from app.core.rate_limit import limiter
from app.core.upload import save_validated_upload
from app.db.models import LiveCallSession, User, VerificationRecord
from app.db.session import get_db
from app.models.schemas import (
    AiStatusResponse,
    DashboardOverviewResponse,
    HistoryItemResponse,
    ModelStatusDetail,
    PaginatedHistoryResponse,
    VerificationResultResponse,
)
from app.processing.audio import AudioDecodeError, extract_audio_from_video
from app.processing.video import VideoDecodeError
from app.services.usage import enforce_daily_quota, get_or_create_daily_stat, get_today_usage_count, record_usage

logger = get_logger(__name__)
router = APIRouter()


def _cleanup_temp(paths: List[Optional[str]], temp_dir: str) -> None:
    for p in paths:
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass
    if os.path.exists(temp_dir):
        try:
            os.rmdir(temp_dir)
        except OSError:
            pass


def _strip_thumbnails_for_db(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Privacy-by-design: never persist raw face-crop base64 thumbnails in PostgreSQL."""
    cleaned: List[Dict[str, Any]] = []
    for item in items:
        copy = {k: v for k, v in item.items() if k != "face_crop_b64"}
        cleaned.append(copy)
    return cleaned


def _build_history_item(r: VerificationRecord) -> HistoryItemResponse:
    return HistoryItemResponse(
        id=r.id,
        filename=r.sanitized_filename,
        verification_type=r.verification_type,
        status=r.status,
        overall_assessment=r.overall_assessment,
        overall_score=r.overall_score,
        modality_status=r.modality_status,
        duration_sec=r.duration_sec,
        created_at=r.created_at.isoformat(),
    )


def _record_to_result_response(r: VerificationRecord) -> VerificationResultResponse:
    data = r.report_json or {}
    return VerificationResultResponse(
        id=r.id,
        verification_type=r.verification_type,
        status=r.status,
        overall_assessment=r.overall_assessment,
        overall_score=r.overall_score,
        audio_score=r.audio_score,
        video_score=r.video_score,
        lip_sync_score=r.lip_sync_score,
        confidence_is_calibrated=r.confidence_is_calibrated,
        face_detected=r.face_detected,
        duration_sec=r.duration_sec,
        frames_analyzed=r.frames_analyzed,
        segments_analyzed=r.segments_analyzed,
        processing_time_ms=r.processing_time_ms,
        modality_status=r.modality_status,
        audio_model_used=r.audio_model_used,
        video_model_used=r.video_model_used,
        fusion_explanation=r.fusion_explanation,
        file_name=r.sanitized_filename,
        file_type=r.media_mime_type,
        file_size_bytes=r.file_size_bytes,
        signal_quality=data.get("signal_quality"),
        lip_sync=data.get("lip_sync"),
        explainability_reasons=data.get("explainability_reasons", []),
        timeline=data.get("timeline", []),
        audio_timeline=data.get("audio_timeline", []),
        suspicious_segments=data.get("suspicious_segments", []),
        created_at=r.created_at.isoformat(),
        is_demo=r.is_demo,
    )


@router.get("/health")
def health_check():
    settings = get_settings()
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@router.get("/health/ready")
def readiness_check(request: Request, db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    audio_det = getattr(request.app.state, "audio_detector", None)
    video_det = getattr(request.app.state, "video_detector", None)
    audio_ok = bool(audio_det and audio_det.is_loaded)
    video_ok = bool(video_det and video_det.is_loaded)
    return {
        "status": "ready" if db_ok else "degraded",
        "database": db_ok,
        "audio_model_loaded": audio_ok,
        "video_model_loaded": video_ok,
    }


@router.get("/status", response_model=AiStatusResponse)
def get_ai_status(request: Request):
    settings = get_settings()
    audio_det = getattr(request.app.state, "audio_detector", None)
    video_det = getattr(request.app.state, "video_detector", None)
    audio_ok = bool(audio_det and audio_det.is_loaded)
    video_ok = bool(video_det and video_det.is_loaded)
    hw = "CUDA GPU" if torch.cuda.is_available() else "CPU PyTorch"

    models = [
        ModelStatusDetail(
            model_id=audio_det.model_id if audio_det else settings.audio_model_id,
            modality="audio",
            is_loaded=audio_ok,
            is_calibrated=False,
            status="active" if audio_ok else "unavailable",
            load_error=(audio_det.load_error if audio_det else "Not initialized"),
            device=(audio_det.device if audio_det else "cpu"),
        ),
        ModelStatusDetail(
            model_id=video_det.model_id if video_det else settings.video_model_id,
            modality="video",
            is_loaded=video_ok,
            is_calibrated=False,
            status="active" if video_ok else "unavailable",
            load_error=(video_det.load_error if video_det else "Not initialized"),
            device=(video_det.device if video_det else "cpu"),
            warning=(video_det.processor_warning if video_det else ""),
        ),
    ]
    return AiStatusResponse(
        real_ai_active=(audio_ok or video_ok),
        demo_mode=False,
        audio_model=audio_det.model_id if audio_ok else "Unavailable",
        video_model=video_det.model_id if video_ok else "Unavailable",
        hardware=hw,
        audio_model_status="ACTIVE" if audio_ok else "UNAVAILABLE",
        video_model_status="ACTIVE" if video_ok else "UNAVAILABLE",
        models=models,
    )


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
def dashboard_overview(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    audio_det = getattr(request.app.state, "audio_detector", None)
    video_det = getattr(request.app.state, "video_detector", None)

    total = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.user_id == user.id)) or 0
    voice_c = db.scalar(
        select(func.count(VerificationRecord.id)).where(
            VerificationRecord.user_id == user.id, VerificationRecord.verification_type == "voice"
        )
    ) or 0
    video_c = db.scalar(
        select(func.count(VerificationRecord.id)).where(
            VerificationRecord.user_id == user.id, VerificationRecord.verification_type == "video"
        )
    ) or 0
    mm_c = db.scalar(
        select(func.count(VerificationRecord.id)).where(
            VerificationRecord.user_id == user.id, VerificationRecord.verification_type == "multimodal"
        )
    ) or 0
    lc_c = db.scalar(select(func.count(LiveCallSession.id)).where(LiveCallSession.user_id == user.id)) or 0

    auth_c = db.scalar(
        select(func.count(VerificationRecord.id)).where(
            VerificationRecord.user_id == user.id, VerificationRecord.overall_assessment == "Likely authentic"
        )
    ) or 0
    susp_c = db.scalar(
        select(func.count(VerificationRecord.id)).where(
            VerificationRecord.user_id == user.id, VerificationRecord.overall_assessment == "Potentially manipulated"
        )
    ) or 0
    inconc_c = db.scalar(
        select(func.count(VerificationRecord.id)).where(
            VerificationRecord.user_id == user.id, VerificationRecord.overall_assessment == "Inconclusive"
        )
    ) or 0

    stat = get_or_create_daily_stat(db, user.id)
    used_today = get_today_usage_count(stat)
    db.commit()

    recent_rows = db.scalars(
        select(VerificationRecord)
        .where(VerificationRecord.user_id == user.id)
        .order_by(VerificationRecord.created_at.desc())
        .limit(6)
    ).all()

    start_date = datetime.now(timezone.utc).date() - timedelta(days=6)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    recent_7d = db.execute(
        select(VerificationRecord.created_at, VerificationRecord.verification_type).where(
            VerificationRecord.user_id == user.id,
            VerificationRecord.created_at >= start_dt,
        )
    ).all()
    buckets: Dict[str, Dict[str, Any]] = {
        (start_date + timedelta(days=i)).isoformat(): {
            "date": (start_date + timedelta(days=i)).isoformat(),
            "voice": 0,
            "video": 0,
            "multimodal": 0,
        }
        for i in range(7)
    }
    for dt, vtype in recent_7d:
        k = dt.date().isoformat()
        if k in buckets and vtype in ("voice", "video", "multimodal"):
            buckets[k][vtype] += 1

    return DashboardOverviewResponse(
        total_verifications=total,
        voice_count=voice_c,
        video_count=video_c,
        multimodal_count=mm_c,
        livecall_sessions_count=lc_c,
        authentic_count=auth_c,
        suspicious_count=susp_c,
        inconclusive_count=inconc_c,
        daily_usage_used=used_today,
        daily_quota=user.daily_quota,
        recent_activity=[_build_history_item(r) for r in recent_rows],
        daily_trend=list(buckets.values()),
        models_available={
            "audio": bool(audio_det and audio_det.is_loaded),
            "video": bool(video_det and video_det.is_loaded),
        },
    )


@router.post("/verify/voice", response_model=VerificationResultResponse)
@limiter.limit(lambda: get_settings().rate_limit_verify)
async def verify_voice(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    audio_det = getattr(request.app.state, "audio_detector", None)
    if not audio_det or not audio_det.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Voice AI model is currently unavailable. Please check model status.",
        )

    enforce_daily_quota(db, user)
    temp_dir = tempfile.mkdtemp(prefix="vv_voice_")
    disk_path: Optional[str] = None
    t0 = time.perf_counter()

    try:
        disk_path, display_name, mime, size_bytes = await save_validated_upload(
            file, temp_dir, kind="audio", max_bytes=settings.max_upload_bytes
        )
        try:
            res_data = audio_det.predict_audio(disk_path)
        except ModelUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc))
        except AudioDecodeError as exc:
            record_usage(db, user.id, "voice", failed=True)
            db.commit()
            raise HTTPException(status_code=400, detail=str(exc))

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        report_payload = {
            "signal_quality": res_data["signal_quality"],
            "explainability_reasons": res_data["explainability_reasons"],
            "timeline": res_data["timeline"],
            "audio_timeline": res_data["timeline"],
            "suspicious_segments": res_data["suspicious_segments"],
        }

        rec = VerificationRecord(
            user_id=user.id,
            sanitized_filename=display_name,
            media_mime_type=mime,
            file_size_bytes=size_bytes,
            verification_type="voice",
            status="completed",
            overall_assessment=res_data["overall_assessment"],
            overall_score=res_data["overall_score"],
            audio_score=res_data["overall_score"],
            confidence_is_calibrated=False,
            face_detected=False,
            duration_sec=res_data["duration_sec"],
            frames_analyzed=0,
            segments_analyzed=res_data["segments_analyzed"],
            processing_time_ms=elapsed_ms,
            modality_status="Audio analysis available",
            audio_model_used=res_data["model_id"],
            fusion_explanation="Single-modality acoustic deepfake analysis via pretrained Wav2Vec2 classifier.",
            report_json=report_payload,
        )
        if user.retain_reports:
            db.add(rec)
        record_usage(db, user.id, "voice")
        db.commit()
        if user.retain_reports:
            db.refresh(rec)

        return VerificationResultResponse(
            id=rec.id or "ephemeral",
            verification_type="voice",
            overall_assessment=res_data["overall_assessment"],
            overall_score=res_data["overall_score"],
            audio_score=res_data["overall_score"],
            confidence_is_calibrated=False,
            duration_sec=res_data["duration_sec"],
            segments_analyzed=res_data["segments_analyzed"],
            processing_time_ms=elapsed_ms,
            modality_status="Audio analysis available",
            audio_model_used=res_data["model_id"],
            fusion_explanation=rec.fusion_explanation,
            file_name=display_name,
            file_type=mime,
            file_size_bytes=size_bytes,
            signal_quality=res_data["signal_quality"],
            explainability_reasons=res_data["explainability_reasons"],
            timeline=res_data["timeline"],
            audio_timeline=res_data["timeline"],
            suspicious_segments=res_data["suspicious_segments"],
            created_at=(rec.created_at or datetime.now(timezone.utc)).isoformat(),
            is_demo=False,
        )
    finally:
        if settings.auto_purge_temp_files:
            _cleanup_temp([disk_path], temp_dir)


@router.post("/verify/video", response_model=VerificationResultResponse)
@limiter.limit(lambda: get_settings().rate_limit_verify)
async def verify_video(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    video_det = getattr(request.app.state, "video_detector", None)
    if not video_det or not video_det.is_loaded:
        raise HTTPException(
            status_code=503,
            detail="Video AI model is currently unavailable. Please check model status.",
        )

    enforce_daily_quota(db, user)
    temp_dir = tempfile.mkdtemp(prefix="vv_video_")
    disk_path: Optional[str] = None
    t0 = time.perf_counter()

    try:
        disk_path, display_name, mime, size_bytes = await save_validated_upload(
            file, temp_dir, kind="video", max_bytes=settings.max_upload_bytes
        )
        try:
            res_data = video_det.predict_video(disk_path)
        except VideoModelUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc))
        except VideoDecodeError as exc:
            record_usage(db, user.id, "video", failed=True)
            db.commit()
            raise HTTPException(status_code=400, detail=str(exc))

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        report_payload_db = {
            "explainability_reasons": res_data["explainability_reasons"],
            "timeline": _strip_thumbnails_for_db(res_data["timeline"]),
            "suspicious_segments": _strip_thumbnails_for_db(res_data["suspicious_segments"]),
        }

        rec = VerificationRecord(
            user_id=user.id,
            sanitized_filename=display_name,
            media_mime_type=mime,
            file_size_bytes=size_bytes,
            verification_type="video",
            status="completed",
            overall_assessment=res_data["overall_assessment"],
            overall_score=res_data["overall_score"],
            video_score=res_data["overall_score"],
            confidence_is_calibrated=False,
            face_detected=res_data["face_detected"],
            duration_sec=res_data["duration_sec"],
            frames_analyzed=res_data["frames_analyzed"],
            processing_time_ms=elapsed_ms,
            modality_status="Video analysis available",
            video_model_used=res_data["model_id"],
            fusion_explanation="Single-modality facial manipulation analysis via pretrained ViT classifier.",
            report_json=report_payload_db,
        )
        if user.retain_reports:
            db.add(rec)
        record_usage(db, user.id, "video")
        db.commit()
        if user.retain_reports:
            db.refresh(rec)

        return VerificationResultResponse(
            id=rec.id or "ephemeral",
            verification_type="video",
            overall_assessment=res_data["overall_assessment"],
            overall_score=res_data["overall_score"],
            video_score=res_data["overall_score"],
            confidence_is_calibrated=False,
            face_detected=res_data["face_detected"],
            duration_sec=res_data["duration_sec"],
            frames_analyzed=res_data["frames_analyzed"],
            processing_time_ms=elapsed_ms,
            modality_status="Video analysis available",
            video_model_used=res_data["model_id"],
            fusion_explanation=rec.fusion_explanation,
            file_name=display_name,
            file_type=mime,
            file_size_bytes=size_bytes,
            explainability_reasons=res_data["explainability_reasons"],
            timeline=res_data["timeline"],
            suspicious_segments=res_data["suspicious_segments"],
            created_at=(rec.created_at or datetime.now(timezone.utc)).isoformat(),
            is_demo=False,
        )
    finally:
        if settings.auto_purge_temp_files:
            _cleanup_temp([disk_path], temp_dir)


@router.post("/verify/multimodal", response_model=VerificationResultResponse)
@limiter.limit(lambda: get_settings().rate_limit_verify)
async def verify_multimodal(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    video_det = getattr(request.app.state, "video_detector", None)
    audio_det = getattr(request.app.state, "audio_detector", None)
    if (not video_det or not video_det.is_loaded) and (not audio_det or not audio_det.is_loaded):
        raise HTTPException(
            status_code=503,
            detail="Both Voice and Video AI models are currently unavailable.",
        )

    enforce_daily_quota(db, user)
    temp_dir = tempfile.mkdtemp(prefix="vv_mm_")
    disk_path: Optional[str] = None
    wav_path = os.path.join(temp_dir, "extracted_audio.wav")
    t0 = time.perf_counter()

    try:
        disk_path, display_name, mime, size_bytes = await save_validated_upload(
            file, temp_dir, kind="video", max_bytes=settings.max_upload_bytes
        )

        v_res = None
        if video_det and video_det.is_loaded:
            try:
                v_res = video_det.predict_video(disk_path)
            except VideoDecodeError as exc:
                logger.warning("Video stream decode failed in multimodal run: %s", exc)

        a_res = None
        if audio_det and audio_det.is_loaded:
            has_audio = extract_audio_from_video(disk_path, wav_path, target_sr=16000)
            if has_audio:
                try:
                    a_res = audio_det.predict_audio(wav_path)
                except AudioDecodeError as exc:
                    logger.warning("Audio stream decode failed in multimodal run: %s", exc)

        if v_res is None and a_res is None:
            record_usage(db, user.id, "multimodal", failed=True)
            db.commit()
            raise HTTPException(status_code=400, detail="Could not extract a readable video or audio stream.")

        fused = FuseMultimodalResults(video_res=v_res, audio_res=a_res)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        report_payload_db = {
            "signal_quality": (a_res or {}).get("signal_quality"),
            "lip_sync": fused.get("lip_sync"),
            "explainability_reasons": fused["explainability_reasons"],
            "timeline": _strip_thumbnails_for_db(fused["timeline"]),
            "audio_timeline": fused.get("audio_timeline", []),
            "suspicious_segments": _strip_thumbnails_for_db(fused["suspicious_segments"]),
        }

        rec = VerificationRecord(
            user_id=user.id,
            sanitized_filename=display_name,
            media_mime_type=mime,
            file_size_bytes=size_bytes,
            verification_type="multimodal",
            status="completed",
            overall_assessment=fused["overall_assessment"],
            overall_score=fused["overall_score"],
            audio_score=fused["audio_score"],
            video_score=fused["video_score"],
            lip_sync_score=fused["lip_sync_score"],
            confidence_is_calibrated=False,
            face_detected=fused["face_detected"],
            duration_sec=fused["duration_sec"],
            frames_analyzed=fused["frames_analyzed"],
            segments_analyzed=fused["segments_analyzed"],
            processing_time_ms=elapsed_ms,
            modality_status=fused["modality_status"],
            audio_model_used=audio_det.model_id if a_res else None,
            video_model_used=video_det.model_id if v_res else None,
            fusion_explanation=fused["fusion_explanation"],
            report_json=report_payload_db,
        )
        if user.retain_reports:
            db.add(rec)
        record_usage(db, user.id, "multimodal")
        db.commit()
        if user.retain_reports:
            db.refresh(rec)

        return VerificationResultResponse(
            id=rec.id or "ephemeral",
            verification_type="multimodal",
            overall_assessment=fused["overall_assessment"],
            overall_score=fused["overall_score"],
            audio_score=fused["audio_score"],
            video_score=fused["video_score"],
            lip_sync_score=fused["lip_sync_score"],
            confidence_is_calibrated=False,
            face_detected=fused["face_detected"],
            duration_sec=fused["duration_sec"],
            frames_analyzed=fused["frames_analyzed"],
            segments_analyzed=fused["segments_analyzed"],
            processing_time_ms=elapsed_ms,
            modality_status=fused["modality_status"],
            audio_model_used=rec.audio_model_used,
            video_model_used=rec.video_model_used,
            fusion_explanation=fused["fusion_explanation"],
            file_name=display_name,
            file_type=mime,
            file_size_bytes=size_bytes,
            signal_quality=(a_res or {}).get("signal_quality"),
            lip_sync=fused.get("lip_sync"),
            explainability_reasons=fused["explainability_reasons"],
            timeline=fused["timeline"],
            audio_timeline=fused.get("audio_timeline", []),
            suspicious_segments=fused["suspicious_segments"],
            created_at=(rec.created_at or datetime.now(timezone.utc)).isoformat(),
            is_demo=False,
        )
    finally:
        if settings.auto_purge_temp_files:
            _cleanup_temp([disk_path, wav_path], temp_dir)


@router.get("/history", response_model=PaginatedHistoryResponse)
def get_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    verification_type: Optional[str] = Query(None, pattern="^(voice|video|multimodal)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(VerificationRecord).where(VerificationRecord.user_id == user.id)
    count_stmt = select(func.count(VerificationRecord.id)).where(VerificationRecord.user_id == user.id)
    if verification_type:
        stmt = stmt.where(VerificationRecord.verification_type == verification_type)
        count_stmt = count_stmt.where(VerificationRecord.verification_type == verification_type)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(VerificationRecord.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedHistoryResponse(
        items=[_build_history_item(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/reports/{report_id}", response_model=VerificationResultResponse)
def get_report_detail(
    report_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.scalar(
        select(VerificationRecord).where(
            VerificationRecord.id == report_id,
            VerificationRecord.user_id == user.id,
        )
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="Verification report not found.")
    return _record_to_result_response(rec)


@router.delete("/history/{item_id}")
def delete_history_item(
    item_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.scalar(
        select(VerificationRecord).where(
            VerificationRecord.id == item_id,
            VerificationRecord.user_id == user.id,
        )
    )
    if rec is None:
        raise HTTPException(status_code=404, detail="History item not found.")
    db.delete(rec)
    log_security_event(db, "report_deleted", request=request, user_id=user.id, details={"id": item_id})
    db.commit()
    return {"status": "deleted", "id": item_id}


@router.delete("/history")
def clear_my_history(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(VerificationRecord).where(VerificationRecord.user_id == user.id)
    ).all()
    count = len(rows)
    for r in rows:
        db.delete(r)
    log_security_event(db, "history_cleared", request=request, user_id=user.id, details={"count": count})
    db.commit()
    return {"status": "cleared", "deleted_count": count}
