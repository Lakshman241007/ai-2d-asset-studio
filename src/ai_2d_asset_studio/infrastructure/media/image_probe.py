"""Pillow-backed image probing and bounded derivative thumbnail generation."""

from __future__ import annotations

import os
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from ai_2d_asset_studio.domain.media_metadata import (
    IngestionLimits,
    MediaKind,
    MediaMetadata,
)
from ai_2d_asset_studio.shared.errors import StorageError, ValidationError

SUPPORTED_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
)

_FORMAT_TO_EXTENSIONS: dict[str, frozenset[str]] = {
    "PNG": frozenset({".png"}),
    "JPEG": frozenset({".jpg", ".jpeg"}),
    "WEBP": frozenset({".webp"}),
    "BMP": frozenset({".bmp"}),
    "GIF": frozenset({".gif"}),
    "TIFF": frozenset({".tif", ".tiff"}),
}

_FORMAT_TO_MIME: dict[str, str] = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
    "BMP": "image/bmp",
    "GIF": "image/gif",
    "TIFF": "image/tiff",
}


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    """Result of probing a candidate source file."""

    media_kind: MediaKind
    mime_type: str | None
    metadata: MediaMetadata
    warnings: tuple[str, ...] = ()


class PillowImageAdapter:
    """Read-only image probing and derivative thumbnail writer backed by Pillow."""

    def probe_image(self, source_path: Path, limits: IngestionLimits) -> ProbeOutcome:
        """Validate and extract bounded metadata from an image file."""
        Image.MAX_IMAGE_PIXELS = limits.max_image_pixels
        probe_warnings: list[str] = []

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(source_path) as verify_img:
                    verify_img.verify()

                with Image.open(source_path) as img:
                    detected_format = (img.format or "").upper()
                    if detected_format not in _FORMAT_TO_EXTENSIONS:
                        raise ValidationError(
                            "Unsupported or unrecognized image format "
                            f"'{detected_format or 'unknown'}'."
                        )

                    width, height = img.size
                    if width <= 0 or height <= 0:
                        raise ValidationError("Image has invalid zero or negative dimensions.")
                    if width > limits.max_image_dimension or height > limits.max_image_dimension:
                        raise ValidationError(
                            f"Image dimensions {width}x{height} exceed limit "
                            f"{limits.max_image_dimension}px."
                        )
                    if width * height > limits.max_image_pixels:
                        raise ValidationError(
                            f"Image pixel count ({width * height}) exceeds limit "
                            f"({limits.max_image_pixels})."
                        )

                    color_mode = img.mode
                    has_alpha = ("A" in img.getbands()) or ("transparency" in img.info)
                    is_animated = bool(getattr(img, "is_animated", False))
                    n_frames = int(getattr(img, "n_frames", 1)) if is_animated else 1

                    # Account for EXIF orientation in reported preview dimensions if present
                    exif = img.getexif()
                    orientation = exif.get(274) if exif else None
                    if orientation in (5, 6, 7, 8):
                        width, height = height, width
        except Image.DecompressionBombError as exc:
            raise ValidationError(f"Image exceeds safe pixel-count limit: {exc}") from exc
        except Image.DecompressionBombWarning as exc:
            raise ValidationError(f"Image exceeds safe pixel-count limit: {exc}") from exc
        except UnidentifiedImageError as exc:
            raise ValidationError(f"File is not a valid supported image: {exc}") from exc
        except OSError as exc:
            raise ValidationError(f"Corrupt or unreadable image data: {exc}") from exc

        ext = source_path.suffix.lower()
        expected_exts = _FORMAT_TO_EXTENSIONS[detected_format]
        if ext and ext not in expected_exts:
            probe_warnings.append(
                f"Extension '{ext}' does not match detected image format '{detected_format}'."
            )

        media_kind = MediaKind.ANIMATED_IMAGE if is_animated else MediaKind.IMAGE
        metadata = MediaMetadata(
            width=width,
            height=height,
            color_mode=color_mode,
            has_alpha=has_alpha,
            is_animated=is_animated,
            frame_count=n_frames,
            container_format=detected_format,
        )
        return ProbeOutcome(
            media_kind=media_kind,
            mime_type=_FORMAT_TO_MIME.get(detected_format),
            metadata=metadata,
            warnings=tuple(probe_warnings),
        )

    def generate_thumbnail(
        self,
        source_path: Path,
        dest_path: Path,
        limits: IngestionLimits,
    ) -> None:
        """Generate a bounded, aspect-preserving PNG thumbnail atomically."""
        Image.MAX_IMAGE_PIXELS = limits.max_image_pixels
        dest_path.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp_name = tempfile.mkstemp(
            dir=str(dest_path.parent),
            prefix=f".{dest_path.stem}.",
            suffix=".png.tmp",
        )
        os.close(fd)
        tmp_path = Path(tmp_name)

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(source_path) as raw:
                    if getattr(raw, "is_animated", False):
                        raw.seek(0)
                    oriented = ImageOps.exif_transpose(raw)
                    has_alpha = "A" in oriented.getbands() or "transparency" in oriented.info
                    target_mode = "RGBA" if has_alpha else "RGB"
                    if oriented.mode != target_mode:
                        oriented = oriented.convert(target_mode)
                    oriented.thumbnail(
                        (limits.thumbnail_max_size, limits.thumbnail_max_size),
                        Image.Resampling.LANCZOS,
                    )
                    oriented.save(tmp_path, format="PNG", optimize=True)
            os.replace(tmp_path, dest_path)
        except Exception as exc:
            tmp_path.unlink(missing_ok=True)
            raise StorageError(f"Thumbnail generation failed: {exc}") from exc
