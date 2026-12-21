"""Video preprocessing, OpenCV 4.x face detection, IoU face tracking, and mouth-motion analysis."""

from __future__ import annotations

import base64
import os
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image


class VideoDecodeError(RuntimeError):
    """Raised when a video cannot be opened or contains no readable frames."""


_face_cascade: Optional[cv2.CascadeClassifier] = None
if hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades") and hasattr(cv2, "CascadeClassifier"):
    _cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
    if os.path.exists(_cascade_path):
        _candidate = cv2.CascadeClassifier(_cascade_path)
        if not _candidate.empty():
            _face_cascade = _candidate


def is_face_detector_available() -> bool:
    return _face_cascade is not None


def _compute_iou(box_a: Tuple[int, int, int, int], box_b: Tuple[int, int, int, int]) -> float:
    ax, ay, aw, ah = box_a
    bx, by, bw, bh = box_b
    x1 = max(ax, bx)
    y1 = max(ay, by)
    x2 = min(ax + aw, bx + bw)
    y2 = min(ay + ah, by + bh)
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    if inter == 0:
        return 0.0
    union = aw * ah + bw * bh - inter
    return inter / max(1, union)


def get_video_metadata(video_path: str) -> Dict[str, Any]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise VideoDecodeError("Unable to open video file for metadata inspection.")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 0 or fps > 240:
        fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    duration = total_frames / fps if total_frames > 0 and fps > 0 else 0.0
    cap.release()

    return {
        "duration": round(duration, 2),
        "fps": round(fps, 2),
        "resolution": f"{width}x{height}",
        "width": width,
        "height": height,
        "total_frames": total_frames,
    }


def detect_primary_face(frame_bgr: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
    if _face_cascade is None or frame_bgr is None or frame_bgr.size == 0:
        return None
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    faces = _face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40)
    )
    if len(faces) == 0:
        return None
    largest = max(faces, key=lambda f: int(f[2]) * int(f[3]))
    return int(largest[0]), int(largest[1]), int(largest[2]), int(largest[3])


def _crop_face_with_margin(
    frame_bgr: np.ndarray,
    bbox: Tuple[int, int, int, int],
    margin: float = 0.18,
    size: int = 224,
) -> Image.Image:
    x, y, w, h = bbox
    mx = int(w * margin)
    my = int(h * margin)
    x1 = max(0, x - mx)
    y1 = max(0, y - my)
    x2 = min(frame_bgr.shape[1], x + w + mx)
    y2 = min(frame_bgr.shape[0], y + h + my)
    crop_bgr = frame_bgr[y1:y2, x1:x2]
    crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
    return Image.fromarray(crop_rgb).resize((size, size))


def _encode_pil_thumbnail(img: Image.Image, quality: int = 75) -> str:
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def analyze_single_image_bgr(frame_bgr: np.ndarray) -> Dict[str, Any]:
    """Prepare a single BGR frame (used by LiveCall Shield) for model inference."""
    if frame_bgr is None or frame_bgr.size == 0:
        raise VideoDecodeError("Empty image frame received.")

    h_img, w_img = frame_bgr.shape[:2]
    brightness = round(float(np.mean(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY))), 1)
    is_black_frame = brightness < 3.0  # Common indicator of FLAG_SECURE protected surface

    bbox = detect_primary_face(frame_bgr)
    face_detected = bbox is not None
    if bbox is not None:
        crop_pil = _crop_face_with_margin(frame_bgr, bbox, margin=0.18, size=224)
        gray_crop = cv2.cvtColor(cv2.cvtColor(np.array(crop_pil), cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2GRAY)
    else:
        min_dim = min(h_img, w_img)
        sx = (w_img - min_dim) // 2
        sy = (h_img - min_dim) // 2
        center = cv2.cvtColor(frame_bgr[sy : sy + min_dim, sx : sx + min_dim], cv2.COLOR_BGR2RGB)
        crop_pil = Image.fromarray(center).resize((224, 224))
        gray_crop = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

    blur_var = round(float(cv2.Laplacian(gray_crop, cv2.CV_64F).var()), 1)
    return {
        "face_detected": face_detected,
        "bbox": bbox,
        "face_crop_pil": crop_pil,
        "brightness": brightness,
        "blur_variance": blur_var,
        "is_black_frame": is_black_frame,
    }


def extract_frames_and_faces(
    video_path: str,
    max_samples: int = 30,
    include_thumbnails: bool = True,
) -> List[Dict[str, Any]]:
    """Sample frames evenly, run OpenCV face detection + IoU tracking, and capture mouth motion."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise VideoDecodeError("Unable to open video file.")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 0 or fps > 240:
        fps = 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    step = max(1, total_frames // max_samples) if total_frames > 0 else 1
    results: List[Dict[str, Any]] = []
    frame_idx = 0
    sampled_count = 0

    prev_bbox: Optional[Tuple[int, int, int, int]] = None
    prev_mouth_gray: Optional[np.ndarray] = None
    track_id = 0

    while cap.isOpened() and sampled_count < max_samples:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % step == 0:
            timestamp_sec = round(frame_idx / fps, 2)
            minutes = int(timestamp_sec // 60)
            seconds = int(timestamp_sec % 60)
            timestamp_str = f"{minutes:02d}:{seconds:02d}"

            bbox = detect_primary_face(frame)
            face_detected = bbox is not None
            mouth_motion: Optional[float] = None
            face_track_id: Optional[int] = None
            iou_with_prev = 0.0

            if bbox is not None:
                if prev_bbox is not None:
                    iou_with_prev = round(_compute_iou(prev_bbox, bbox), 3)
                    if iou_with_prev < 0.25:
                        track_id += 1
                else:
                    track_id = 1
                face_track_id = track_id
                prev_bbox = bbox

                crop_pil = _crop_face_with_margin(frame, bbox, margin=0.18, size=224)
                crop_b64 = _encode_pil_thumbnail(crop_pil) if include_thumbnails else None

                # Lower-third mouth region optical-difference energy (for audio-video sync correlation)
                x, y, w, h = bbox
                my1 = max(0, y + int(h * 0.62))
                my2 = min(frame.shape[0], y + int(h * 0.96))
                mx1 = max(0, x + int(w * 0.20))
                mx2 = min(frame.shape[1], x + int(w * 0.80))
                if my2 > my1 and mx2 > mx1:
                    mouth_gray = cv2.resize(
                        cv2.cvtColor(frame[my1:my2, mx1:mx2], cv2.COLOR_BGR2GRAY), (48, 24)
                    )
                    if prev_mouth_gray is not None:
                        mouth_motion = round(
                            float(np.mean(np.abs(mouth_gray.astype(np.float32) - prev_mouth_gray.astype(np.float32)))),
                            3,
                        )
                    prev_mouth_gray = mouth_gray
            else:
                h_img, w_img = frame.shape[:2]
                min_dim = min(h_img, w_img)
                sx = (w_img - min_dim) // 2
                sy = (h_img - min_dim) // 2
                center_rgb = cv2.cvtColor(frame[sy : sy + min_dim, sx : sx + min_dim], cv2.COLOR_BGR2RGB)
                crop_pil = Image.fromarray(center_rgb).resize((224, 224))
                crop_b64 = None
                prev_mouth_gray = None

            gray_crop = cv2.cvtColor(np.array(crop_pil), cv2.COLOR_RGB2GRAY)
            blur_var = round(float(cv2.Laplacian(gray_crop, cv2.CV_64F).var()), 1)

            results.append(
                {
                    "timestamp_sec": timestamp_sec,
                    "timestamp_str": timestamp_str,
                    "face_detected": face_detected,
                    "face_track_id": face_track_id,
                    "iou_with_prev": iou_with_prev,
                    "mouth_motion": mouth_motion,
                    "blur_variance": blur_var,
                    "face_crop_pil": crop_pil,
                    "face_crop_b64": crop_b64,
                }
            )
            sampled_count += 1

        frame_idx += 1

    cap.release()
    if not results:
        raise VideoDecodeError("No readable video frames could be extracted.")
    return results
