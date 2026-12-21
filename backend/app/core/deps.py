"""FastAPI dependencies for authentication, RBAC, and audit helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.security import hash_token
from app.db.models import AdminAuditLog, SecurityEvent, User, UserSession
from app.db.session import get_db


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def get_session_token_from_request(request: Request) -> Optional[str]:
    settings = get_settings()
    cookie_token = request.cookies.get(settings.session_cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[UserSession]:
    raw_token = get_session_token_from_request(request)
    if not raw_token:
        return None
    token_hash = hash_token(raw_token)
    session = db.scalar(
        select(UserSession)
        .options(joinedload(UserSession.user).joinedload(User.role))
        .where(UserSession.token_hash == token_hash, UserSession.is_revoked.is_(False))
    )
    if session is None:
        return None
    now = datetime.now(timezone.utc)
    expires = session.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        return None
    return session


def get_current_user(
    session: Optional[UserSession] = Depends(get_current_session),
) -> User:
    if session is None or session.user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    user = session.user
    if not user.is_active or user.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or inactive.",
        )
    return user


def get_optional_user(
    session: Optional[UserSession] = Depends(get_current_session),
) -> Optional[User]:
    if session is None or session.user is None:
        return None
    if not session.user.is_active or session.user.is_suspended:
        return None
    return session.user


def require_admin(user: User = Depends(get_current_user)) -> User:
    role_name = user.role.name if user.role else "user"
    if role_name not in {"admin", "owner"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return user


def require_owner(user: User = Depends(get_current_user)) -> User:
    role_name = user.role.name if user.role else "user"
    if role_name != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner privileges required.",
        )
    return user


def log_security_event(
    db: Session,
    event_type: str,
    request: Optional[Request] = None,
    user_id: Optional[str] = None,
    severity: str = "info",
    details: Optional[dict] = None,
) -> None:
    db.add(
        SecurityEvent(
            user_id=user_id,
            event_type=event_type,
            severity=severity,
            ip_address=get_client_ip(request) if request else "",
            user_agent=(request.headers.get("user-agent", "")[:255] if request else ""),
            details=details or {},
        )
    )


def log_admin_audit(
    db: Session,
    admin_user: User,
    action: str,
    target_type: str,
    target_id: str = "",
    request: Optional[Request] = None,
    details: Optional[dict] = None,
) -> None:
    db.add(
        AdminAuditLog(
            admin_user_id=admin_user.id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            ip_address=get_client_ip(request) if request else "",
            details=details or {},
        )
    )
