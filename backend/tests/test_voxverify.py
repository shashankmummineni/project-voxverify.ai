"""Comprehensive automated test suite for VoxVerifyAI 3.0 backend."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./test_voxverify.db"
os.environ["LOAD_MODELS_ON_STARTUP"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-characters-long-12345"
os.environ["BOOTSTRAP_OWNER_EMAIL"] = "owner@voxverify.test"
os.environ["BOOTSTRAP_OWNER_PASSWORD"] = "OwnerPass123!"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app.ai.multimodal.fusion import FuseMultimodalResults
from app.core.security import hash_password, verify_password, validate_password_strength
from app.db.base import Base
from app.db.init_db import seed_database
from app.db.session import SessionLocal, engine
from app.main import app


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    with TestClient(app) as c:
        yield c

    Base.metadata.drop_all(bind=engine)
    db_file = Path("test_voxverify.db")
    if db_file.exists():
        try:
            db_file.unlink()
        except OSError:
            pass


def test_health_and_honest_unavailable_status(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["version"] == "3.0.0"

    st = client.get("/api/status")
    assert st.status_code == 200
    data = st.json()
    # With LOAD_MODELS_ON_STARTUP=false, MUST report real_ai_active=False honestly
    assert data["real_ai_active"] is False
    assert data["audio_model_status"] == "UNAVAILABLE"
    assert data["video_model_status"] == "UNAVAILABLE"


def test_argon2_hashing_and_password_policy():
    h = hash_password("SecurePass99")
    assert verify_password("SecurePass99", h) is True
    assert verify_password("wrong", h) is False
    ok, _ = validate_password_strength("short1")
    assert ok is False


def test_auth_lifecycle_and_protected_routes(client: TestClient):
    # Unauthenticated access must be rejected
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/dashboard/overview").status_code == 401
    assert client.get("/api/admin/overview").status_code == 401

    # Register new user
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "alice@voxverify.test",
            "password": "AlicePassword1",
            "full_name": "Alice Tester",
            "accepted_privacy_policy": True,
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role"] == "user"

    # Authenticated user can access own dashboard but NOT admin panel
    assert client.get("/api/dashboard/overview").status_code == 200
    assert client.get("/api/admin/overview").status_code == 403

    # Verify upload returns honest 503 when model is unavailable (never fake 200!)
    wav_bytes = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x80>\x00\x00\x00}\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
    res = client.post(
        "/api/verify/voice",
        files={"file": ("sample.wav", io.BytesIO(wav_bytes), "audio/wav")},
    )
    assert res.status_code == 503

    # Export data works
    exp = client.get("/api/account/export")
    assert exp.status_code == 200
    assert exp.json()["account"]["email"] == "alice@voxverify.test"

    # Logout clears session
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_livecall_consent_and_lifecycle(client: TestClient):
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@voxverify.test", "password": "AlicePassword1"},
    )
    assert login.status_code == 200

    # Must reject without explicit consent
    denied = client.post(
        "/api/livecall/sessions",
        json={"source_platform": "web", "capture_mode": "camera", "consent_confirmed": False},
    )
    assert denied.status_code == 400

    # Start -> Pause -> Resume -> Stop
    started = client.post(
        "/api/livecall/sessions",
        json={"source_platform": "web", "capture_mode": "camera", "consent_confirmed": True},
    )
    assert started.status_code == 200
    sid = started.json()["id"]
    assert started.json()["current_risk_state"] == "GREY"

    paused = client.post(f"/api/livecall/sessions/{sid}/pause")
    assert paused.status_code == 200 and paused.json()["status"] == "paused"

    resumed = client.post(f"/api/livecall/sessions/{sid}/resume")
    assert resumed.status_code == 200 and resumed.json()["status"] == "active"

    stopped = client.post(f"/api/livecall/sessions/{sid}/stop")
    assert stopped.status_code == 200 and stopped.json()["status"] == "stopped"
    client.post("/api/auth/logout")


def test_owner_admin_panel_and_privacy_wall(client: TestClient):
    login = client.post(
        "/api/auth/login",
        json={"email": "owner@voxverify.test", "password": "OwnerPass123!"},
    )
    assert login.status_code == 200
    ov = client.get("/api/admin/overview")
    assert ov.status_code == 200
    assert ov.json()["users"]["total"] >= 2

    # Privacy wall blocks reading private report without user SupportAccessGrant
    denied = client.get("/api/admin/support-reports/nonexistent_id")
    assert denied.status_code == 403

    users = client.get("/api/admin/users")
    assert users.status_code == 200
    # Ensure password hashes are NEVER returned
    for u in users.json()["items"]:
        assert "password_hash" not in u
        assert "password" not in u


def test_multimodal_fusion_drops_missing_modality():
    video_only = {
        "overall_score": 0.72,
        "overall_assessment": "Potentially manipulated",
        "face_detected": True,
        "face_detection_ratio": 0.9,
        "duration_sec": 5.0,
        "frames_analyzed": 15,
        "timeline": [],
        "suspicious_segments": [],
        "explainability_reasons": [],
    }
    fused = FuseMultimodalResults(video_res=video_only, audio_res=None)
    assert fused["modality_status"] == "Video analysis available"
    assert fused["overall_score"] == 0.72
    assert fused["audio_score"] is None
