"""Genuine pretrained Hugging Face Wav2Vec2 deepfake audio detector.

Policy:
- NO untrained CNN fallbacks.
- NO hardcoded fake/authentic scores on failure.
- Dynamic `id2label` resolution (e.g., mo-thecreator/Deepfake-audio-detection maps 0=fake, 1=real).
- If the model cannot be loaded, `is_loaded` is False and callers receive an honest unavailable error.
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from app.core.config import get_settings
from app.core.logging import get_logger
from app.processing.audio import load_and_preprocess_audio, segment_audio_waveform

logger = get_logger(__name__)


def _resolve_fake_index(id2label: Dict[Any, str] | None) -> int:
    """Resolve the logit index corresponding to fake/synthetic/spoof class."""
    if not id2label:
        raise ValueError("Model config is missing id2label mapping; refusing to guess label index.")
    normalized = {int(k): str(v).strip().lower() for k, v in id2label.items()}
    fake_tokens = ("fake", "spoof", "synthetic", "deepfake", "manipulated", "ai", "bonafide_no")
    real_tokens = ("real", "bonafide", "bona-fide", "genuine", "authentic", "human")
    for idx, label in normalized.items():
        if any(tok in label for tok in fake_tokens):
            return idx
    if len(normalized) == 2:
        for idx, label in normalized.items():
            if any(tok in label for tok in real_tokens):
                return 1 - idx
    raise ValueError(f"Could not determine fake class index from id2label={normalized}")


class ModelUnavailableError(RuntimeError):
    """Raised when the required pretrained AI model is not loaded."""


class VoiceAiDetector:
    def __init__(self, model_id: Optional[str] = None, auto_load: bool = True):
        settings = get_settings()
        self.model_id = model_id or settings.audio_model_id
        self.model_name = self.model_id
        self.offline_only = settings.hf_offline_only
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.is_loaded = False
        self.load_error: str = ""
        self.is_calibrated = False
        self.fake_index: int = 0
        self.id2label: Dict[str, str] = {}
        self.model = None
        self.feature_extractor = None
        self._lock = threading.Lock()
        if auto_load:
            self.load_model()

    def load_model(self) -> bool:
        with self._lock:
            if self.is_loaded:
                return True
            try:
                from transformers import AutoFeatureExtractor, AutoModelForAudioClassification

                kwargs: Dict[str, Any] = {}
                if self.offline_only:
                    kwargs["local_files_only"] = True

                fe = AutoFeatureExtractor.from_pretrained(self.model_id, **kwargs)
                model = AutoModelForAudioClassification.from_pretrained(self.model_id, **kwargs)
                fake_idx = _resolve_fake_index(getattr(model.config, "id2label", None))

                model.to(self.device)
                model.eval()

                self.feature_extractor = fe
                self.model = model
                self.fake_index = fake_idx
                self.id2label = {str(k): str(v) for k, v in model.config.id2label.items()}
                self.is_loaded = True
                self.load_error = ""
                logger.info(
                    "Loaded pretrained audio detector",
                    extra={"extra_data": {"model_id": self.model_id, "device": self.device, "id2label": self.id2label}},
                )
                return True
            except Exception as exc:
                self.is_loaded = False
                self.load_error = str(exc)[:400]
                logger.warning(
                    "Pretrained audio detector unavailable",
                    extra={"extra_data": {"model_id": self.model_id, "error": self.load_error}},
                )
                return False

    def score_waveform_window(self, samples: np.ndarray, sample_rate: int = 16000) -> float:
        """Run genuine pretrained forward pass on a mono 16kHz waveform window."""
        if not self.is_loaded or self.model is None or self.feature_extractor is None:
            raise ModelUnavailableError(
                f"Voice AI model '{self.model_id}' is unavailable. {self.load_error}"
            )
        inputs = self.feature_extractor(
            samples,
            sampling_rate=sample_rate,
            return_tensors="pt",
            padding=True,
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.no_grad():
            outputs = self.model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1)
        return float(probs[0, self.fake_index].item())

    def predict_audio(self, audio_path: str) -> Dict[str, Any]:
        if not self.is_loaded:
            raise ModelUnavailableError(
                f"Voice AI model '{self.model_id}' is unavailable. {self.load_error}"
            )

        waveform, duration, quality = load_and_preprocess_audio(audio_path, target_sr=16000)
        segments = segment_audio_waveform(waveform, sr=16000, segment_dur=3.0, step_dur=1.5)

        segment_results: List[Dict[str, Any]] = []
        active_scores: List[float] = []
        all_scores: List[float] = []

        for seg in segments:
            raw_prob = self.score_waveform_window(seg["samples"], sample_rate=16000)
            score = round(raw_prob, 4)
            all_scores.append(score)
            if seg["is_speech_active"]:
                active_scores.append(score)

            if not seg["is_speech_active"]:
                obs = "Low speech energy in this segment; score may be unreliable."
            elif score >= 0.65:
                obs = "Model detected a higher synthetic speech indicator in this segment."
            elif score <= 0.35:
                obs = "No strong synthetic speech indicators detected in this segment."
            else:
                obs = "Uncertain model response in this segment; manual review recommended."

            segment_results.append(
                {
                    "timestamp_sec": seg["start_sec"],
                    "end_sec": seg["end_sec"],
                    "timestamp_str": seg["timestamp_str"],
                    "score": score,
                    "face_detected": False,
                    "speech_active": seg["is_speech_active"],
                    "energy_rms": seg["energy_rms"],
                    "observation": obs,
                }
            )

        # Prefer speech-active windows when computing aggregate score
        used_scores = active_scores if active_scores else all_scores
        overall_score = round(float(np.mean(used_scores)), 4) if used_scores else None
        score_std = round(float(np.std(used_scores)), 4) if len(used_scores) > 1 else 0.0

        reasons: List[str] = []
        if quality["quality_status"] == "low_signal":
            assessment = "Inconclusive"
            reasons.append("Audio signal energy or speech activity is too low for a reliable assessment.")
        elif overall_score is None:
            assessment = "Inconclusive"
            reasons.append("No audio segments could be evaluated.")
        elif overall_score > 0.65:
            assessment = "Potentially manipulated"
            reasons.append(
                f"Mean synthetic-speech score across active segments is {overall_score:.2f} (threshold > 0.65)."
            )
        elif overall_score < 0.35:
            assessment = "Likely authentic"
            reasons.append(
                f"Mean synthetic-speech score across active segments is {overall_score:.2f} (threshold < 0.35)."
            )
        else:
            assessment = "Inconclusive"
            reasons.append(
                f"Mean synthetic-speech score ({overall_score:.2f}) falls in the uncertain band (0.35–0.65)."
            )

        if quality["quality_status"] == "noisy":
            reasons.append(f"Background noise detected (estimated SNR {quality['snr_estimate_db']} dB).")
        if quality["quality_status"] == "clipped":
            reasons.append(f"Audio clipping detected ({quality['clipping_ratio']*100:.1f}% of samples).")
        if score_std > 0.22:
            reasons.append(
                f"High segment-to-segment variance (std={score_std:.2f}); sample may contain spliced segments."
            )

        return {
            "overall_assessment": assessment,
            "overall_score": overall_score,
            "confidence_is_calibrated": self.is_calibrated,
            "speech_activity_ratio": quality["speech_activity_ratio"],
            "signal_quality": quality,
            "score_variance": score_std,
            "duration_sec": duration,
            "segments_analyzed": len(segments),
            "active_segments": len(active_scores),
            "model_id": self.model_id,
            "model_name": self.model_name,
            "timeline": segment_results,
            "suspicious_segments": [s for s in segment_results if s["score"] > 0.60 and s["speech_active"]],
            "explainability_reasons": reasons,
        }
