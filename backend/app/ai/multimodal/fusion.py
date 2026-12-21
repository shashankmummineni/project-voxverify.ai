"""Reliability-aware multimodal fusion + audio-video mouth-motion sync indicator."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np


def _compute_lip_sync_indicator(
    video_timeline: List[Dict[str, Any]],
    audio_timeline: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Estimate coarse audio-energy vs. mouth-motion correlation across aligned timestamps.

    This is a lightweight cross-modal consistency *indicator*, not a full SyncNet model.
    """
    motion_vals: List[float] = []
    audio_vals: List[float] = []

    if not video_timeline or not audio_timeline:
        return {"available": False, "score": None, "status": "unavailable", "note": "Insufficient timeline overlap."}

    for vf in video_timeline:
        mm = vf.get("mouth_motion")
        if mm is None:
            continue
        t = float(vf.get("timestamp_sec", 0.0))
        nearest_audio = min(audio_timeline, key=lambda af: abs(float(af.get("timestamp_sec", 0.0)) - t))
        if abs(float(nearest_audio.get("timestamp_sec", 0.0)) - t) <= 2.5:
            motion_vals.append(float(mm))
            audio_vals.append(float(nearest_audio.get("energy_rms", 0.0)))

    if len(motion_vals) < 4:
        return {
            "available": False,
            "score": None,
            "status": "insufficient_samples",
            "note": "Need at least 4 overlapping face + speech timestamps to estimate lip-sync consistency.",
        }

    m_arr = np.asarray(motion_vals, dtype=np.float32)
    a_arr = np.asarray(audio_vals, dtype=np.float32)
    if np.std(m_arr) < 1e-6 or np.std(a_arr) < 1e-6:
        return {
            "available": False,
            "score": None,
            "status": "low_variance",
            "note": "Mouth motion or audio energy lacked sufficient variation for sync estimation.",
        }

    corr = float(np.corrcoef(m_arr, a_arr)[0, 1])
    if np.isnan(corr):
        return {"available": False, "score": None, "status": "undefined", "note": "Correlation undefined."}

    # Convert correlation [-1, 1] into a [0, 1] mismatch risk indicator (higher = less synced)
    mismatch_risk = round(float(max(0.0, min(1.0, (1.0 - corr) / 2.0))), 3)
    if corr >= 0.35:
        status = "consistent"
        note = f"Mouth motion and speech energy appear broadly aligned (r={corr:.2f})."
    elif corr >= 0.0:
        status = "weak_alignment"
        note = f"Weak alignment between mouth motion and speech energy (r={corr:.2f}); coarse indicator only."
    else:
        status = "potential_mismatch"
        note = f"Negative correlation between mouth motion and speech energy (r={corr:.2f}); verify carefully."

    return {
        "available": True,
        "correlation": round(corr, 3),
        "mismatch_risk": mismatch_risk,
        "samples_compared": len(motion_vals),
        "status": status,
        "note": note,
    }


def _classify_score(score: Optional[float]) -> str:
    if score is None:
        return "Inconclusive"
    if score > 0.65:
        return "Potentially manipulated"
    if score < 0.35:
        return "Likely authentic"
    return "Inconclusive"


def FuseMultimodalResults(
    video_res: Optional[Dict[str, Any]] = None,
    audio_res: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Reliability-weighted late fusion.

    S_multimodal = (w_v * S_v + w_a * S_a) / (w_v + w_a)
    where unreliable/missing modalities receive weight 0 (never artificially floored to 0.1).
    """
    has_video = video_res is not None and video_res.get("overall_score") is not None
    has_audio = audio_res is not None and audio_res.get("overall_score") is not None

    if not has_video and not has_audio:
        return {
            "overall_score": None,
            "overall_assessment": "Inconclusive",
            "modality_status": "No usable modality available",
            "fusion_explanation": "Neither audio nor video produced a usable reliability-weighted prediction.",
            "audio_score": None,
            "video_score": None,
            "lip_sync": {"available": False, "score": None, "status": "unavailable", "note": "No streams."},
            "lip_sync_score": None,
            "face_detected": False,
            "duration_sec": 0.0,
            "frames_analyzed": 0,
            "segments_analyzed": 0,
            "timeline": [],
            "audio_timeline": [],
            "suspicious_segments": [],
            "explainability_reasons": ["Neither modality could produce a reliable score."],
        }

    # Compute reliability weights (0 when signal absent/unreliable)
    w_v = 0.0
    if has_video and video_res is not None:
        face_ratio = float(video_res.get("face_detection_ratio", 0.0))
        # Center-crop fallback receives reduced reliability (0.25) instead of 0 if video is valid
        w_v = face_ratio if video_res.get("face_detected") else 0.25

    w_a = 0.0
    if has_audio and audio_res is not None:
        speech_ratio = float(audio_res.get("speech_activity_ratio", 0.0))
        q_status = (audio_res.get("signal_quality") or {}).get("quality_status", "good")
        if q_status != "low_signal":
            w_a = speech_ratio

    lip_sync = _compute_lip_sync_indicator(
        (video_res or {}).get("timeline", []),
        (audio_res or {}).get("timeline", []),
    )

    reasons: List[str] = []
    if video_res:
        reasons.extend(video_res.get("explainability_reasons", []))
    if audio_res:
        reasons.extend(audio_res.get("explainability_reasons", []))

    if has_video and (not has_audio or w_a == 0.0):
        reasons.append("Audio stream was absent or had insufficient speech activity; result uses video only.")
        return {
            "overall_score": video_res["overall_score"],
            "overall_assessment": video_res["overall_assessment"],
            "modality_status": "Video analysis available",
            "fusion_explanation": "Only reliable video modality was available; score reflects visual analysis alone.",
            "audio_score": audio_res["overall_score"] if has_audio else None,
            "video_score": video_res["overall_score"],
            "lip_sync": lip_sync,
            "lip_sync_score": lip_sync.get("mismatch_risk"),
            "face_detected": bool(video_res.get("face_detected", False)),
            "duration_sec": float(video_res.get("duration_sec", 0.0)),
            "frames_analyzed": int(video_res.get("frames_analyzed", 0)),
            "segments_analyzed": int((audio_res or {}).get("segments_analyzed", 0)),
            "timeline": video_res.get("timeline", []),
            "audio_timeline": (audio_res or {}).get("timeline", []),
            "suspicious_segments": video_res.get("suspicious_segments", []),
            "explainability_reasons": reasons,
        }

    if has_audio and (not has_video or w_v == 0.0):
        reasons.append("Video stream was absent or unreliable; result uses audio only.")
        return {
            "overall_score": audio_res["overall_score"],
            "overall_assessment": audio_res["overall_assessment"],
            "modality_status": "Audio analysis available",
            "fusion_explanation": "Only reliable audio modality was available; score reflects acoustic analysis alone.",
            "audio_score": audio_res["overall_score"],
            "video_score": video_res["overall_score"] if has_video else None,
            "lip_sync": lip_sync,
            "lip_sync_score": lip_sync.get("mismatch_risk"),
            "face_detected": False,
            "duration_sec": float(audio_res.get("duration_sec", 0.0)),
            "frames_analyzed": int((video_res or {}).get("frames_analyzed", 0)),
            "segments_analyzed": int(audio_res.get("segments_analyzed", 0)),
            "timeline": audio_res.get("timeline", []),
            "audio_timeline": audio_res.get("timeline", []),
            "suspicious_segments": audio_res.get("suspicious_segments", []),
            "explainability_reasons": reasons,
        }

    s_v = float(video_res["overall_score"])
    s_a = float(audio_res["overall_score"])
    combined = round((w_v * s_v + w_a * s_a) / (w_v + w_a), 4)
    assessment = _classify_score(combined)

    # Cross-modal disagreement note
    disagreement = abs(s_v - s_a)
    if disagreement > 0.35:
        reasons.append(
            f"Modalities strongly disagree (video={s_v:.2f}, audio={s_a:.2f}); manual review advised."
        )
    if lip_sync.get("available"):
        reasons.append(lip_sync["note"])

    fusion_msg = (
        f"Reliability-weighted late fusion: w_video={w_v:.2f} (score={s_v:.2f}), "
        f"w_audio={w_a:.2f} (score={s_a:.2f}) → combined={combined:.2f}. "
        "Note: Scores are uncalibrated model probabilities."
    )

    return {
        "overall_score": combined,
        "overall_assessment": assessment,
        "modality_status": "Full Multimodal",
        "fusion_explanation": fusion_msg,
        "audio_score": s_a,
        "video_score": s_v,
        "lip_sync": lip_sync,
        "lip_sync_score": lip_sync.get("mismatch_risk"),
        "face_detected": bool(video_res.get("face_detected", False)),
        "duration_sec": max(float(video_res.get("duration_sec", 0.0)), float(audio_res.get("duration_sec", 0.0))),
        "frames_analyzed": int(video_res.get("frames_analyzed", 0)),
        "segments_analyzed": int(audio_res.get("segments_analyzed", 0)),
        "timeline": video_res.get("timeline", []),
        "audio_timeline": audio_res.get("timeline", []),
        "suspicious_segments": video_res.get("suspicious_segments", []),
        "explainability_reasons": reasons,
    }
