"""Application service for querying assets and checking storage consistency."""

from __future__ import annotations

import logging
from pathlib import Path

from ai_2d_asset_studio.domain.asset import Asset, AssetCategory
from ai_2d_asset_studio.domain.media_metadata import (
    ImportStatus,
    IngestionLimits,
    MediaKind,
    PreviewStatus,
)
from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.infrastructure.asset_repository import SqliteAssetRepository
from ai_2d_asset_studio.infrastructure.database import ensure_database_up_to_date
from ai_2d_asset_studio.infrastructure.managed_asset_storage import (
    ConsistencyReport,
    ManagedAssetStorage,
    resolve_managed_path,
)
from ai_2d_asset_studio.infrastructure.media.image_probe import PillowImageAdapter
from ai_2d_asset_studio.infrastructure.project_storage import PROJECT_DB_RELATIVE_PATH
from ai_2d_asset_studio.infrastructure.thumbnail_cache import ThumbnailCache
from ai_2d_asset_studio.shared.errors import StorageError, ValidationError

logger = logging.getLogger(__name__)


class AssetService:
    """Provides read/query, consistency scan, and path-resolution operations for project assets."""

    def __init__(
        self,
        repository: SqliteAssetRepository | None = None,
        storage: ManagedAssetStorage | None = None,
        thumbnail_cache: ThumbnailCache | None = None,
        image_adapter: PillowImageAdapter | None = None,
        limits: IngestionLimits | None = None,
    ) -> None:
        self._repository = repository or SqliteAssetRepository()
        self._storage = storage or ManagedAssetStorage()
        self._thumbnail_cache = thumbnail_cache or ThumbnailCache()
        self._image_adapter = image_adapter or PillowImageAdapter()
        self._limits = limits or IngestionLimits()

    def list_assets(
        self,
        project: Project,
        *,
        search: str = "",
        media_kind: MediaKind | None = None,
        category: AssetCategory | None = None,
        import_status: ImportStatus | None = None,
        sort_by: str = "imported_at",
        sort_desc: bool = True,
        limit: int = 500,
        offset: int = 0,
    ) -> list[Asset]:
        """List project assets with search, filters, and allowlisted sorting."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)
        return self._repository.list_assets(
            db_path,
            project.id,
            search=search,
            media_kind=media_kind,
            category=category,
            import_status=import_status,
            sort_by=sort_by,
            sort_desc=sort_desc,
            limit=limit,
            offset=offset,
        )

    def count_assets(
        self,
        project: Project,
        *,
        search: str = "",
        media_kind: MediaKind | None = None,
        category: AssetCategory | None = None,
        import_status: ImportStatus | None = None,
    ) -> int:
        """Count matching assets in the project."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)
        return self._repository.count_assets(
            db_path,
            project.id,
            search=search,
            media_kind=media_kind,
            category=category,
            import_status=import_status,
        )

    def get_asset(self, project: Project, asset_id: str) -> Asset | None:
        """Fetch a single asset by ID."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)
        return self._repository.get_by_id(db_path, asset_id)

    def resolve_source_path(self, project: Project, asset: Asset) -> Path | None:
        """Safely resolve an asset's managed original path if it exists on disk."""
        if not asset.managed_relative_path:
            return None
        try:
            resolved = resolve_managed_path(project.root_path, asset.managed_relative_path)
        except ValidationError:
            return None
        return resolved if resolved.is_file() else None

    def resolve_thumbnail_path(self, project: Project, asset: Asset) -> Path | None:
        """Resolve an existing thumbnail derivative file if present."""
        return self._thumbnail_cache.resolve_existing_thumbnail(project.root_path, asset.id)

    def scan_consistency(self, project: Project, *, mark_missing: bool = True) -> ConsistencyReport:
        """Non-destructively scan project storage for missing sources, staging, and orphans."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)
        assets = self._repository.list_assets(db_path, project.id, limit=10_000)
        report = self._storage.scan_consistency(project.root_path, assets)

        if mark_missing and report.missing_asset_ids:
            missing_set = set(report.missing_asset_ids)
            for asset in assets:
                if asset.id in missing_set and asset.import_status != ImportStatus.MISSING:
                    self._repository.mark_import_status(
                        db_path,
                        asset.id,
                        ImportStatus.MISSING,
                        "Managed source file is missing from project storage.",
                    )
                elif asset.id not in missing_set and asset.import_status == ImportStatus.MISSING:
                    self._repository.mark_import_status(
                        db_path,
                        asset.id,
                        ImportStatus.AVAILABLE,
                        None,
                    )

        if report.has_issues:
            logger.warning(
                "Storage consistency scan for '%s': missing=%d, staging=%d, orphans=%d",
                project.name,
                len(report.missing_asset_ids),
                len(report.staging_remnants),
                len(report.orphan_originals),
            )
        return report

    def regenerate_thumbnail(self, project: Project, asset_id: str) -> Asset:
        """Non-destructively regenerate an image asset's thumbnail from its managed original."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)

        asset = self._repository.get_by_id(db_path, asset_id)
        if asset is None or asset.project_id != project.id:
            raise ValidationError(f"Asset '{asset_id}' not found in active project.")

        if asset.media_kind not in {MediaKind.IMAGE, MediaKind.ANIMATED_IMAGE}:
            raise ValidationError("Thumbnail regeneration is only supported for image assets.")

        source_abs = self.resolve_source_path(project, asset)
        if source_abs is None:
            self._repository.mark_import_status(
                db_path,
                asset.id,
                ImportStatus.MISSING,
                "Managed source file is missing from project storage.",
            )
            raise StorageError("Cannot regenerate thumbnail: managed source file is missing.")

        thumb_rel = self._thumbnail_cache.thumbnail_relative_path(asset.id, ".png")
        thumb_abs = resolve_managed_path(project.root_path, thumb_rel)
        try:
            self._image_adapter.generate_thumbnail(source_abs, thumb_abs, self._limits)
        except Exception as exc:
            self._repository.update_preview_status(
                db_path,
                asset.id,
                PreviewStatus.FAILED,
                f"Thumbnail generation failed: {exc}",
            )
            raise StorageError(f"Thumbnail regeneration failed: {exc}") from exc

        self._repository.update_preview_status(
            db_path, asset.id, PreviewStatus.READY, clear_error=True
        )
        asset.preview_status = PreviewStatus.READY
        asset.error_summary = None
        return asset
