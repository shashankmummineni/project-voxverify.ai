"""Pydantic v2 API schemas for VoxVerifyAI 3.0."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------- AI Status & Health ----------

class ModelStatusDetail(BaseModel):
    model_id: str
    modality: str
    is_loaded: bool
    is_calibrated: bool
    status: str  # active | unavailable
    load_error: str = ""
    device: str = "cpu"
    warning: str = ""


class AiStatusResponse(BaseModel):
    real_ai_active: bool
    demo_mode: bool
    audio_model: str
    video_model: str
    hardware: str
    audio_model_status: str
    video_model_status: str
    models: List[ModelStatusDetail] = []


# ---------- Verification ----------

class FrameScoreItem(BaseModel):
    timestamp_sec: float
    timestamp_str: str
    score: float
    face_detected: bool = False
    face_track_id: Optional[int] = None
    blur_variance: Optional[float] = None
    mouth_motion: Optional[float] = None
    speech_active: Optional[bool] = None
    energy_rms: Optional[float] = None
    end_sec: Optional[float] = None
    face_crop_b64: Optional[str] = None
    observation: str = ""


class VerificationResultResponse(BaseModel):
    id: str
    verification_type: str  # voice | video | multimodal
    status: str = "completed"
    overall_assessment: str  # Likely authentic | Potentially manipulated | Inconclusive
    overall_score: Optional[float] = None
    audio_score: Optional[float] = None
    video_score: Optional[float] = None
    lip_sync_score: Optional[float] = None
    confidence_is_calibrated: bool = False
    face_detected: bool = False
    duration_sec: float = 0.0
    frames_analyzed: int = 0
    segments_analyzed: int = 0
    processing_time_ms: int = 0
    modality_status: str = ""
    audio_model_used: Optional[str] = None
    video_model_used: Optional[str] = None
    fusion_explanation: Optional[str] = None
    file_name: str = ""
    file_type: str = ""
    file_size_bytes: int = 0
    signal_quality: Optional[Dict[str, Any]] = None
    lip_sync: Optional[Dict[str, Any]] = None
    explainability_reasons: List[str] = []
    timeline: List[FrameScoreItem] = []
    audio_timeline: List[FrameScoreItem] = []
    suspicious_segments: List[FrameScoreItem] = []
    created_at: str
    is_demo: bool = False
    disclaimer: str = (
        "AI detection scores are uncalibrated probabilistic indicators and can produce "
        "false positives and false negatives. Do not treat results as absolute proof."
    )


class HistoryItemResponse(BaseModel):
    id: str
    filename: str
    verification_type: str
    status: str
    overall_assessment: str
    overall_score: Optional[float] = None
    modality_status: str = ""
    duration_sec: float = 0.0
    created_at: str


class PaginatedHistoryResponse(BaseModel):
    items: List[HistoryItemResponse]
    total: int
    page: int
    page_size: int


class DashboardOverviewResponse(BaseModel):
    total_verifications: int
    voice_count: int
    video_count: int
    multimodal_count: int
    livecall_sessions_count: int
    authentic_count: int
    suspicious_count: int
    inconclusive_count: int
    daily_usage_used: int
    daily_quota: int
    recent_activity: List[HistoryItemResponse]
    daily_trend: List[Dict[str, Any]]
    models_available: Dict[str, bool]


# ---------- Auth & Account ----------

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=120)
    accepted_privacy_policy: bool = True


class LoginRequest(BaseModel):
    email: str
    password: str
    remember_me: bool = False
    mfa_code: Optional[str] = None


class VerifyEmailRequest(BaseModel):
    token: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_email_verified: bool
    is_suspended: bool
    mfa_enabled: bool
    daily_quota: int
    retain_reports: bool
    auto_purge_media: bool
    created_at: str
    last_login_at: Optional[str] = None


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=120)
    retain_reports: Optional[bool] = None
    auto_purge_media: Optional[bool] = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


class MfaVerifyRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=8)


class SessionItemResponse(BaseModel):
    id: str
    user_agent: str
    ip_address: str
    created_at: str
    last_seen_at: str
    expires_at: str
    is_current: bool = False


class SupportGrantRequest(BaseModel):
    verification_id: str
    reason: str = Field("", max_length=255)
    duration_hours: int = Field(24, ge=1, le=168)


# ---------- LiveCall Shield ----------

class LiveCallStartRequest(BaseModel):
    source_platform: str = Field("web", pattern="^(web|android)$")
    capture_mode: str = Field("screen_share", pattern="^(screen_share|camera|media_projection)$")
    consent_confirmed: bool


class LiveCallStateResponse(BaseModel):
    id: str
    source_platform: str
    capture_mode: str
    status: str  # active | paused | stopped
    current_risk_state: str  # GREEN | YELLOW | RED | GREY
    latest_video_score: Optional[float] = None
    latest_audio_score: Optional[float] = None
    latest_lipsync_score: Optional[float] = None
    frames_evaluated: int = 0
    audio_windows_evaluated: int = 0
    alerts_triggered: int = 0
    started_at: str
    last_analysis_at: Optional[str] = None
    ended_at: Optional[str] = None
    supporting_indicators: List[str] = []
    limitations: List[str] = []


# ---------- Admin ----------

class AdminUserActionRequest(BaseModel):
    reason: str = Field("", max_length=255)


class AdminRoleUpdateRequest(BaseModel):
    role: str = Field(..., pattern="^(user|admin)$")
