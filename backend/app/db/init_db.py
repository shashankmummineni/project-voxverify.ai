"""Database seeding for default roles, model registry, and optional owner bootstrap."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.db.base import Base
from app.db.models import ModelInfo, Role, User
from app.db.session import engine

logger = get_logger(__name__)

DEFAULT_ROLES = [
    ("user", "Standard authenticated user", ["verify:create", "history:own", "livecall:own", "account:own"]),
    ("admin", "Platform administrator (operational metadata only)", ["verify:create", "history:own", "admin:read", "admin:users", "admin:system", "admin:audit"]),
    ("owner", "Platform owner with full administrative controls", ["*"]),
]


def ensure_tables() -> None:
    Base.metadata.create_all(bind=engine)


def seed_database(db: Session) -> None:
    settings = get_settings()

    # Seed roles
    existing_roles = {r.name: r for r in db.scalars(select(Role)).all()}
    for name, desc, perms in DEFAULT_ROLES:
        if name not in existing_roles:
            role = Role(name=name, description=desc, permissions=perms)
            db.add(role)
            existing_roles[name] = role
    db.flush()

    # Seed model registry placeholders (updated by live loaders)
    registry_defaults = [
        ("audio-primary", "audio", settings.audio_model_id, "huggingface", "apache-2.0"),
        ("video-primary", "video", settings.video_model_id, "huggingface", "apache-2.0"),
        ("multimodal-fusion", "fusion", "reliability-weighted-late-fusion-v3", "internal", "mit"),
    ]
    for rid, modality, model_id, source, lic in registry_defaults:
        if db.get(ModelInfo, rid) is None:
            db.add(
                ModelInfo(
                    id=rid,
                    modality=modality,
                    model_id=model_id,
                    version="3.0.0",
                    source=source,
                    license=lic,
                    is_loaded=False,
                    is_calibrated=False,
                    status="unavailable",
                    status_detail="Not yet initialized",
                )
            )

    # Optional owner bootstrap strictly from environment variables
    if settings.bootstrap_owner_email and settings.bootstrap_owner_password:
        email = settings.bootstrap_owner_email.strip().lower()
        existing_owner = db.scalar(select(User).where(User.email == email))
        if existing_owner is None:
            owner_role = existing_roles["owner"]
            db.add(
                User(
                    email=email,
                    full_name="Platform Owner",
                    password_hash=hash_password(settings.bootstrap_owner_password),
                    role_id=owner_role.id,
                    is_active=True,
                    is_email_verified=True,
                    daily_quota=1000,
                )
            )
            logger.info("Bootstrapped owner account from environment configuration.")

    db.commit()
