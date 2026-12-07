"""Typed media metadata, status enums, and ingestion safety limits (Qt-independent)."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import StrEnum

from ai_2d_asset_studio.shared.errors import ValidationError


class MediaKind(StrEnum):
    """High-level media classification."""

    IMAGE = "image"
    ANIMATED_IMAGE = "animated_image"
    VIDEO = "video"
    UNKNOWN = "unknown"


class ImportStatus(StrEnum):
    """Availability of the project-managed source file."""

    AVAILABLE = "available"
    MISSING = "missing"
    FAILED = "failed"


class PreviewStatus(StrEnum):
    """Lifecycle status of the derived thumbnail/preview."""

    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    NOT_SUPPORTED = "not_supported"


@dataclass(frozen=True, slots=True)
class IngestionLimits:
    """Configurable safety bounds for media probing, copying, and thumbnails."""

    max_file_size_bytes: int = 2 * 1024 * 1024 * 1024  # 2 GiB
    max_image_dimension: int = 32_768
    max_image_pixels: int = 200_000_000  # 200 MP
    max_video_duration_ms: int = 2 * 60 * 60 * 1000  # 2 hours
    ffprobe_timeout_seconds: float = 15.0
    probe_output_cap_bytes: int = 2 * 1024 * 1024  # 2 MiB
    thumbnail_max_size: int = 512
    chunk_size_bytes: int = 2 * 1024 * 1024  # 2 MiB
    max_metadata_json_bytes: int = 16 * 1024

    def __post_init__(self) -> None:
        if self.max_file_size_bytes <= 0:
            raise ValidationError("max_file_size_bytes must be positive.")
        if self.max_image_dimension <= 0 or self.max_image_pixels <= 0:
            raise ValidationError("Image dimension and pixel limits must be positive.")
        if self.max_video_duration_ms <= 0:
            raise ValidationError("max_video_duration_ms must be positive.")
        if self.ffprobe_timeout_seconds <= 0:
            raise ValidationError("ffprobe_timeout_seconds must be positive.")
        if self.thumbnail_max_size < 16 or self.thumbnail_max_size > 2048:
            raise ValidationError("thumbnail_max_size must be between 16 and 2048.")
        if self.chunk_size_bytes < 4096:
            raise ValidationError("chunk_size_bytes must be at least 4096.")


@dataclass(frozen=True, slots=True)
class MediaMetadata:
    """Immutable, nullable media properties discovered by a probe."""

    width: int | None = None
    height: int | None = None
    color_mode: str | None = None
    has_alpha: bool | None = None
    is_animated: bool | None = None
    duration_ms: int | None = None
    frame_count: int | None = None
    fps_numerator: int | None = None
    fps_denominator: int | None = None
    container_format: str | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    extra_json: str = "{}"

    def __post_init__(self) -> None:
        if self.width is not None and self.width <= 0:
            raise ValidationError("Media width must be positive when set.")
        if self.height is not None and self.height <= 0:
            raise ValidationError("Media height must be positive when set.")
        if self.duration_ms is not None and self.duration_ms < 0:
            raise ValidationError("Media duration_ms cannot be negative.")
        if self.frame_count is not None and self.frame_count < 0:
            raise ValidationError("Media frame_count cannot be negative.")
        if self.fps_denominator is not None and self.fps_denominator <= 0:
            raise ValidationError("Media fps_denominator must be positive when set.")

    @property
    def fps_display(self) -> str | None:
        """Return a human-readable FPS string if rational FPS is known."""
        if self.fps_numerator is None or self.fps_denominator is None:
            return None
        fps = self.fps_numerator / self.fps_denominator
        return f"{fps:.2f}".rstrip("0").rstrip(".")


def sanitize_display_filename(filename: str) -> str:
    """Normalize and strip control characters from an untrusted display filename."""
    normalized = unicodedata.normalize("NFC", filename)
    cleaned = "".join(ch for ch in normalized if ord(ch) >= 32 and ch != "\x7f").strip()
    return cleaned or "unnamed"
