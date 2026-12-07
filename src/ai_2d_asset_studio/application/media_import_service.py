"""Staged media import orchestration with validation, deduplication, and job integration."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.domain.asset import Asset, AssetCategory
from ai_2d_asset_studio.domain.job import JobRecord
from ai_2d_asset_studio.domain.media_metadata import (
    ImportStatus,
    IngestionLimits,
    MediaKind,
    MediaMetadata,
    PreviewStatus,
    sanitize_display_filename,
)
from ai_2d_asset_studio.domain.project import Project, utc_now
from ai_2d_asset_studio.infrastructure.asset_repository import SqliteAssetRepository
from ai_2d_asset_studio.infrastructure.database import ensure_database_up_to_date
from ai_2d_asset_studio.infrastructure.job_runner import JobCancelledException, JobContext
from ai_2d_asset_studio.infrastructure.managed_asset_storage import (
    ManagedAssetStorage,
    resolve_managed_path,
    sanitize_extension,
)
from ai_2d_asset_studio.infrastructure.media import (
    SUPPORTED_IMAGE_EXTENSIONS,
    SUPPORTED_VIDEO_EXTENSIONS,
    FFprobeVideoAdapter,
    PillowImageAdapter,
)
from ai_2d_asset_studio.infrastructure.media.video_probe import VideoProbeUnavailableError
from ai_2d_asset_studio.infrastructure.project_storage import PROJECT_DB_RELATIVE_PATH
from ai_2d_asset_studio.infrastructure.thumbnail_cache import ThumbnailCache
from ai_2d_asset_studio.shared.errors import DuplicateAssetError, StorageError, ValidationError

logger = logging.getLogger(__name__)


class ImportDecision(StrEnum):
    """Pre-import validation outcome for a single candidate file."""

    ACCEPTED = "accepted"
    WARNING = "warning"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"


@dataclass(frozen=True, slots=True)
class ImportCandidate:
    """Validated candidate produced during pre-import probing."""

    source_path: Path
    original_filename: str
    decision: ImportDecision
    reason: str
    media_kind: MediaKind = MediaKind.UNKNOWN
    byte_size: int = 0
    sha256: str = ""
    mime_type: str | None = None
    metadata: MediaMetadata = MediaMetadata()
    warnings: tuple[str, ...] = ()
    duplicate_asset_id: str | None = None

    @property
    def is_importable(self) -> bool:
        """Return True if this candidate can proceed to staged copy."""
        return self.decision in {ImportDecision.ACCEPTED, ImportDecision.WARNING}


@dataclass(frozen=True, slots=True)
class ImportSummary:
    """Aggregated pre-import validation summary."""

    candidates: tuple[ImportCandidate, ...]

    @property
    def accepted_count(self) -> int:
        return sum(1 for c in self.candidates if c.decision == ImportDecision.ACCEPTED)

    @property
    def warning_count(self) -> int:
        return sum(1 for c in self.candidates if c.decision == ImportDecision.WARNING)

    @property
    def rejected_count(self) -> int:
        return sum(1 for c in self.candidates if c.decision == ImportDecision.REJECTED)

    @property
    def duplicate_count(self) -> int:
        return sum(1 for c in self.candidates if c.decision == ImportDecision.DUPLICATE)

    @property
    def importable_candidates(self) -> tuple[ImportCandidate, ...]:
        return tuple(c for c in self.candidates if c.is_importable)


@dataclass(frozen=True, slots=True)
class ImportBatchResult:
    """Final outcome of executing an import batch."""

    imported_assets: tuple[Asset, ...]
    skipped_duplicates: int
    failed_items: tuple[tuple[str, str], ...]
    cancelled: bool = False


class MediaImportService:
    """Coordinates staged media validation, immutable copying, hashing, and persistence."""

    def __init__(
        self,
        repository: SqliteAssetRepository | None = None,
        storage: ManagedAssetStorage | None = None,
        image_adapter: PillowImageAdapter | None = None,
        video_adapter: FFprobeVideoAdapter | None = None,
        thumbnail_cache: ThumbnailCache | None = None,
        limits: IngestionLimits | None = None,
    ) -> None:
        self._repository = repository or SqliteAssetRepository()
        self._storage = storage or ManagedAssetStorage()
        self._image_adapter = image_adapter or PillowImageAdapter()
        self._video_adapter = video_adapter or FFprobeVideoAdapter()
        self._thumbnail_cache = thumbnail_cache or ThumbnailCache()
        self._limits = limits or IngestionLimits()

    @property
    def limits(self) -> IngestionLimits:
        """Return active ingestion safety limits."""
        return self._limits

    def is_video_probe_available(self) -> bool:
        """Return True if FFprobe is available for video metadata probing."""
        return self._video_adapter.is_available()

    def prepare_import_summary(
        self,
        project: Project,
        paths: list[Path],
        *,
        cancel_check: Callable[[], None] | None = None,
    ) -> ImportSummary:
        """Validate, probe, hash, and check duplicates for candidate files without copying."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)

        candidates: list[ImportCandidate] = []
        seen_hashes: set[str] = set()

        for raw_path in paths:
            if cancel_check is not None:
                cancel_check()
            candidate = self._inspect_candidate(
                project, db_path, raw_path, seen_hashes, cancel_check
            )
            if candidate.is_importable and candidate.sha256:
                seen_hashes.add(candidate.sha256)
            candidates.append(candidate)

        return ImportSummary(candidates=tuple(candidates))

    def _inspect_candidate(
        self,
        project: Project,
        db_path: Path,
        source_path: Path,
        seen_hashes: set[str],
        cancel_check: Callable[[], None] | None,
    ) -> ImportCandidate:
        display_name = sanitize_display_filename(source_path.name)

        # Stage A: Path checks
        try:
            resolved = source_path.expanduser().resolve()
        except OSError as exc:
            return ImportCandidate(
                source_path=source_path,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason=f"Inaccessible path: {exc}",
            )

        if not resolved.exists():
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason="File does not exist.",
            )
        if not resolved.is_file():
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason="Path is not a regular file.",
            )
        if self._storage.is_inside_managed_storage(project.root_path, resolved):
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason="Cannot import from project-managed storage.",
            )

        try:
            byte_size = resolved.stat().st_size
        except OSError as exc:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason=f"Cannot read file size: {exc}",
            )

        if byte_size <= 0:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason="File is empty (0 bytes).",
            )
        if byte_size > self._limits.max_file_size_bytes:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason="File size exceeds configured import limit.",
                byte_size=byte_size,
            )

        # Stage B/C: Extension + decoder probe
        ext = sanitize_extension(resolved.suffix)
        try:
            if ext in SUPPORTED_IMAGE_EXTENSIONS:
                outcome = self._image_adapter.probe_image(resolved, self._limits)
            elif ext in SUPPORTED_VIDEO_EXTENSIONS:
                outcome = self._video_adapter.probe_video(resolved, self._limits)
            else:
                return ImportCandidate(
                    source_path=resolved,
                    original_filename=display_name,
                    decision=ImportDecision.REJECTED,
                    reason=f"Unsupported file extension '{ext or '(none)'}'.",
                    byte_size=byte_size,
                )
        except (ValidationError, VideoProbeUnavailableError) as exc:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason=str(exc),
                byte_size=byte_size,
            )

        # Streaming SHA-256 + project duplicate check
        try:
            sha256, actual_size = self._storage.compute_sha256_streaming(
                resolved,
                chunk_size=self._limits.chunk_size_bytes,
                cancel_check=cancel_check,
            )
        except StorageError as exc:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.REJECTED,
                reason=str(exc),
                byte_size=byte_size,
            )

        if sha256 in seen_hashes:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.DUPLICATE,
                reason="Duplicate of another file in this import batch.",
                media_kind=outcome.media_kind,
                byte_size=actual_size,
                sha256=sha256,
                mime_type=outcome.mime_type,
                metadata=outcome.metadata,
            )

        existing = self._repository.find_by_sha256(db_path, project.id, sha256)
        if existing is not None:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.DUPLICATE,
                reason=f"Exact duplicate of existing asset '{existing.original_filename}'.",
                media_kind=outcome.media_kind,
                byte_size=actual_size,
                sha256=sha256,
                mime_type=outcome.mime_type,
                metadata=outcome.metadata,
                duplicate_asset_id=existing.id,
            )

        if outcome.warnings:
            return ImportCandidate(
                source_path=resolved,
                original_filename=display_name,
                decision=ImportDecision.WARNING,
                reason="; ".join(outcome.warnings),
                media_kind=outcome.media_kind,
                byte_size=actual_size,
                sha256=sha256,
                mime_type=outcome.mime_type,
                metadata=outcome.metadata,
                warnings=outcome.warnings,
            )

        return ImportCandidate(
            source_path=resolved,
            original_filename=display_name,
            decision=ImportDecision.ACCEPTED,
            reason="Ready to import",
            media_kind=outcome.media_kind,
            byte_size=actual_size,
            sha256=sha256,
            mime_type=outcome.mime_type,
            metadata=outcome.metadata,
        )

    def execute_import_batch(
        self,
        project: Project,
        summary: ImportSummary,
        category: AssetCategory = AssetCategory.ITEM,
        *,
        cancel_check: Callable[[], None] | None = None,
        progress_callback: Callable[[int, str], None] | None = None,
    ) -> ImportBatchResult:
        """Import accepted/warned candidates atomically per item with DB compensation."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)

        to_import = summary.importable_candidates
        imported: list[Asset] = []
        failed_items: list[tuple[str, str]] = []
        skipped_duplicates = summary.duplicate_count
        total = max(1, len(to_import))

        for idx, candidate in enumerate(to_import, start=1):
            if cancel_check is not None:
                try:
                    cancel_check()
                except JobCancelledException:
                    return ImportBatchResult(
                        imported_assets=tuple(imported),
                        skipped_duplicates=skipped_duplicates,
                        failed_items=tuple(failed_items),
                        cancelled=True,
                    )

            if progress_callback is not None:
                pct = int(((idx - 1) / total) * 100)
                progress_callback(pct, f"Importing {candidate.original_filename} ({idx}/{total})")

            try:
                asset = self._import_single_candidate(
                    project=project,
                    db_path=db_path,
                    candidate=candidate,
                    category=category,
                    cancel_check=cancel_check,
                )
                imported.append(asset)
            except DuplicateAssetError:
                skipped_duplicates += 1
            except JobCancelledException:
                return ImportBatchResult(
                    imported_assets=tuple(imported),
                    skipped_duplicates=skipped_duplicates,
                    failed_items=tuple(failed_items),
                    cancelled=True,
                )
            except Exception as exc:
                logger.exception("Import failed for '%s'", candidate.original_filename)
                failed_items.append((candidate.original_filename, str(exc)))

        if progress_callback is not None:
            progress_callback(100, f"Imported {len(imported)} asset(s)")

        return ImportBatchResult(
            imported_assets=tuple(imported),
            skipped_duplicates=skipped_duplicates,
            failed_items=tuple(failed_items),
            cancelled=False,
        )

    def _import_single_candidate(
        self,
        *,
        project: Project,
        db_path: Path,
        candidate: ImportCandidate,
        category: AssetCategory,
        cancel_check: Callable[[], None] | None,
    ) -> Asset:
        asset_id = str(uuid.uuid4())
        ext = sanitize_extension(candidate.source_path.suffix)
        staging_path = self._storage.stage_and_verify_copy(
            project.root_path,
            candidate.source_path,
            candidate.sha256,
            candidate.byte_size,
            chunk_size=self._limits.chunk_size_bytes,
            cancel_check=cancel_check,
        )

        # Check cancellation before entering the atomic finalization + DB commit critical section.
        if cancel_check is not None:
            try:
                cancel_check()
            except Exception:
                staging_path.unlink(missing_ok=True)
                raise

        managed_rel = self._storage.finalize_staged_file(
            project.root_path,
            staging_path,
            asset_id,
            ext,
        )

        now = utc_now()
        initial_preview = (
            PreviewStatus.NOT_SUPPORTED
            if candidate.media_kind == MediaKind.VIDEO
            else PreviewStatus.PENDING
        )
        asset = Asset(
            id=asset_id,
            project_id=project.id,
            name=Path(candidate.original_filename).stem or candidate.original_filename,
            category=category,
            created_at=now,
            updated_at=now,
            original_filename=candidate.original_filename,
            managed_relative_path=managed_rel,
            media_kind=candidate.media_kind,
            extension=ext,
            mime_type=candidate.mime_type,
            byte_size=candidate.byte_size,
            sha256=candidate.sha256,
            metadata=candidate.metadata,
            import_status=ImportStatus.AVAILABLE,
            preview_status=initial_preview,
            warnings=candidate.warnings,
            imported_at=now,
        )

        try:
            self._repository.create_asset(db_path, asset)
        except Exception as exc:
            self._storage.compensate_finalized_file(
                project.root_path,
                managed_rel,
                asset_id,
                str(exc),
            )
            raise

        # Separate derivative stage: thumbnail failure never invalidates the imported original.
        if candidate.media_kind in {MediaKind.IMAGE, MediaKind.ANIMATED_IMAGE}:
            managed_abs = resolve_managed_path(project.root_path, managed_rel)
            thumb_rel = self._thumbnail_cache.thumbnail_relative_path(asset.id, ".png")
            thumb_abs = resolve_managed_path(project.root_path, thumb_rel)
            try:
                self._image_adapter.generate_thumbnail(managed_abs, thumb_abs, self._limits)
                self._repository.update_preview_status(db_path, asset.id, PreviewStatus.READY)
                asset.preview_status = PreviewStatus.READY
            except Exception as thumb_exc:
                logger.warning("Thumbnail generation failed for '%s': %s", asset.id, thumb_exc)
                self._repository.update_preview_status(
                    db_path,
                    asset.id,
                    PreviewStatus.FAILED,
                    f"Thumbnail generation failed: {thumb_exc}",
                )
                asset.preview_status = PreviewStatus.FAILED

        return asset

    def submit_import_job(
        self,
        project: Project,
        summary: ImportSummary,
        category: AssetCategory,
        job_service: JobService,
        *,
        on_complete: Callable[[ImportBatchResult], None] | None = None,
    ) -> JobRecord:
        """Submit a confirmed import batch to the Phase 1 JobService."""
        count = len(summary.importable_candidates)
        display = f"Import {count} media file(s)"

        def _run_import(ctx: JobContext) -> None:
            result = self.execute_import_batch(
                project,
                summary,
                category=category,
                cancel_check=ctx.check_cancelled,
                progress_callback=ctx.report_progress,
            )
            if on_complete is not None:
                on_complete(result)
            if result.cancelled:
                raise JobCancelledException()
            if result.failed_items and not result.imported_assets:
                first_name, first_err = result.failed_items[0]
                raise StorageError(f"All imports failed (first: {first_name}: {first_err})")

        return job_service.submit_job(
            kind="media_import",
            display_name=display,
            task=_run_import,
            cancellable=True,
        )
