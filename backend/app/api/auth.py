"""Authentication, session management, email verification, password reset, and TOTP MFA."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import (
    get_client_ip,
    get_current_session,
    get_current_user,
    log_security_event,
)
from app.core.logging import get_logger
from app.core.rate_limit import limiter
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    generate_opaque_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    hash_token,
    needs_rehash,
    validate_email_format,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)
from app.db.models import AuthToken, ConsentRecord, Role, User, UserSession
from app.db.session import get_db
from app.models.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    MfaVerifyRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionItemResponse,
    UserProfileResponse,
    VerifyEmailRequest,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(user: User) -> UserProfileResponse:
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


def _issue_session_cookie(
    db: Session,
    response: Response,
    user: User,
    request: Request,
    remember_me: bool = False,
    mfa_verified: bool = False,
) -> tuple[UserSession, str]:
    settings = get_settings()
    raw_token = generate_opaque_token(32)
    ttl_hours = settings.session_remember_hours if remember_me else settings.session_ttl_hours
    expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)

    ses = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        user_agent=request.headers.get("user-agent", "")[:255],
        ip_address=get_client_ip(request),
        expires_at=expires_at,
        mfa_verified=mfa_verified,
    )
    db.add(ses)
    db.flush()

    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=ttl_hours * 3600,
        path="/",
        domain=settings.cookie_domain or None,
    )
    return ses, raw_token


def _create_one_time_token(db: Session, user_id: str, purpose: str, hours: int = 24) -> str:
    raw = generate_opaque_token(32)
    db.add(
        AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=hash_token(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=hours),
        )
    )
    db.flush()
    return raw


@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().rate_limit_auth)
def register(
    request: Request,
    response: Response,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    email = payload.email.strip().lower()
    if not validate_email_format(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    ok, msg = validate_password_strength(payload.password)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    if not payload.accepted_privacy_policy:
        raise HTTPException(status_code=400, detail="You must accept the privacy policy to register.")

    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user_role = db.scalar(select(Role).where(Role.name == "user"))
    if user_role is None:
        raise HTTPException(status_code=500, detail="Default user role not initialized.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=user_role.id,
        daily_quota=settings.default_daily_quota,
        is_active=True,
        is_email_verified=False,
    )
    db.add(user)
    db.flush()

    db.add(
        ConsentRecord(
            user_id=user.id,
            consent_type="privacy_policy",
            policy_version="3.0",
            granted=True,
            ip_address=get_client_ip(request),
        )
    )
    verify_token = _create_one_time_token(db, user.id, "verify_email", hours=48)
    _issue_session_cookie(db, response, user, request, remember_me=False)
    log_security_event(db, "user_registered", request=request, user_id=user.id)
    db.commit()
    db.refresh(user)

    result = {
        "user": _serialize_user(user).model_dump(),
        "email_verification_sent": settings.smtp_configured,
    }
    if not settings.is_production and not settings.smtp_configured:
        # Safe development preview link only when SMTP is not configured outside production
        result["dev_verify_url"] = f"{settings.frontend_url}/verify-email?token={verify_token}"
    return result


@router.post("/login")
@limiter.limit(lambda: get_settings().rate_limit_auth)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    user = db.scalar(
        select(User).options(joinedload(User.role)).where(User.email == email)
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        log_security_event(
            db,
            "login_failed",
            request=request,
            user_id=user.id if user else None,
            severity="warning",
            details={"reason": "invalid_credentials"},
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    if not user.is_active or user.is_suspended:
        log_security_event(
            db,
            "login_blocked_suspended",
            request=request,
            user_id=user.id,
            severity="warning",
        )
        db.commit()
        raise HTTPException(status_code=403, detail="This account is suspended or inactive.")

    mfa_ok = True
    if user.mfa_enabled:
        if not payload.mfa_code:
            return {"mfa_required": True, "message": "Enter your 6-digit authenticator code."}
        if not user.mfa_secret_encrypted:
            raise HTTPException(status_code=500, detail="MFA configuration error.")
        secret = decrypt_secret(user.mfa_secret_encrypted)
        if not verify_totp_code(secret, payload.mfa_code):
            log_security_event(
                db, "mfa_failed", request=request, user_id=user.id, severity="warning"
            )
            db.commit()
            raise HTTPException(status_code=401, detail="Invalid MFA verification code.")
        mfa_ok = True

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    user.last_login_at = datetime.now(timezone.utc)
    _issue_session_cookie(
        db, response, user, request, remember_me=payload.remember_me, mfa_verified=mfa_ok
    )
    log_security_event(db, "login_success", request=request, user_id=user.id)
    db.commit()
    db.refresh(user)
    return {"mfa_required": False, "user": _serialize_user(user).model_dump()}


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    session: Optional[UserSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if session is not None:
        session.is_revoked = True
        log_security_event(db, "logout", request=request, user_id=session.user_id)
        db.commit()
    response.delete_cookie(key=settings.session_cookie_name, path="/", domain=settings.cookie_domain or None)
    return {"status": "signed_out"}


@router.get("/me", response_model=UserProfileResponse)
def me(user: User = Depends(get_current_user)):
    return _serialize_user(user)


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    token_h = hash_token(payload.token)
    tok = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == token_h,
            AuthToken.purpose == "verify_email",
            AuthToken.used_at.is_(None),
        )
    )
    if tok is None:
        raise HTTPException(status_code=400, detail="Invalid or already used verification token.")
    exp = tok.expires_at if tok.expires_at.tzinfo else tok.expires_at.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Verification token has expired.")

    user = db.get(User, tok.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_email_verified = True
    tok.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "verified"}


@router.post("/forgot-password")
@limiter.limit(lambda: get_settings().rate_limit_auth)
def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    settings = get_settings()
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    resp: dict = {
        "message": "If an account exists for that email, password reset instructions have been issued."
    }
    if user is not None:
        raw_tok = _create_one_time_token(db, user.id, "reset_password", hours=2)
        log_security_event(db, "password_reset_requested", request=request, user_id=user.id)
        db.commit()
        if not settings.is_production and not settings.smtp_configured:
            resp["dev_reset_url"] = f"{settings.frontend_url}/reset-password?token={raw_tok}"
    return resp


@router.post("/reset-password")
@limiter.limit(lambda: get_settings().rate_limit_auth)
def reset_password(
    request: Request,
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    ok, msg = validate_password_strength(payload.new_password)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    token_h = hash_token(payload.token)
    tok = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == token_h,
            AuthToken.purpose == "reset_password",
            AuthToken.used_at.is_(None),
        )
    )
    if tok is None:
        raise HTTPException(status_code=400, detail="Invalid or already used reset token.")
    exp = tok.expires_at if tok.expires_at.tzinfo else tok.expires_at.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Password reset token has expired.")

    user = db.get(User, tok.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    tok.used_at = datetime.now(timezone.utc)
    # Revoke all active sessions on password reset
    for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.is_revoked.is_(False))).all():
        s.is_revoked = True
    log_security_event(db, "password_reset_completed", request=request, user_id=user.id)
    db.commit()
    return {"status": "password_updated"}


@router.get("/sessions", response_model=list[SessionItemResponse])
def list_sessions(
    current_session: UserSession = Depends(get_current_session),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.is_revoked.is_(False))
        .order_by(UserSession.created_at.desc())
    ).all()
    return [
        SessionItemResponse(
            id=r.id,
            user_agent=r.user_agent,
            ip_address=r.ip_address,
            created_at=r.created_at.isoformat(),
            last_seen_at=r.last_seen_at.isoformat(),
            expires_at=r.expires_at.isoformat(),
            is_current=(current_session is not None and r.id == current_session.id),
        )
        for r in rows
    ]


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    row.is_revoked = True
    db.commit()
    return {"status": "revoked", "id": session_id}


@router.post("/mfa/setup")
def mfa_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    import qrcode

    secret = generate_totp_secret()
    uri = get_totp_uri(secret, user.email)
    user.mfa_secret_encrypted = encrypt_secret(secret)
    db.commit()

    img = qrcode.make(uri)
    buf = BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    return {"provisioning_uri": uri, "qr_code_b64": qr_b64, "manual_key": secret}


@router.post("/mfa/enable")
def mfa_enable(
    payload: MfaVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not user.mfa_secret_encrypted:
        raise HTTPException(status_code=400, detail="Run MFA setup first.")
    secret = decrypt_secret(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authenticator code.")
    user.mfa_enabled = True
    log_security_event(db, "mfa_enabled", request=request, user_id=user.id)
    db.commit()
    return {"status": "mfa_enabled"}


@router.post("/mfa/disable")
def mfa_disable(
    payload: MfaVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not user.mfa_enabled or not user.mfa_secret_encrypted:
        return {"status": "mfa_already_disabled"}
    secret = decrypt_secret(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authenticator code.")
    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    log_security_event(db, "mfa_disabled", request=request, user_id=user.id, severity="warning")
    db.commit()
    return {"status": "mfa_disabled"}


@router.get("/providers")
def auth_providers():
    settings = get_settings()
    return {
        "password": True,
        "google_oauth": settings.google_oauth_configured,
        "smtp_configured": settings.smtp_configured,
    }
