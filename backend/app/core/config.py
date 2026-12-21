"""Application configuration powered by Pydantic Settings."""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "VoxVerifyAI"
    app_version: str = "3.0.0"
    environment: str = "development"  # development | production | test
    debug: bool = False

    # Networking & CORS
    frontend_url: str = "http://localhost:3000"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Security & Sessions
    secret_key: str = ""
    session_cookie_name: str = "voxverify_session"
    session_ttl_hours: int = 24
    session_remember_hours: int = 168
    cookie_secure: bool | None = None
    cookie_samesite: str = "lax"
    cookie_domain: str | None = None
    csrf_header_name: str = "X-VoxVerify-CSRF"

    # Database (PostgreSQL recommended in production)
    database_url: str = "sqlite:///./voxverify_dev.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # Uploads & Processing
    max_upload_mb: int = 100
    max_livecall_frame_mb: int = 5
    max_livecall_audio_mb: int = 10
    upload_chunk_bytes: int = 1024 * 1024  # 1 MiB
    inference_timeout_sec: int = 120
    max_concurrent_inferences: int = 2

    # AI Models
    audio_model_id: str = "mo-thecreator/Deepfake-audio-detection"
    video_model_id: str = "dima806/deepfake_vs_real_image_detection"
    load_models_on_startup: bool = True
    hf_offline_only: bool = False
    allow_demo_mode: bool = False

    # Quotas & Rate Limits
    default_daily_quota: int = 50
    rate_limit_default: str = "120/minute"
    rate_limit_auth: str = "15/minute"
    rate_limit_verify: str = "20/minute"

    # Retention
    metadata_retention_days: int = 90
    auto_purge_temp_files: bool = True

    # Optional SMTP (console link preview used in development when unset)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@voxverify.local"
    smtp_use_tls: bool = True

    # Optional Google OAuth
    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    google_oauth_redirect_uri: str = ""

    # Optional Owner Bootstrap (never hardcoded)
    bootstrap_owner_email: str = ""
    bootstrap_owner_password: str = ""

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if self.is_production:
            origins = [o for o in origins if o != "*"]
        return origins

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @property
    def normalized_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def google_oauth_configured(self) -> bool:
        return bool(
            self.google_oauth_client_id
            and self.google_oauth_client_secret
            and self.google_oauth_redirect_uri
        )

    @field_validator("environment")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "production", "test"}
        low = v.lower()
        if low not in allowed:
            raise ValueError(f"environment must be one of {sorted(allowed)}")
        return low

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if not self.secret_key:
            if self.is_production:
                raise ValueError("SECRET_KEY must be set in production.")
            # Ephemeral non-hardcoded dev key for local run
            self.secret_key = secrets.token_urlsafe(48)
        elif self.is_production and len(self.secret_key) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters in production.")

        if self.is_production and self.normalized_database_url.startswith("sqlite"):
            raise ValueError("Production requires PostgreSQL DATABASE_URL, not SQLite.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
