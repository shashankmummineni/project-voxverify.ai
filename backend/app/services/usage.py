"""Daily usage tracking and quota helpers."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import UsageDailyStat, User


def get_or_create_daily_stat(db: Session, user_id: str) -> UsageDailyStat:
    today = datetime.now(timezone.utc).date()
    stat = db.scalar(
        select(UsageDailyStat).where(
            UsageDailyStat.user_id == user_id,
            UsageDailyStat.stat_date == today,
        )
    )
    if stat is None:
        stat = UsageDailyStat(user_id=user_id, stat_date=today)
        db.add(stat)
        db.flush()
    return stat


def get_today_usage_count(stat: UsageDailyStat) -> int:
    return int(stat.voice_count + stat.video_count + stat.multimodal_count)


def enforce_daily_quota(db: Session, user: User) -> UsageDailyStat:
    stat = get_or_create_daily_stat(db, user.id)
    used = get_today_usage_count(stat)
    if used >= user.daily_quota:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Daily verification quota reached ({used}/{user.daily_quota}). Resets at 00:00 UTC.",
        )
    return stat


def record_usage(db: Session, user_id: str, kind: str, failed: bool = False) -> None:
    stat = get_or_create_daily_stat(db, user_id)
    if kind == "voice":
        stat.voice_count += 1
    elif kind == "video":
        stat.video_count += 1
    elif kind == "multimodal":
        stat.multimodal_count += 1
    elif kind == "livecall":
        stat.livecall_count += 1
    if failed:
        stat.failed_count += 1
    db.flush()
