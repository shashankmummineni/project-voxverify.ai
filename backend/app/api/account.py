"""User profile, privacy preferences, data export, account deletion, and support consent grants."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_client_ip, get_current_user, log_security_event
from app.core.security import hash_password, validate_password_strength, verify_password
from app.db.models import (
    ConsentRecord,
    LiveCallSession,
    SupportAccessGrant,
    User,
    VerificationRecord,
)
from app.db.session import get_db
from app.models.schemas import (
    ChangePasswordRequest,
    SupportGrantRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)

router = APIRouter(prefix="/account", tags=["Account & Privacy"])


def _to_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "user",
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        is_suspended=user.is_suspended,
        mfa_enabled=user.mfa_enabled,
        daily_quota=user.daily_quota,
        retain_reports=user.retain_reports,
        auto_purge_media=user.auto_purge_media,
        created_at=user.created_at.isoformat(),
        last_login_at=user.last_login_at.isoformat() if user.last_login_at else None,
    )


@router.patch("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.retain_reports is not None:
        user.retain_reports = payload.retain_reports
    if payload.auto_purge_media is not None:
        user.auto_purge_media = payload.auto_purge_media
    db.commit()
    db.refresh(user)
    return _to_profile(user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    ok, msg = validate_password_strength(payload.new_password)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    user.password_hash = hash_password(payload.new_password)
    log_security_event(db, "password_changed", request=request, user_id=user.id)
    db.commit()
    return {"status": "password_changed"}


@router.get("/consents")
def list_consents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ConsentRecord)
        .where(ConsentRecord.user_id == user.id)
        .order_by(ConsentRecord.created_at.desc())
    ).all()
    return [
        {
            "id": r.id,
            "consent_type": r.consent_type,
            "policy_version": r.policy_version,
            "granted": r.granted,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/support-grants")
def grant_support_access(
    payload: SupportGrantRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.scalar(
        select(VerificationRecord).where(
            VerificationRecord.id == payload.verification_id,
            VerificationRecord.user_id == user.id,
        )
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Verification record not found.")

    grant = SupportAccessGrant(
        user_id=user.id,
        verification_id=record.id,
        reason=payload.reason.strip(),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=payload.duration_hours),
    )
    db.add(grant)
    log_security_event(
        db,
        "support_access_granted",
        request=request,
        user_id=user.id,
        details={"verification_id": record.id, "duration_hours": payload.duration_hours},
    )
    db.commit()
    return {
        "id": grant.id,
        "verification_id": grant.verification_id,
        "expires_at": grant.expires_at.isoformat(),
    }


@router.get("/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """GDPR-style user data export (metadata only; no raw media is retained)."""
    verifs = db.scalars(
        select(VerificationRecord).where(VerificationRecord.user_id == user.id)
    ).all()
    livecalls = db.scalars(
        select(LiveCallSession).where(LiveCallSession.user_id == user.id)
    ).all()
    consents = db.scalars(
        select(ConsentRecord).where(ConsentRecord.user_id == user.id)
    ).all()
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": _to_profile(user).model_dump(),
        "verifications": [
            {
                "id": v.id,
                "filename": v.sanitized_filename,
                "type": v.verification_type,
                "assessment": v.overall_assessment,
                "score": v.overall_score,
                "created_at": v.created_at.isoformat(),
            }
            for v in verifs
        ],
        "livecall_sessions": [
            {
                "id": s.id,
                "platform": s.source_platform,
                "status": s.status,
                "risk_state": s.current_risk_state,
                "started_at": s.started_at.isoformat(),
                "ended_at": s.ended_at.isoformat() if s.ended_at else None,
            }
            for s in livecalls
        ],
        "consents": [
            {
                "consent_type": c.consent_type,
                "policy_version": c.policy_version,
                "granted": c.granted,
                "created_at": c.created_at.isoformat(),
            }
            for c in consents
        ],
    }


@router.delete("")
def delete_my_account(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if user.role and user.role.name == "owner":
        raise HTTPException(
            status_code=400,
            detail="Platform owner account cannot self-delete without transferring ownership.",
        )
    log_security_event(db, "account_deleted", request=request, user_id=None, details={"deleted_user_id": user.id})
    db.delete(user)
    db.commit()
    response.delete_cookie(key=settings.session_cookie_name, path="/", domain=settings.cookie_domain or None)
    return {"status": "account_deleted"}
