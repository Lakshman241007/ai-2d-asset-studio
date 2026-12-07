"""Tests for Pillow image probing/thumbnails and optional FFprobe video probing."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from ai_2d_asset_studio.domain.media_metadata import IngestionLimits, MediaKind
from ai_2d_asset_studio.infrastructure.media.image_probe import PillowImageAdapter
from ai_2d_asset_studio.infrastructure.media.video_probe import (
    FFprobeVideoAdapter,
    VideoProbeUnavailableError,
)
from ai_2d_asset_studio.shared.errors import ValidationError


@pytest.mark.parametrize(
    ("ext", "fmt", "mode", "expected_alpha"),
    [
        (".png", "PNG", "RGBA", True),
        (".jpg", "JPEG", "RGB", False),
        (".webp", "WEBP", "RGBA", True),
        (".bmp", "BMP", "RGB", False),
        (".tiff", "TIFF", "RGBA", True),
    ],
)
def test_pillow_probe_and_thumbnail_for_supported_formats(
    tmp_path: Path, ext: str, fmt: str, mode: str, expected_alpha: bool
) -> None:
    src = tmp_path / f"sample{ext}"
    Image.new(mode, (800, 400), (120, 40, 200, 128) if expected_alpha else (120, 40, 200)).save(
        src, format=fmt
    )
    original_bytes = src.read_bytes()

    adapter = PillowImageAdapter()
    limits = IngestionLimits(thumbnail_max_size=256)
    outcome = adapter.probe_image(src, limits)

    assert outcome.media_kind == MediaKind.IMAGE
    assert outcome.metadata.width == 800
    assert outcome.metadata.height == 400
    assert outcome.metadata.has_alpha is expected_alpha
    assert outcome.warnings == ()

    thumb = tmp_path / "thumb.png"
    adapter.generate_thumbnail(src, thumb, limits)
    assert thumb.is_file()
    with Image.open(thumb) as timg:
        assert timg.size == (256, 128)  # Aspect ratio preserved (2:1)

    # Original source remains byte-for-byte unchanged
    assert src.read_bytes() == original_bytes


def test_pillow_probe_animated_gif_and_mislabeled_file(tmp_path: Path) -> None:
    gif_path = tmp_path / "anim.gif"
    f1 = Image.new("RGB", (64, 64), color=(255, 0, 0))
    f2 = Image.new("RGB", (64, 64), color=(0, 255, 0))
    f1.save(gif_path, format="GIF", save_all=True, append_images=[f2], duration=100, loop=0)

    adapter = PillowImageAdapter()
    limits = IngestionLimits()
    gif_outcome = adapter.probe_image(gif_path, limits)
    assert gif_outcome.media_kind == MediaKind.ANIMATED_IMAGE
    assert gif_outcome.metadata.is_animated is True
    assert gif_outcome.metadata.frame_count == 2

    # Mislabeled: JPEG content saved with .png extension -> warning
    mislabeled = tmp_path / "actually_jpeg.png"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(mislabeled, format="JPEG")
    mis_outcome = adapter.probe_image(mislabeled, limits)
    assert len(mis_outcome.warnings) == 1
    assert "does not match" in mis_outcome.warnings[0]


def test_pillow_probe_rejects_corrupt_and_oversized_images(tmp_path: Path) -> None:
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not-a-real-png")

    adapter = PillowImageAdapter()
    with pytest.raises(ValidationError):
        adapter.probe_image(corrupt, IngestionLimits())

    big = tmp_path / "too_wide.png"
    Image.new("RGB", (128, 128)).save(big, format="PNG")
    tight_limits = IngestionLimits(max_image_dimension=64)
    with pytest.raises(ValidationError, match="exceed limit"):
        adapter.probe_image(big, tight_limits)


def test_ffprobe_absent_timeout_malformed_and_valid_mock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video_file = tmp_path / "clip.mp4"
    video_file.write_bytes(b"dummy-mp4-bytes")
    adapter = FFprobeVideoAdapter()
    limits = IngestionLimits()

    # 1. FFprobe absent
    def _which_none(_name: str) -> str | None:
        return None

    def _which_ffprobe(_name: str) -> str | None:
        return "ffprobe"

    monkeypatch.setattr("shutil.which", _which_none)
    assert not adapter.is_available()
    with pytest.raises(VideoProbeUnavailableError):
        adapter.probe_video(video_file, limits)

    # 2. FFprobe present -> timeout
    monkeypatch.setattr("shutil.which", _which_ffprobe)

    def _raise_timeout(*_args: object, **_kwargs: object) -> object:
        raise subprocess.TimeoutExpired(cmd="ffprobe", timeout=15)

    monkeypatch.setattr(subprocess, "run", _raise_timeout)
    with pytest.raises(ValidationError, match="timed out"):
        adapter.probe_video(video_file, limits)

    # 3. Malformed JSON output
    def _run_bad_json(
        cmd: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=b"{bad-json", stderr=b""
        )

    monkeypatch.setattr(subprocess, "run", _run_bad_json)
    with pytest.raises(ValidationError, match="malformed JSON"):
        adapter.probe_video(video_file, limits)

    # 4. Valid probe output
    valid_json = json.dumps(
        {
            "format": {"format_name": "mov,mp4,m4a,3gp,3g2,mj2", "duration": "4.5"},
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": 1920,
                    "height": 1080,
                    "avg_frame_rate": "24000/1001",
                    "nb_frames": "108",
                },
                {"codec_type": "audio", "codec_name": "aac"},
            ],
        }
    ).encode("utf-8")

    def _run_valid_json(
        cmd: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=valid_json, stderr=b""
        )

    monkeypatch.setattr(subprocess, "run", _run_valid_json)
    outcome = adapter.probe_video(video_file, limits)
    assert outcome.media_kind == MediaKind.VIDEO
    assert outcome.metadata.width == 1920
    assert outcome.metadata.height == 1080
    assert outcome.metadata.duration_ms == 4500
    assert outcome.metadata.fps_numerator == 24000
    assert outcome.metadata.fps_denominator == 1001
    assert outcome.metadata.video_codec == "h264"
    assert outcome.metadata.audio_codec == "aac"

    # 5. Non-zero exit code with long stderr -> sanitized and truncated
    long_stderr = b"error line\n   detail   " + (b"x" * 500)

    def _run_nonzero(
        cmd: list[str], **_kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(
            args=cmd, returncode=1, stdout=b"", stderr=long_stderr
        )

    monkeypatch.setattr(subprocess, "run", _run_nonzero)
    with pytest.raises(ValidationError) as err_info:
        adapter.probe_video(video_file, limits)
    assert "\n" not in str(err_info.value)
    assert str(err_info.value).endswith("...")

    # 6. Stdout exceeding probe_output_cap_bytes
    tiny_cap = IngestionLimits(probe_output_cap_bytes=32)
    monkeypatch.setattr(subprocess, "run", _run_valid_json)
    with pytest.raises(ValidationError, match="size cap"):
        adapter.probe_video(video_file, tiny_cap)

    # 7. Path with spaces and special characters passed cleanly via argument array
    spaced_video = tmp_path / "my clip (v1) [final].mp4"
    spaced_video.write_bytes(b"dummy-mp4-bytes")
    captured_cmds: list[list[str]] = []

    def _capture_run(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[bytes]:
        captured_cmds.append(cmd)
        return subprocess.CompletedProcess(
            args=cmd, returncode=0, stdout=valid_json, stderr=b""
        )

    monkeypatch.setattr(subprocess, "run", _capture_run)
    spaced_outcome = adapter.probe_video(spaced_video, limits)
    assert spaced_outcome.media_kind == MediaKind.VIDEO
    assert captured_cmds[0][-1] == str(spaced_video)
