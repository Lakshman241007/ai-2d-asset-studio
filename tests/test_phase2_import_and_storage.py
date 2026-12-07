"""Tests for staged import saga, immutability, duplicates, cancellation, and recovery."""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from ai_2d_asset_studio.application.asset_service import AssetService
from ai_2d_asset_studio.application.media_import_service import MediaImportService
from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.asset import AssetCategory
from ai_2d_asset_studio.domain.media_metadata import ImportStatus, IngestionLimits, PreviewStatus
from ai_2d_asset_studio.infrastructure.asset_repository import SqliteAssetRepository
from ai_2d_asset_studio.infrastructure.job_runner import JobCancelledException
from ai_2d_asset_studio.infrastructure.managed_asset_storage import (
    ORIGINALS_REL_DIR,
    RECOVERY_REL_DIR,
    STAGING_REL_DIR,
    ManagedAssetStorage,
    resolve_managed_path,
)
from ai_2d_asset_studio.infrastructure.media.image_probe import PillowImageAdapter
from ai_2d_asset_studio.shared.errors import StorageError, ValidationError


def _make_png(
    path: Path,
    size: tuple[int, int] = (64, 64),
    color: tuple[int, int, int, int] = (255, 0, 0, 255),
) -> Path:
    Image.new("RGBA", size, color).save(path, format="PNG")
    return path


def test_path_containment_blocks_traversal_and_absolute_paths(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        resolve_managed_path(tmp_path, "../escape.png")
    with pytest.raises(ValidationError):
        resolve_managed_path(tmp_path, "/abs/path.png")
    with pytest.raises(ValidationError):
        resolve_managed_path(tmp_path, "C:\\abs\\path.png")


def test_import_preserves_originals_handles_unicode_reserved_and_duplicates(tmp_path: Path) -> None:
    proj = ProjectService().create_project("ImportProj", tmp_path / "projects")
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()

    unicode_file = _make_png(ext_dir / "精灵 sprite (1).png", color=(10, 200, 30, 255))
    dup_file = ext_dir / "duplicate_name.png"
    dup_file.write_bytes(unicode_file.read_bytes())

    same_name_diff_content_dir = ext_dir / "sub"
    same_name_diff_content_dir.mkdir()
    same_name_diff = _make_png(
        same_name_diff_content_dir / "精灵 sprite (1).png",
        color=(50, 50, 250, 255),
    )

    reserved_like = _make_png(ext_dir / "CON.png", color=(250, 200, 10, 255))
    empty_file = ext_dir / "empty.png"
    empty_file.write_bytes(b"")

    src_hash_before = hashlib.sha256(unicode_file.read_bytes()).hexdigest()
    src_bytes_before = unicode_file.read_bytes()

    import_svc = MediaImportService()
    summary = import_svc.prepare_import_summary(
        proj, [unicode_file, dup_file, same_name_diff, reserved_like, empty_file]
    )

    assert summary.accepted_count == 3
    assert summary.duplicate_count == 1
    assert summary.rejected_count == 1

    result = import_svc.execute_import_batch(proj, summary, category=AssetCategory.CHARACTER)
    assert len(result.imported_assets) == 3
    assert result.skipped_duplicates == 1

    # Source file untouched and SHA-256 matches managed copy
    assert unicode_file.read_bytes() == src_bytes_before
    first_asset = result.imported_assets[0]
    managed_abs = resolve_managed_path(proj.root_path, first_asset.managed_relative_path)
    assert hashlib.sha256(managed_abs.read_bytes()).hexdigest() == src_hash_before
    assert first_asset.preview_status == PreviewStatus.READY
    assert "CON" not in managed_abs.name  # Generated UUID filename, never raw reserved name


def test_import_cancellation_during_copy_leaves_no_partial_files_or_rows(tmp_path: Path) -> None:
    proj = ProjectService().create_project("CancelProj", tmp_path / "projects")
    src = _make_png(tmp_path / "large.png", size=(512, 512))

    # Use tiny chunk size to trigger cancellation mid-copy
    limits = IngestionLimits(chunk_size_bytes=4096)
    import_svc = MediaImportService(limits=limits)
    summary = import_svc.prepare_import_summary(proj, [src])
    assert summary.accepted_count == 1

    call_count = 0

    def _cancel_mid_copy() -> None:
        nonlocal call_count
        call_count += 1
        if call_count >= 2:
            raise JobCancelledException()

    result = import_svc.execute_import_batch(proj, summary, cancel_check=_cancel_mid_copy)
    assert result.cancelled is True
    assert len(result.imported_assets) == 0

    staging_dir = proj.root_path / STAGING_REL_DIR
    originals_dir = proj.root_path / ORIGINALS_REL_DIR
    assert not staging_dir.exists() or list(staging_dir.iterdir()) == []
    assert not originals_dir.exists() or list(originals_dir.iterdir()) == []
    assert AssetService().count_assets(proj) == 0


def test_db_failure_compensates_finalized_file_and_writes_recovery_if_unlink_fails(
    tmp_path: Path,
) -> None:
    proj = ProjectService().create_project("CompProj", tmp_path / "projects")
    src = _make_png(tmp_path / "item.png")

    repo = SqliteAssetRepository()
    storage = ManagedAssetStorage()
    import_svc = MediaImportService(repository=repo, storage=storage)
    summary = import_svc.prepare_import_summary(proj, [src])

    # 1. DB fails -> finalized file is compensated (removed)
    with patch.object(repo, "create_asset", side_effect=StorageError("db write failed")):
        result = import_svc.execute_import_batch(proj, summary)

    assert len(result.imported_assets) == 0
    assert len(result.failed_items) == 1
    originals_dir = proj.root_path / ORIGINALS_REL_DIR
    assert list(originals_dir.iterdir()) == []

    # 2. DB fails AND unlink fails -> recovery marker written non-destructively
    with (
        patch.object(repo, "create_asset", side_effect=StorageError("db write failed")),
        patch.object(Path, "unlink", side_effect=OSError("locked")),
    ):
        import_svc.execute_import_batch(proj, summary)

    recovery_dir = proj.root_path / RECOVERY_REL_DIR
    assert len(list(recovery_dir.iterdir())) == 1


def test_thumbnail_failure_does_not_invalidate_imported_source(tmp_path: Path) -> None:
    proj = ProjectService().create_project("ThumbFailProj", tmp_path / "projects")
    src = _make_png(tmp_path / "sprite.png")

    adapter = PillowImageAdapter()
    import_svc = MediaImportService(image_adapter=adapter)
    summary = import_svc.prepare_import_summary(proj, [src])

    with patch.object(adapter, "generate_thumbnail", side_effect=StorageError("thumb failed")):
        result = import_svc.execute_import_batch(proj, summary)

    assert len(result.imported_assets) == 1
    asset = result.imported_assets[0]
    assert asset.import_status == ImportStatus.AVAILABLE
    assert asset.preview_status == PreviewStatus.FAILED

    reloaded = AssetService().get_asset(proj, asset.id)
    assert reloaded is not None
    assert reloaded.import_status == ImportStatus.AVAILABLE
    assert reloaded.preview_status == PreviewStatus.FAILED


def test_consistency_scan_detects_missing_staging_and_orphans_nondestructively(
    tmp_path: Path,
) -> None:
    proj = ProjectService().create_project("ScanProj", tmp_path / "projects")
    src = _make_png(tmp_path / "hero.png")

    import_svc = MediaImportService()
    summary = import_svc.prepare_import_summary(proj, [src])
    result = import_svc.execute_import_batch(proj, summary)
    asset = result.imported_assets[0]

    # Simulate missing managed original, leftover staging file, and orphan original
    managed_abs = resolve_managed_path(proj.root_path, asset.managed_relative_path)
    managed_abs.unlink()

    orphan = proj.root_path / ORIGINALS_REL_DIR / "orphan-file.png"
    orphan.write_bytes(b"orphan")
    remnant = proj.root_path / STAGING_REL_DIR / "abandoned.part"
    remnant.write_bytes(b"part")

    asset_svc = AssetService()
    report = asset_svc.scan_consistency(proj, mark_missing=True)
    assert report.missing_asset_ids == (asset.id,)
    assert orphan in report.orphan_originals
    assert remnant in report.staging_remnants

    # Non-destructive: orphan and remnant are NOT deleted
    assert orphan.is_file()
    assert remnant.is_file()

    updated = asset_svc.get_asset(proj, asset.id)
    assert updated is not None
    assert updated.import_status == ImportStatus.MISSING


def test_finalize_failure_cleans_staging_and_source_change_is_detected(tmp_path: Path) -> None:
    proj = ProjectService().create_project("StageCleanProj", tmp_path / "projects")
    src = _make_png(tmp_path / "sprite.png")
    storage = ManagedAssetStorage()

    # 1. Source modified between probe hash and staged copy -> StorageError & .part removed
    import_svc = MediaImportService(storage=storage)
    summary = import_svc.prepare_import_summary(proj, [src])
    _make_png(src, color=(0, 255, 0, 255))  # Mutate source content after summary
    result = import_svc.execute_import_batch(proj, summary)
    assert len(result.imported_assets) == 0
    assert len(result.failed_items) == 1
    assert "changed" in result.failed_items[0][1]
    assert list((proj.root_path / STAGING_REL_DIR).iterdir()) == []

    # 2. finalize_staged_file collision removes staging_path immediately
    staging = proj.root_path / STAGING_REL_DIR / "collision.part"
    staging.parent.mkdir(parents=True, exist_ok=True)
    staging.write_bytes(b"staged")
    existing_dest = proj.root_path / ORIGINALS_REL_DIR / "same-id.png"
    existing_dest.parent.mkdir(parents=True, exist_ok=True)
    existing_dest.write_bytes(b"existing")
    with pytest.raises(StorageError, match="Destination collision"):
        storage.finalize_staged_file(proj.root_path, staging, "same-id", ".png")
    assert not staging.exists()


def test_partial_batch_failure_and_thumbnail_regeneration(tmp_path: Path) -> None:
    proj = ProjectService().create_project("BatchRegenProj", tmp_path / "projects")
    good = _make_png(tmp_path / "good.png", color=(20, 40, 220, 255))
    will_fail = _make_png(tmp_path / "will_fail.png", color=(220, 40, 20, 255))

    adapter = PillowImageAdapter()
    import_svc = MediaImportService(image_adapter=adapter)
    summary = import_svc.prepare_import_summary(proj, [good, will_fail])
    assert summary.accepted_count == 2

    # Mutate second file after probe so it fails during batch while first succeeds
    _make_png(will_fail, color=(1, 2, 3, 255))

    # Also force thumbnail failure on the first item initially
    with patch.object(adapter, "generate_thumbnail", side_effect=StorageError("thumb err")):
        result = import_svc.execute_import_batch(proj, summary)

    assert len(result.imported_assets) == 1
    assert len(result.failed_items) == 1
    imported = result.imported_assets[0]
    assert imported.preview_status == PreviewStatus.FAILED

    managed_abs = resolve_managed_path(proj.root_path, imported.managed_relative_path)
    orig_bytes = managed_abs.read_bytes()

    # Regenerate thumbnail non-destructively -> READY, error cleared, original untouched
    asset_svc = AssetService()
    regenerated = asset_svc.regenerate_thumbnail(proj, imported.id)
    assert regenerated.preview_status == PreviewStatus.READY
    assert regenerated.error_summary is None
    assert managed_abs.read_bytes() == orig_bytes
    assert asset_svc.resolve_thumbnail_path(proj, regenerated) is not None
