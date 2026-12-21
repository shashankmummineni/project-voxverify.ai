"""Owner / Admin Control Panel API.

Strict privacy rule:
- Admins see operational and account metadata ONLY.
- Never return passwords, session tokens, raw recordings, face crops, or private report contents.
- Access to a single private report requires an active, user-consented `SupportAccessGrant`
  and writes an immutable `AdminAuditLog` entry.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import log_admin_audit, require_admin, require_owner
from app.db.models import (
    AdminAuditLog,
    LiveCallSession,
    ModelInfo,
    Role,
    SecurityEvent,
    SupportAccessGrant,
    User,
    VerificationRecord,
)
from app.db.session import get_db
from app.models.schemas import AdminRoleUpdateRequest, AdminUserActionRequest

router = APIRouter(prefix="/admin", tags=["Admin & Owner Control Panel"])


@router.get("/overview")
def admin_overview(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(days=1)
    month_ago = now - timedelta(days=30)

    total_users = db.scalar(select(func.count(User.id))) or 0
    active_users = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True), User.is_suspended.is_(False))) or 0
    new_reg_24h = db.scalar(select(func.count(User.id)).where(User.created_at >= day_ago)) or 0
    new_reg_30d = db.scalar(select(func.count(User.id)).where(User.created_at >= month_ago)) or 0

    total_verifs = db.scalar(select(func.count(VerificationRecord.id))) or 0
    voice_count = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.verification_type == "voice")) or 0
    video_count = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.verification_type == "video")) or 0
    multimodal_count = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.verification_type == "multimodal")) or 0
    failed_count = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.status != "completed")) or 0
    daily_verifs = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.created_at >= day_ago)) or 0
    monthly_verifs = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.created_at >= month_ago)) or 0

    livecall_total = db.scalar(select(func.count(LiveCallSession.id))) or 0
    livecall_active = db.scalar(select(func.count(LiveCallSession.id)).where(LiveCallSession.status == "active")) or 0

    avg_latency_ms = db.scalar(select(func.avg(VerificationRecord.processing_time_ms))) or 0.0
    total_upload_bytes = db.scalar(select(func.sum(VerificationRecord.file_size_bytes))) or 0

    models = db.scalars(select(ModelInfo)).all()
    errors_24h = db.scalar(
        select(func.count(SecurityEvent.id)).where(
            SecurityEvent.created_at >= day_ago,
            SecurityEvent.severity.in_(["warning", "critical"]),
        )
    ) or 0

    return {
        "users": {
            "total": total_users,
            "active": active_users,
            "new_24h": new_reg_24h,
            "new_30d": new_reg_30d,
        },
        "verifications": {
            "total": total_verifs,
            "voice": voice_count,
            "video": video_count,
            "multimodal": multimodal_count,
            "failed": failed_count,
            "daily": daily_verifs,
            "monthly": monthly_verifs,
            "avg_processing_ms": round(float(avg_latency_ms), 1),
            "bytes_processed_total": int(total_upload_bytes),
        },
        "livecall": {
            "total_sessions": livecall_total,
            "active_sessions": livecall_active,
        },
        "system": {
            "version": settings.app_version,
            "environment": settings.environment,
            "database_healthy": True,
            "security_alerts_24h": errors_24h,
            "models": [
                {
                    "id": m.id,
                    "modality": m.modality,
                    "model_id": m.model_id,
                    "is_loaded": m.is_loaded,
                    "status": m.status,
                    "status_detail": m.status_detail,
                }
                for m in models
            ],
        },
    }


@router.get("/users")
def list_users(
    q: str = Query("", max_length=120),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(User).options(joinedload(User.role))
    count_stmt = select(func.count(User.id))
    if q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(func.lower(User.email).like(like) | func.lower(User.full_name).like(like))
        count_stmt = count_stmt.where(func.lower(User.email).like(like) | func.lower(User.full_name).like(like))

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = []
    for u in rows:
        v_count = db.scalar(select(func.count(VerificationRecord.id)).where(VerificationRecord.user_id == u.id)) or 0
        lc_count = db.scalar(select(func.count(LiveCallSession.id)).where(LiveCallSession.user_id == u.id)) or 0
        items.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role.name if u.role else "user",
                "is_active": u.is_active,
                "is_suspended": u.is_suspended,
                "is_email_verified": u.is_email_verified,
                "mfa_enabled": u.mfa_enabled,
                "daily_quota": u.daily_quota,
                "verification_count": v_count,
                "livecall_count": lc_count,
                "created_at": u.created_at.isoformat(),
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/users/{user_id}/suspend")
def suspend_user(
    user_id: str,
    payload: AdminUserActionRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.role and target.role.name == "owner":
        raise HTTPException(status_code=403, detail="Cannot suspend the platform owner.")
    target.is_suspended = True
    target.suspension_reason = payload.reason.strip()
    log_admin_audit(
        db, admin, "user_suspended", "user", target.id, request=request, details={"reason": payload.reason}
    )
    db.commit()
    return {"status": "suspended", "user_id": target.id}


@router.post("/users/{user_id}/reactivate")
def reactivate_user(
    user_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    target.is_suspended = False
    target.suspension_reason = None
    log_admin_audit(db, admin, "user_reactivated", "user", target.id, request=request)
    db.commit()
    return {"status": "active", "user_id": target.id}


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: AdminRoleUpdateRequest,
    request: Request,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.role and target.role.name == "owner":
        raise HTTPException(status_code=403, detail="Owner role cannot be downgraded here.")
    new_role = db.scalar(select(Role).where(Role.name == payload.role))
    if new_role is None:
        raise HTTPException(status_code=400, detail="Invalid role.")
    old_role = target.role.name if target.role else "unknown"
    target.role_id = new_role.id
    log_admin_audit(
        db,
        owner,
        "user_role_changed",
        "user",
        target.id,
        request=request,
        details={"old_role": old_role, "new_role": payload.role},
    )
    db.commit()
    return {"status": "updated", "user_id": target.id, "role": payload.role}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: str,
    request: Request,
    owner: User = Depends(require_owner),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.role and target.role.name == "owner":
        raise HTTPException(status_code=403, detail="Cannot delete the platform owner.")
    log_admin_audit(db, owner, "user_deleted", "user", user_id, request=request)
    db.delete(target)
    db.commit()
    return {"status": "deleted", "user_id": user_id}


@router.get("/system")
def admin_system_health(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    settings = get_settings()
    models = db.scalars(select(ModelInfo)).all()
    failed_jobs = db.scalars(
        select(VerificationRecord)
        .where(VerificationRecord.status != "completed")
        .order_by(VerificationRecord.created_at.desc())
        .limit(20)
    ).all()

    return {
        "version": settings.app_version,
        "environment": settings.environment,
        "database_dialect": settings.normalized_database_url.split(":")[0],
        "cors_origins": settings.cors_origin_list,
        "max_upload_mb": settings.max_upload_mb,
        "auto_purge_temp_files": settings.auto_purge_temp_files,
        "smtp_configured": settings.smtp_configured,
        "google_oauth_configured": settings.google_oauth_configured,
        "android_companion_status": "source_prototype_ready",
        "models": [
            {
                "id": m.id,
                "modality": m.modality,
                "model_id": m.model_id,
                "license": m.license,
                "is_loaded": m.is_loaded,
                "is_calibrated": m.is_calibrated,
                "status": m.status,
                "status_detail": m.status_detail,
                "updated_at": m.updated_at.isoformat(),
            }
            for m in models
        ],
        "recent_failed_jobs": [
            {
                "id": f.id,
                "verification_type": f.verification_type,
                "status": f.status,
                "error_message": f.error_message,
                "created_at": f.created_at.isoformat(),
            }
            for f in failed_jobs
        ],
    }


@router.get("/analytics")
def admin_analytics(
    days: int = Query(14, ge=1, le=90),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc).date()
    start_date = now - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

    users_rows = db.scalars(select(User.created_at).where(User.created_at >= start_dt)).all()
    verif_rows = db.execute(
        select(VerificationRecord.created_at, VerificationRecord.verification_type).where(
            VerificationRecord.created_at >= start_dt
        )
    ).all()
    lc_rows = db.scalars(select(LiveCallSession.started_at).where(LiveCallSession.started_at >= start_dt)).all()

    buckets: dict[str, dict] = {}
    for i in range(days):
        d = (start_date + timedelta(days=i)).isoformat()
        buckets[d] = {"date": d, "registrations": 0, "voice": 0, "video": 0, "multimodal": 0, "livecall": 0}

    for dt in users_rows:
        key = dt.date().isoformat()
        if key in buckets:
            buckets[key]["registrations"] += 1
    for dt, vtype in verif_rows:
        key = dt.date().isoformat()
        if key in buckets and vtype in ("voice", "video", "multimodal"):
            buckets[key][vtype] += 1
    for dt in lc_rows:
        key = dt.date().isoformat()
        if key in buckets:
            buckets[key]["livecall"] += 1

    return {"series": list(buckets.values()), "days": days}


@router.get("/audit-logs")
def admin_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    audits = db.scalars(select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc()).limit(limit)).all()
    sec_events = db.scalars(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(limit)).all()
    return {
        "admin_audit_logs": [
            {
                "id": a.id,
                "admin_user_id": a.admin_user_id,
                "action": a.action,
                "target_type": a.target_type,
                "target_id": a.target_id,
                "ip_address": a.ip_address,
                "details": a.details,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
        "security_events": [
            {
                "id": e.id,
                "user_id": e.user_id,
                "event_type": e.event_type,
                "severity": e.severity,
                "ip_address": e.ip_address,
                "details": e.details,
                "created_at": e.created_at.isoformat(),
            }
            for e in sec_events
        ],
    }


@router.get("/support-reports/{verification_id}")
def admin_view_consented_report(
    verification_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Privacy wall: requires active, non-expired user-created SupportAccessGrant."""
    now = datetime.now(timezone.utc)
    grant = db.scalar(
        select(SupportAccessGrant).where(
            SupportAccessGrant.verification_id == verification_id,
            SupportAccessGrant.revoked_at.is_(None),
            SupportAccessGrant.expires_at > now,
        )
    )
    if grant is None:
        log_admin_audit(
            db,
            admin,
            "support_report_access_denied",
            "verification",
            verification_id,
            request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=403,
            detail="Privacy wall: user has not granted active support access to this report.",
        )

    rec = db.get(VerificationRecord, verification_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Report not found.")

    log_admin_audit(
        db,
        admin,
        "support_report_accessed",
        "verification",
        verification_id,
        request=request,
        details={"grant_id": grant.id},
    )
    db.commit()
    return {
        "id": rec.id,
        "verification_type": rec.verification_type,
        "overall_assessment": rec.overall_assessment,
        "overall_score": rec.overall_score,
        "modality_status": rec.modality_status,
        "grant_expires_at": grant.expires_at.isoformat(),
        "report_summary": rec.report_json.get("explainability_reasons", []),
    }
