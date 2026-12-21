"""Evaluation pipeline for VoxVerifyAI 3.0 deepfake detectors.

Computes Precision, Recall, F1-score, ROC-AUC, FPR, FNR, and confusion matrix
against a labeled folder structure:
  <dataset_dir>/real/*
  <dataset_dir>/fake/*

Usage:
  python scripts/evaluate_models.py --modality video --dataset ./eval_video --output eval_video.json
  python scripts/evaluate_models.py --modality audio --dataset ./eval_audio --output eval_audio.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai.audio.detector import VoiceAiDetector  # noqa: E402
from app.ai.video.detector import VideoAiDetector  # noqa: E402

AUDIO_EXTS = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".avi", ".mkv"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def collect_samples(dataset_dir: Path, allowed_exts: set[str]) -> List[Dict]:
    items: List[Dict] = []
    for label_name, y in (("real", 0), ("fake", 1)):
        folder = dataset_dir / label_name
        if not folder.exists():
            continue
        for root, _, files in os.walk(folder):
            for f in files:
                p = Path(root) / f
                if p.suffix.lower() in allowed_exts:
                    items.append({"path": str(p), "label": y})
    return items


def compute_metrics(y_true: List[int], y_score: List[float], threshold: float) -> Dict:
    yt = np.asarray(y_true, dtype=int)
    ys = np.asarray(y_score, dtype=float)
    yp = (ys >= threshold).astype(int)

    cm = confusion_matrix(yt, yp, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    fnr = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0
    auc = float(roc_auc_score(yt, ys)) if len(np.unique(yt)) == 2 else None

    return {
        "samples": int(len(yt)),
        "threshold": threshold,
        "precision": round(float(precision_score(yt, yp, zero_division=0)), 4),
        "recall": round(float(recall_score(yt, yp, zero_division=0)), 4),
        "f1_score": round(float(f1_score(yt, yp, zero_division=0)), 4),
        "roc_auc": round(auc, 4) if auc is not None else None,
        "false_positive_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate VoxVerifyAI 3.0 models on labeled datasets.")
    parser.add_argument("--modality", choices=["audio", "video"], required=True)
    parser.add_argument("--dataset", required=True, help="Dataset dir containing real/ and fake/ subfolders.")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--output", default="evaluation_report.json")
    args = parser.parse_args()

    dataset_dir = Path(args.dataset)
    if args.modality == "audio":
        detector = VoiceAiDetector(auto_load=True)
        if not detector.is_loaded:
            raise SystemExit(f"Audio model unavailable: {detector.load_error}")
        samples = collect_samples(dataset_dir, AUDIO_EXTS)
        y_true, y_score, errors = [], [], []
        for s in samples:
            try:
                res = detector.predict_audio(s["path"])
                if res["overall_score"] is not None:
                    y_true.append(s["label"])
                    y_score.append(float(res["overall_score"]))
            except Exception as exc:
                errors.append({"path": s["path"], "error": str(exc)})
        model_id = detector.model_id
    else:
        from PIL import Image

        detector = VideoAiDetector(auto_load=True)
        if not detector.is_loaded:
            raise SystemExit(f"Video model unavailable: {detector.load_error}")
        samples = collect_samples(dataset_dir, VIDEO_EXTS | IMAGE_EXTS)
        y_true, y_score, errors = [], [], []
        for s in samples:
            try:
                if Path(s["path"]).suffix.lower() in IMAGE_EXTS:
                    score = detector.score_pil_image(Image.open(s["path"]))
                else:
                    res = detector.predict_video(s["path"])
                    score = res["overall_score"]
                if score is not None:
                    y_true.append(s["label"])
                    y_score.append(float(score))
            except Exception as exc:
                errors.append({"path": s["path"], "error": str(exc)})
        model_id = detector.model_id

    if not y_true:
        raise SystemExit(f"No valid samples evaluated in {dataset_dir}. Errors: {len(errors)}")

    report = {
        "modality": args.modality,
        "model_id": model_id,
        "metrics": compute_metrics(y_true, y_score, args.threshold),
        "errors": errors,
    }
    Path(args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["metrics"], indent=2))
    print(f"Saved full report to {args.output}")


if __name__ == "__main__":
    main()
