"""Audio preprocessing, PyAV/ffmpeg extraction, VAD, and signal quality assessment."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any, Dict, List, Tuple

import numpy as np


class AudioDecodeError(RuntimeError):
    """Raised when an audio file or track cannot be decoded."""


def extract_audio_from_video(video_path: str, output_wav_path: str, target_sr: int = 16000) -> bool:
    """Extract 16kHz mono PCM WAV from a video container.

    Uses ffmpeg when installed, otherwise falls back to pure-Python PyAV (`av`).
    Returns True only when a non-empty valid audio stream was extracted.
    """
    if shutil.which("ffmpeg"):
        try:
            cmd = [
                "ffmpeg", "-y", "-i", video_path,
                "-vn", "-acodec", "pcm_s16le", "-ar", str(target_sr), "-ac", "1",
                output_wav_path,
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            if res.returncode == 0 and os.path.exists(output_wav_path) and os.path.getsize(output_wav_path) > 1024:
                return True
        except Exception:
            pass

    # Pure-Python PyAV fallback (works without global ffmpeg)
    try:
        import av
        import soundfile as sf

        container = av.open(video_path)
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            container.close()
            return False

        resampler = av.AudioResampler(format="flt", layout="mono", rate=target_sr)
        chunks: List[np.ndarray] = []
        for frame in container.decode(audio_streams[0]):
            resampled_frames = resampler.resample(frame)
            if not isinstance(resampled_frames, list):
                resampled_frames = [resampled_frames]
            for rf in resampled_frames:
                arr = rf.to_ndarray()
                chunks.append(arr.reshape(-1).astype(np.float32))
        container.close()

        if not chunks:
            return False

        waveform = np.concatenate(chunks, axis=0)
        if waveform.size < int(0.2 * target_sr):
            return False

        sf.write(output_wav_path, waveform, target_sr, subtype="PCM_16")
        return os.path.exists(output_wav_path) and os.path.getsize(output_wav_path) > 1024
    except Exception:
        return False


def compute_audio_quality(waveform: np.ndarray, sr: int = 16000) -> Dict[str, Any]:
    """Compute objective signal quality & acoustic indicators (not deepfake verdicts)."""
    if waveform.size == 0:
        return {
            "rms_db": -96.0,
            "peak": 0.0,
            "clipping_ratio": 0.0,
            "snr_estimate_db": 0.0,
            "speech_activity_ratio": 0.0,
            "spectral_flatness_mean": 0.0,
            "high_freq_energy_ratio": 0.0,
            "quality_status": "empty",
        }

    rms = float(np.sqrt(np.mean(waveform ** 2)) + 1e-12)
    rms_db = round(float(20.0 * np.log10(rms)), 2)
    peak = round(float(np.max(np.abs(waveform))), 4)
    clipping_ratio = round(float(np.mean(np.abs(waveform) >= 0.99)), 4)

    # Frame energy VAD (30 ms window, 10 ms hop)
    frame_len = max(1, int(0.03 * sr))
    hop_len = max(1, int(0.01 * sr))
    if waveform.size >= frame_len:
        num_frames = 1 + (waveform.size - frame_len) // hop_len
        energies = np.array(
            [np.mean(waveform[i * hop_len : i * hop_len + frame_len] ** 2) for i in range(num_frames)],
            dtype=np.float32,
        )
        noise_floor = float(np.percentile(energies, 15)) + 1e-12
        signal_level = float(np.percentile(energies, 90)) + 1e-12
        snr_est = round(float(10.0 * np.log10(signal_level / noise_floor)), 2)
        threshold = max(1e-5, float(np.mean(energies)) * 0.15)
        speech_ratio = float(np.mean(energies > threshold))
    else:
        snr_est = 0.0
        speech_ratio = 1.0 if rms > 1e-3 else 0.0

    # Spectral flatness & high-frequency ratio (indicative of codec roll-off or vocoder artifacts)
    try:
        import librosa

        flatness = librosa.feature.spectral_flatness(y=waveform)
        spectral_flatness = round(float(np.mean(flatness)), 4)

        spec = np.abs(np.fft.rfft(waveform)) ** 2
        freqs = np.fft.rfftfreq(waveform.size, d=1.0 / sr)
        total_e = float(np.sum(spec)) + 1e-12
        high_e = float(np.sum(spec[freqs >= 4000.0]))
        high_freq_ratio = round(high_e / total_e, 4)
    except Exception:
        spectral_flatness = 0.0
        high_freq_ratio = 0.0

    if rms < 1e-4 or speech_ratio < 0.05:
        quality_status = "low_signal"
    elif snr_est < 6.0:
        quality_status = "noisy"
    elif clipping_ratio > 0.02:
        quality_status = "clipped"
    else:
        quality_status = "good"

    return {
        "rms_db": rms_db,
        "peak": peak,
        "clipping_ratio": clipping_ratio,
        "snr_estimate_db": max(0.0, snr_est),
        "speech_activity_ratio": round(max(0.0, min(1.0, speech_ratio)), 3),
        "spectral_flatness_mean": spectral_flatness,
        "high_freq_energy_ratio": high_freq_ratio,
        "quality_status": quality_status,
    }


def load_and_preprocess_audio(
    audio_path: str,
    target_sr: int = 16000,
    max_duration_sec: float = 180.0,
) -> Tuple[np.ndarray, float, Dict[str, Any]]:
    """Decode audio file to mono float32 waveform at target_sr and compute signal quality.

    Tries soundfile first, then PyAV (for mp3/m4a/aac/webm), then librosa.
    Raises AudioDecodeError rather than returning fake silent data.
    """
    data: np.ndarray | None = None
    sr: int = target_sr

    # 1) soundfile (WAV/FLAC/OGG)
    try:
        import soundfile as sf

        raw, file_sr = sf.read(audio_path, always_2d=False)
        arr = np.asarray(raw, dtype=np.float32)
        if arr.ndim > 1:
            arr = np.mean(arr, axis=1)
        data, sr = arr, int(file_sr)
    except Exception:
        data = None

    # 2) PyAV fallback (MP3, M4A, AAC, WebM, Opus)
    if data is None:
        try:
            import av

            container = av.open(audio_path)
            streams = [s for s in container.streams if s.type == "audio"]
            if not streams:
                container.close()
                raise AudioDecodeError("No audio stream found in file.")
            resampler = av.AudioResampler(format="flt", layout="mono", rate=target_sr)
            chunks: List[np.ndarray] = []
            for frame in container.decode(streams[0]):
                out_frames = resampler.resample(frame)
                if not isinstance(out_frames, list):
                    out_frames = [out_frames]
                for rf in out_frames:
                    chunks.append(rf.to_ndarray().reshape(-1).astype(np.float32))
            container.close()
            if chunks:
                data = np.concatenate(chunks, axis=0)
                sr = target_sr
        except AudioDecodeError:
            raise
        except Exception:
            data = None

    # 3) librosa fallback
    if data is None:
        try:
            import librosa

            arr, file_sr = librosa.load(audio_path, sr=target_sr, mono=True, duration=max_duration_sec)
            data, sr = arr.astype(np.float32), target_sr
        except Exception as exc:
            raise AudioDecodeError(f"Unable to decode audio file: {exc}") from exc

    if data is None or data.size == 0:
        raise AudioDecodeError("Decoded audio stream is empty.")

    if sr != target_sr:
        import librosa

        data = librosa.resample(data, orig_sr=sr, target_sr=target_sr).astype(np.float32)

    max_samples = int(max_duration_sec * target_sr)
    if data.size > max_samples:
        data = data[:max_samples]

    duration = round(float(data.size) / target_sr, 2)
    quality = compute_audio_quality(data, target_sr)
    return data, duration, quality


def segment_audio_waveform(
    waveform: np.ndarray,
    sr: int = 16000,
    segment_dur: float = 3.0,
    step_dur: float = 1.5,
    max_segments: int = 40,
) -> List[Dict[str, Any]]:
    """Split waveform into overlapping windows for temporal deepfake analysis."""
    segment_samples = int(segment_dur * sr)
    step_samples = int(step_dur * sr)
    total_samples = waveform.size

    if total_samples == 0:
        return []

    segments: List[Dict[str, Any]] = []
    if total_samples <= segment_samples:
        padded = np.pad(waveform, (0, segment_samples - total_samples), mode="constant")
        rms = float(np.sqrt(np.mean(waveform ** 2)) + 1e-12)
        segments.append(
            {
                "start_sec": 0.0,
                "end_sec": round(total_samples / sr, 2),
                "timestamp_str": "00:00",
                "samples": padded,
                "energy_rms": round(rms, 5),
                "is_speech_active": rms > 0.004,
            }
        )
        return segments

    # Dynamically widen hop for very long audio to respect max_segments
    estimated = 1 + max(0, (total_samples - segment_samples) // step_samples)
    if estimated > max_segments:
        step_samples = max(step_samples, (total_samples - segment_samples) // max(1, max_segments - 1))

    for start_idx in range(0, total_samples - segment_samples + 1, step_samples):
        if len(segments) >= max_segments:
            break
        end_idx = start_idx + segment_samples
        chunk = waveform[start_idx:end_idx]
        start_sec = start_idx / sr
        minutes = int(start_sec // 60)
        seconds = int(start_sec % 60)
        rms = float(np.sqrt(np.mean(chunk ** 2)) + 1e-12)
        segments.append(
            {
                "start_sec": round(start_sec, 2),
                "end_sec": round(end_idx / sr, 2),
                "timestamp_str": f"{minutes:02d}:{seconds:02d}",
                "samples": chunk,
                "energy_rms": round(rms, 5),
                "is_speech_active": rms > 0.004,
            }
        )

    return segments
