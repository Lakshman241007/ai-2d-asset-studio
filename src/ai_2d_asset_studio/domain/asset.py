"""Asset domain model and lifecycle enums (Phase 0/1 preserved, extended in Phase 2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import PurePosixPath

from ai_2d_asset_studio.domain.media_metadata import (
    ImportStatus,
    MediaKind,
    MediaMetadata,
    PreviewStatus,
)
from ai_2d_asset_studio.domain.project import utc_now
from ai_2d_asset_studio.shared.errors import ValidationError


class AssetCategory(StrEnum):
    """Supported asset categories."""

    CHARACTER = "characters"
    BUILDING = "buildings"
    ENVIRONMENT = "environment"
    TERRAIN = "terrain"
    EFFECT = "effects"
    ITEM = "items"
    UI = "ui"


class AssetStatus(StrEnum):
    """Asset lifecycle statuses."""

    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    ARCHIVED = "archived"


@dataclass(slots=True)
class Asset:
    """Core Asset domain record with Phase 2 source media provenance and metadata."""

    id: str
    project_id: str
    name: str
    category: AssetCategory
    status: AssetStatus = AssetStatus.DRAFT
    art_style_profile_id: str | None = None
    perspective_profile_id: str | None = None
    source_media_ids: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    # Phase 2 source ingestion & metadata fields
    original_filename: str = ""
    managed_relative_path: str = ""
    media_kind: MediaKind = MediaKind.UNKNOWN
    extension: str = ""
    mime_type: str | None = None
    byte_size: int = 0
    sha256: str = ""
    metadata: MediaMetadata = field(default_factory=MediaMetadata)
    import_status: ImportStatus = ImportStatus.AVAILABLE
    preview_status: PreviewStatus = PreviewStatus.PENDING
    warnings: tuple[str, ...] = ()
    error_summary: str | None = None
    imported_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValidationError("Asset ID cannot be empty.")
        if not self.project_id.strip():
            raise ValidationError("Asset project_id cannot be empty.")
        if not self.name.strip():
            raise ValidationError("Asset name cannot be empty.")
        if self.byte_size < 0:
            raise ValidationError("Asset byte_size cannot be negative.")
        if self.managed_relative_path:
            if (
                self.managed_relative_path.startswith(("/", "\\"))
                or ":" in self.managed_relative_path
            ):
                raise ValidationError("managed_relative_path must be a relative path.")
            parts = PurePosixPath(self.managed_relative_path.replace("\\", "/")).parts
            if ".." in parts:
                raise ValidationError("managed_relative_path cannot contain '..'.")
