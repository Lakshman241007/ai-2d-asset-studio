"""Minimal Asset domain model foundation (Phase 0, FR-004)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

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
    """Core Asset domain record (full registry UI/service deferred to Phase 2)."""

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

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValidationError("Asset ID cannot be empty.")
        if not self.project_id.strip():
            raise ValidationError("Asset project_id cannot be empty.")
        if not self.name.strip():
            raise ValidationError("Asset name cannot be empty.")
