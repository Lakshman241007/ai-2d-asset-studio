"""Optional FFprobe video metadata adapter (no frame extraction in Phase 2)."""

from __future__ import annotations

import json
import mimetypes
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ai_2d_asset_studio.domain.media_metadata import (
    IngestionLimits,
    MediaKind,
    MediaMetadata,
)
from ai_2d_asset_studio.infrastructure.media.image_probe import ProbeOutcome
from ai_2d_asset_studio.shared.errors import StudioError, ValidationError

SUPPORTED_VIDEO_EXTENSIONS: frozenset[str] = frozenset(
    {".mp4", ".mov", ".webm", ".avi", ".mkv"}
)


class VideoProbeUnavailableError(StudioError):
    """Raised when FFprobe is not installed or unavailable on PATH."""


def _sanitize_stderr(raw: bytes, max_chars: int = 300) -> str:
    text = raw.decode("utf-8", errors="replace").strip()
    cleaned = " ".join(text.split())
    if len(cleaned) > max_chars:
        return cleaned[:max_chars] + "..."
    return cleaned


def _parse_rational_fps(raw_rate: Any) -> tuple[int | None, int | None]:
    if not isinstance(raw_rate, str) or "/" not in raw_rate:
        return None, None
    parts = raw_rate.split("/", 1)
    try:
        num = int(parts[0])
        den = int(parts[1])
    except ValueError:
        return None, None
    if num <= 0 or den <= 0:
        return None, None
    return num, den


class FFprobeVideoAdapter:
    """Safely probes video container/stream metadata via optional local FFprobe."""

    def is_available(self) -> bool:
        """Return True if ffprobe is discoverable on PATH."""
        return shutil.which("ffprobe") is not None

    def probe_video(self, source_path: Path, limits: IngestionLimits) -> ProbeOutcome:
        """Probe video metadata using an argument array, timeout, and output size cap."""
        ffprobe_exe = shutil.which("ffprobe")
        if ffprobe_exe is None:
            raise VideoProbeUnavailableError(
                "FFprobe is not installed or not on PATH. "
                "Image importing remains available, but video metadata probing "
                "requires FFmpeg/FFprobe."
            )

        cmd = [
            ffprobe_exe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(source_path),
        ]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                timeout=limits.ffprobe_timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValidationError(
                f"Video probe timed out after {limits.ffprobe_timeout_seconds:.0f}s."
            ) from exc
        except OSError as exc:
            raise ValidationError(f"Failed to execute FFprobe: {exc}") from exc

        if proc.returncode != 0:
            err_msg = _sanitize_stderr(proc.stderr)
            raise ValidationError(
                f"FFprobe could not read video file{': ' + err_msg if err_msg else '.'}"
            )

        if len(proc.stdout) > limits.probe_output_cap_bytes:
            raise ValidationError("FFprobe metadata output exceeded safety size cap.")

        try:
            payload = json.loads(proc.stdout.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError(f"FFprobe returned malformed JSON metadata: {exc}") from exc

        if not isinstance(payload, dict):
            raise ValidationError("FFprobe returned unexpected metadata structure.")

        fmt = payload.get("format")
        streams = payload.get("streams")
        if not isinstance(fmt, dict) or not isinstance(streams, list):
            raise ValidationError("Video file is missing required format or stream metadata.")

        video_stream = next(
            (s for s in streams if isinstance(s, dict) and s.get("codec_type") == "video"),
            None,
        )
        if video_stream is None:
            raise ValidationError("Media file contains no video stream.")

        audio_stream = next(
            (s for s in streams if isinstance(s, dict) and s.get("codec_type") == "audio"),
            None,
        )

        duration_ms: int | None = None
        raw_duration = fmt.get("duration") or video_stream.get("duration")
        if raw_duration is not None:
            try:
                dur_float = float(raw_duration)
                if dur_float >= 0:
                    duration_ms = int(round(dur_float * 1000))
            except (TypeError, ValueError):
                duration_ms = None

        if duration_ms is not None and duration_ms > limits.max_video_duration_ms:
            raise ValidationError(
                f"Video duration ({duration_ms / 1000:.1f}s) exceeds maximum allowed limit."
            )

        width = _opt_pos_int(video_stream.get("width"))
        height = _opt_pos_int(video_stream.get("height"))
        if width is not None and width > limits.max_image_dimension:
            raise ValidationError(f"Video width {width} exceeds dimension limit.")
        if height is not None and height > limits.max_image_dimension:
            raise ValidationError(f"Video height {height} exceeds dimension limit.")

        fps_num, fps_den = _parse_rational_fps(
            video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
        )
        frame_count = _opt_pos_int(video_stream.get("nb_frames"))

        container_format = (
            str(fmt["format_name"]) if isinstance(fmt.get("format_name"), str) else None
        )
        video_codec = (
            str(video_stream["codec_name"])
            if isinstance(video_stream.get("codec_name"), str)
            else None
        )
        audio_codec = (
            str(audio_stream["codec_name"])
            if audio_stream is not None and isinstance(audio_stream.get("codec_name"), str)
            else None
        )

        mime_type, _ = mimetypes.guess_type(str(source_path))
        metadata = MediaMetadata(
            width=width,
            height=height,
            duration_ms=duration_ms,
            frame_count=frame_count,
            fps_numerator=fps_num,
            fps_denominator=fps_den,
            container_format=container_format,
            video_codec=video_codec,
            audio_codec=audio_codec,
        )
        return ProbeOutcome(
            media_kind=MediaKind.VIDEO,
            mime_type=mime_type,
            metadata=metadata,
            warnings=(),
        )


def _opt_pos_int(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        parsed = int(val)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None
