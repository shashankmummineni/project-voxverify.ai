"""Genuine pretrained Hugging Face ViT deepfake video/image detector.

Policy:
- NO untrained CNN fallbacks.
- NO hardcoded fake/authentic scores on failure.
- Uses AutoImageProcessor matching the pretrained checkpoint (no silent ImageNet mismatch).
- Dynamic `id2label` resolution (dima806/deepfake_vs_real_image_detection maps 0=Real, 1=Fake).
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

import numpy as np
import torch
from PIL import Image

from app.core.config import get_settings
from app.core.logging import get_logger
from app.processing.video import (
    analyze_single_image_bgr,
    extract_frames_and_faces,
    get_video_metadata,
    is_face_detector_available,
)

logger = get_logger(__name__)


def _resolve_fake_index(id2label: Dict[Any, str] | None) -> int:
    if not id2label:
        raise ValueError("Video model config is missing id2label mapping; refusing to guess label index.")
    normalized = {int(k): str(v).strip().lower() for k, v in id2label.items()}
    for idx, label in normalized.items():
        if any(tok in label for tok in ("fake", "deepfake", "manipulated", "synthetic", "ai")):
            return idx
    if len(normalized) == 2:
        for idx, label in normalized.items():
            if any(tok in label for tok in ("real", "authentic", "genuine")):
                return 1 - idx
    raise ValueError(f"Could not determine fake class index from id2label={normalized}")


class VideoModelUnavailableError(RuntimeError):
    """Raised when the required pretrained video model is not loaded."""


class VideoAiDetector:
    def __init__(self, model_id: Optional[str] = None, auto_load: bool = True):
        settings = get_settings()
        self.model_id = model_id or settings.video_model_id
        self.model_name = self.model_id
        self.offline_only = settings.hf_offline_only
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.is_loaded = False
        self.load_error: str = ""
        self.processor_warning: str = ""
        self.is_calibrated = False
        self.fake_index: int = 1
        self.id2label: Dict[str, str] = {}
        self.model = None
        self.image_processor = None
        self._lock = threading.Lock()
        if auto_load:
            self.load_model()

    def load_model(self) -> bool:
        with self._lock:
            if self.is_loaded:
                return True
            try:
                from transformers import AutoImageProcessor, AutoModelForImageClassification

                kwargs: Dict[str, Any] = {}
                if self.offline_only:
                    kwargs["local_files_only"] = True

                model = AutoModelForImageClassification.from_pretrained(self.model_id, **kwargs)
                fake_idx = _resolve_fake_index(getattr(model.config, "id2label", None))

                try:
                    processor = AutoImageProcessor.from_pretrained(self.model_id, **kwargs)
                    self.processor_warning = ""
                except Exception as p_exc:
                    # Explicit ViT standard normalization fallback (0.5/0.5), logged honestly
                    from transformers import ViTImageProcessor

                    processor = ViTImageProcessor(
                        do_resize=True,
                        size={"height": 224, "width": 224},
                        do_rescale=True,
                        do_normalize=True,
                        image_mean=[0.5, 0.5, 0.5],
                        image_std=[0.5, 0.5, 0.5],
                    )
                    self.processor_warning = f"Using default ViTImageProcessor (0.5/0.5): {str(p_exc)[:120]}"

                model.to(self.device)
                model.eval()

                self.model = model
                self.image_processor = processor
                self.fake_index = fake_idx
                self.id2label = {str(k): str(v) for k, v in model.config.id2label.items()}
                self.is_loaded = True
                self.load_error = ""
                logger.info(
                    "Loaded pretrained video detector",
                    extra={"extra_data": {"model_id": self.model_id, "device": self.device, "id2label": self.id2label}},
                )
                return True
            except Exception as exc:
                self.is_loaded = False
                self.load_error = str(exc)[:400]
                logger.warning(
                    "Pretrained video detector unavailable",
                    extra={"extra_data": {"model_id": self.model_id, "error": self.load_error}},
                )
                return False

    def score_pil_image(self, img: Image.Image) -> float:
        if not self.is_loaded or self.model is None or self.image_processor is None:
            raise VideoModelUnavailableError(
                f"Video AI model '{self.model_id}' is unavailable. {self.load_error}"
            )
        rgb = img.convert("RGB")
        inputs = self.image_processor(images=rgb, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.no_grad():
            outputs = self.model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1)
        return float(probs[0, self.fake_index].item())

    def predict_frame_bgr(self, frame_bgr: np.ndarray) -> Dict[str, Any]:
        """Run face detection + real ViT inference on a single frame (LiveCall Shield)."""
        if not self.is_loaded:
            raise VideoModelUnavailableError(
                f"Video AI model '{self.model_id}' is unavailable. {self.load_error}"
            )
        info = analyze_single_image_bgr(frame_bgr)
        if info["is_black_frame"]:
            return {
                "score": None,
                "face_detected": False,
                "brightness": info["brightness"],
                "blur_variance": info["blur_variance"],
                "is_black_frame": True,
                "note": "Protected or black frame captured (possible FLAG_SECURE surface).",
            }
        score = round(self.score_pil_image(info["face_crop_pil"]), 4)
        return {
            "score": score,
            "face_detected": info["face_detected"],
            "brightness": info["brightness"],
            "blur_variance": info["blur_variance"],
            "is_black_frame": False,
            "note": (
                "Face region analyzed."
                if info["face_detected"]
                else "No face detected; center region analyzed (lower reliability)."
            ),
        }

    def predict_video(self, video_path: str, max_samples: int = 30) -> Dict[str, Any]:
        if not self.is_loaded:
            raise VideoModelUnavailableError(
                f"Video AI model '{self.model_id}' is unavailable. {self.load_error}"
            )

        meta = get_video_metadata(video_path)
        frame_items = extract_frames_and_faces(video_path, max_samples=max_samples, include_thumbnails=True)

        timeline: List[Dict[str, Any]] = []
        face_scores: List[float] = []
        all_scores: List[float] = []
        suspicious_segments: List[Dict[str, Any]] = []
        detected_face_count = 0
        track_switches = 0
        prev_track: Optional[int] = None

        for item in frame_items:
            raw_prob = self.score_pil_image(item["face_crop_pil"])
            score = round(raw_prob, 4)
            all_scores.append(score)

            if item["face_detected"]:
                detected_face_count += 1
                face_scores.append(score)
                if prev_track is not None and item["face_track_id"] != prev_track:
                    track_switches += 1
                prev_track = item["face_track_id"]

            if score >= 0.65:
                obs = "Model detected a higher manipulation score in this segment."
            elif score <= 0.35:
                obs = "No strong facial manipulation indicators detected in this frame."
            else:
                obs = "Uncertain frame score; additional verification recommended."

            entry = {
                "timestamp_sec": item["timestamp_sec"],
                "timestamp_str": item["timestamp_str"],
                "score": score,
                "face_detected": item["face_detected"],
                "face_track_id": item["face_track_id"],
                "blur_variance": item["blur_variance"],
                "mouth_motion": item["mouth_motion"],
                "face_crop_b64": item["face_crop_b64"],
                "observation": obs,
            }
            timeline.append(entry)
            if score > 0.60:
                suspicious_segments.append(entry)

        # Prefer face-detected frames when aggregating
        used_scores = face_scores if face_scores else all_scores
        overall_score = round(float(np.mean(used_scores)), 4) if used_scores else None
        face_detection_ratio = round(detected_face_count / max(1, len(frame_items)), 3)
        score_std = round(float(np.std(used_scores)), 4) if len(used_scores) > 1 else 0.0
        temporal_diff = (
            round(float(np.mean(np.abs(np.diff(used_scores)))), 4) if len(used_scores) > 1 else 0.0
        )

        reasons: List[str] = []
        if not is_face_detector_available():
            reasons.append("Face detector unavailable; scores were computed on center crops.")
        if detected_face_count == 0:
            reasons.append("No faces were detected across sampled frames; video reliability is reduced.")

        if overall_score is None:
            assessment = "Inconclusive"
            reasons.append("No frames could be scored.")
        elif detected_face_count == 0 and overall_score >= 0.35:
            assessment = "Inconclusive"
            reasons.append("Without detected faces, elevated image scores are treated as inconclusive.")
        elif overall_score > 0.65:
            assessment = "Potentially manipulated"
            reasons.append(
                f"Mean facial manipulation score is {overall_score:.2f} (threshold > 0.65) across {len(used_scores)} frames."
            )
        elif overall_score < 0.35:
            assessment = "Likely authentic"
            reasons.append(
                f"Mean facial manipulation score is {overall_score:.2f} (threshold < 0.35) across {len(used_scores)} frames."
            )
        else:
            assessment = "Inconclusive"
            reasons.append(
                f"Mean facial manipulation score ({overall_score:.2f}) falls in the uncertain band (0.35–0.65)."
            )

        if temporal_diff > 0.18:
            reasons.append(
                f"Temporal score volatility is elevated (mean Δ={temporal_diff:.2f}), suggesting inconsistent frames."
            )
        if track_switches > 0:
            reasons.append(f"Detected {track_switches} face-track switch(es) across sampled frames.")
        if self.processor_warning:
            reasons.append(self.processor_warning)

        return {
            "overall_assessment": assessment,
            "overall_score": overall_score,
            "confidence_is_calibrated": self.is_calibrated,
            "frames_analyzed": len(frame_items),
            "face_detected": detected_face_count > 0,
            "face_detection_ratio": face_detection_ratio,
            "score_variance": score_std,
            "temporal_volatility": temporal_diff,
            "track_switches": track_switches,
            "duration_sec": meta["duration"],
            "resolution": meta["resolution"],
            "fps": meta["fps"],
            "model_id": self.model_id,
            "model_name": self.model_name,
            "timeline": timeline,
            "suspicious_segments": suspicious_segments,
            "explainability_reasons": reasons,
        }
