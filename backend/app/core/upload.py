"""Streaming upload validation, magic-byte MIME verification, and filename sanitization."""

from __future__ import annotations

import os
import re
import uuid
from typing import Iterable, Tuple

from fastapi import HTTPException, UploadFile

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".webm"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".avi", ".mkv"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def sanitize_display_filename(filename: str | None, fallback: str = "upload.bin") -> str:
    raw = os.path.basename((filename or fallback).strip())
    if not raw:
        raw = fallback
    cleaned = SAFE_FILENAME_RE.sub("_", raw).strip("._")
    if not cleaned:
        cleaned = fallback
    return cleaned[:180]


def detect_mime_from_header(header: bytes) -> str:
    """Inspect magic bytes instead of trusting client-provided Content-Type."""
    if header.startswith(b"RIFF") and len(header) >= 12:
        form = header[8:12]
        if form == b"WAVE":
            return "audio/wav"
        if form == b"AVI ":
            return "video/x-msvideo"
        if form == b"WEBP":
            return "image/webp"
    if header.startswith(b"fLaC"):
        return "audio/flac"
    if header.startswith(b"OggS"):
        return "audio/ogg"
    if header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0):
        return "audio/mpeg"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand in {b"M4A ", b"M4B ", b"mp4a"}:
            return "audio/mp4"
        if brand in {b"qt  "}:
            return "video/quicktime"
        return "video/mp4"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return "application/octet-stream"


def _matches_kind(mime: str, ext: str, kind: str) -> bool:
    if kind == "audio":
        return (
            mime.startswith("audio/")
            or mime == "video/webm"
            or (mime == "application/octet-stream" and ext in ALLOWED_AUDIO_EXTENSIONS)
        )
    if kind == "video":
        return mime.startswith("video/") or (mime == "application/octet-stream" and ext in ALLOWED_VIDEO_EXTENSIONS)
    if kind == "image":
        return mime.startswith("image/")
    return False


async def save_validated_upload(
    upload: UploadFile,
    dest_dir: str,
    kind: str,  # "audio" | "video" | "image"
    max_bytes: int,
    chunk_bytes: int = 1024 * 1024,
) -> Tuple[str, str, str, int]:
    """Stream an upload to disk while enforcing size limits and magic-byte validation.

    Returns: (disk_path, sanitized_filename, detected_mime, total_bytes)
    """
    allowed_exts: Iterable[str] = {
        "audio": ALLOWED_AUDIO_EXTENSIONS,
        "video": ALLOWED_VIDEO_EXTENSIONS,
        "image": ALLOWED_IMAGE_EXTENSIONS,
    }[kind]

    display_name = sanitize_display_filename(upload.filename, fallback=f"upload.{kind}")
    _, ext = os.path.splitext(display_name)
    ext = ext.lower()
    if ext and ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported {kind} file extension '{ext}'. Allowed: {', '.join(sorted(allowed_exts))}.",
        )

    safe_ext = ext if ext in allowed_exts else (".wav" if kind == "audio" else ".mp4" if kind == "video" else ".jpg")
    disk_name = f"{kind}_{uuid.uuid4().hex}{safe_ext}"
    disk_path = os.path.join(dest_dir, disk_name)

    total = 0
    header = b""
    try:
        with open(disk_path, "wb") as out:
            while True:
                chunk = await upload.read(chunk_bytes)
                if not chunk:
                    break
                if not header:
                    header = chunk[:64]
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB).",
                    )
                out.write(chunk)
    except HTTPException:
        if os.path.exists(disk_path):
            try:
                os.remove(disk_path)
            except OSError:
                pass
        raise

    if total == 0:
        if os.path.exists(disk_path):
            os.remove(disk_path)
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    detected_mime = detect_mime_from_header(header)
    # Block clearly executable/HTML payloads regardless of extension
    if header.startswith((b"MZ", b"\x7fELF", b"#!/", b"<!DOCTYPE", b"<html", b"<script")):
        os.remove(disk_path)
        raise HTTPException(status_code=400, detail="Disallowed file content detected.")

    if not _matches_kind(detected_mime, ext, kind):
        os.remove(disk_path)
        raise HTTPException(
            status_code=400,
            detail=f"File content ({detected_mime}) does not match expected {kind} format.",
        )

    return disk_path, display_name, detected_mime, total
