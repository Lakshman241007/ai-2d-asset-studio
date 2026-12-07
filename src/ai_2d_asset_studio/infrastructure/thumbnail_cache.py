"""Derived thumbnail cache path management."""

from __future__ import annotations

from pathlib import Path

from ai_2d_asset_studio.infrastructure.managed_asset_storage import (
    THUMBNAILS_REL_DIR,
    resolve_managed_path,
)

THUMBNAIL_PROFILE_VERSION = "v1"


class ThumbnailCache:
    """Manages versioned thumbnail derivative paths inside assets/thumbnails/."""

    def __init__(self, profile_version: str = THUMBNAIL_PROFILE_VERSION) -> None:
        self._profile_version = profile_version

    @property
    def profile_version(self) -> str:
        """Return the active thumbnail algorithm/profile version."""
        return self._profile_version

    def thumbnail_relative_path(self, asset_id: str, ext: str = ".png") -> str:
        """Return the project-relative path for an asset's thumbnail."""
        return (THUMBNAILS_REL_DIR / f"{asset_id}_{self._profile_version}{ext}").as_posix()

    def resolve_existing_thumbnail(self, project_root: Path, asset_id: str) -> Path | None:
        """Return an existing thumbnail file for asset_id, or None."""
        for ext in (".png", ".jpg"):
            rel = self.thumbnail_relative_path(asset_id, ext)
            candidate = resolve_managed_path(project_root, rel)
            if candidate.is_file():
                return candidate
        return None
