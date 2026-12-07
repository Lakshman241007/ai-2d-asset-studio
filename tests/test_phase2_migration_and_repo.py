"""Tests for Migration 3 (Phase 1 v2 -> Phase 2) and SqliteAssetRepository."""

from __future__ import annotations

from pathlib import Path

import pytest

from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.art_bible import ArtBibleProfile
from ai_2d_asset_studio.domain.asset import Asset, AssetCategory
from ai_2d_asset_studio.domain.media_metadata import (
    ImportStatus,
    MediaKind,
    MediaMetadata,
    PreviewStatus,
)
from ai_2d_asset_studio.domain.project import Project, ProjectDefaults
from ai_2d_asset_studio.infrastructure.asset_repository import SqliteAssetRepository
from ai_2d_asset_studio.infrastructure.database import (
    SqliteArtBibleRepository,
    SqliteProjectRepository,
    create_connection,
    inspect_database_version,
)
from ai_2d_asset_studio.infrastructure.migrations import (
    LATEST_DB_SCHEMA_VERSION,
    MIGRATIONS,
    apply_migrations,
)
from ai_2d_asset_studio.infrastructure.project_storage import (
    PROJECT_DB_RELATIVE_PATH,
    ProjectStorage,
)
from ai_2d_asset_studio.shared.errors import DuplicateAssetError, StorageError, ValidationError


def test_phase1_v2_database_migrates_to_v3_preserving_all_records(tmp_path: Path) -> None:
    project_root = tmp_path / "Phase1Legacy"
    ProjectStorage().create_baseline_directories(project_root)
    project = Project.create_new(
        "Phase1Legacy",
        project_root,
        defaults=ProjectDefaults(art_style="modern_hd_pixel_art", perspective="isometric"),
    )
    ProjectStorage().write_project_metadata(project)

    db_path = project_root / PROJECT_DB_RELATIVE_PATH
    conn = create_connection(db_path)
    try:
        assert apply_migrations(conn, migrations=MIGRATIONS[:2]) == 2
    finally:
        conn.close()

    SqliteProjectRepository().save_project(db_path, project)
    SqliteArtBibleRepository().save_art_bible(
        db_path,
        ArtBibleProfile(
            project_id=project.id,
            art_style="modern_hd_pixel_art",
            perspective="isometric",
            palette_notes="Keep intact",
        ),
    )

    # Insert a legacy Phase 0/1 asset row
    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO assets (
                    id, project_id, name, category, status, created_at, updated_at
                )
                VALUES (
                    'CH-001', ?, 'LegacyHero', 'characters', 'approved',
                    '2026-01-01', '2026-01-01'
                )
                """,
                (project.id,),
            )
    finally:
        conn.close()

    # Open with ProjectService -> migrates v2 -> v3 and preserves everything
    service = ProjectService()
    opened = service.open_project(project_root)
    assert inspect_database_version(db_path) == LATEST_DB_SCHEMA_VERSION
    assert service.get_art_bible(opened).palette_notes == "Keep intact"

    # Repeated open is idempotent
    service.open_project(project_root)
    assert inspect_database_version(db_path) == LATEST_DB_SCHEMA_VERSION

    repo = SqliteAssetRepository()
    legacy_asset = repo.get_by_id(db_path, "CH-001")
    assert legacy_asset is not None
    assert legacy_asset.name == "LegacyHero"
    assert legacy_asset.category == AssetCategory.CHARACTER


def test_asset_repository_crud_duplicate_search_filter_sort(tmp_path: Path) -> None:
    service = ProjectService()
    project = service.create_project("RepoTest", tmp_path)
    db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
    repo = SqliteAssetRepository()

    a1 = Asset(
        id="asset-1",
        project_id=project.id,
        name="hero_idle",
        category=AssetCategory.CHARACTER,
        original_filename="hero_idle.png",
        managed_relative_path="assets/originals/asset-1.png",
        media_kind=MediaKind.IMAGE,
        extension=".png",
        byte_size=1200,
        sha256="abc123",
        metadata=MediaMetadata(width=64, height=64, has_alpha=True),
        preview_status=PreviewStatus.READY,
    )
    a2 = Asset(
        id="asset-2",
        project_id=project.id,
        name="walk_cycle",
        category=AssetCategory.EFFECT,
        original_filename="walk_cycle.mp4",
        managed_relative_path="assets/originals/asset-2.mp4",
        media_kind=MediaKind.VIDEO,
        extension=".mp4",
        byte_size=5000,
        sha256="def456",
        metadata=MediaMetadata(width=1280, height=720, duration_ms=3000, video_codec="h264"),
        preview_status=PreviewStatus.NOT_SUPPORTED,
    )

    repo.create_asset(db_path, a1)
    repo.create_asset(db_path, a2)

    # Duplicate SHA-256 within project is rejected
    dup = Asset(
        id="asset-dup",
        project_id=project.id,
        name="copy",
        category=AssetCategory.ITEM,
        sha256="abc123",
    )
    with pytest.raises(DuplicateAssetError):
        repo.create_asset(db_path, dup)

    # FK enforcement on unknown project
    orphan = Asset(
        id="asset-orphan", project_id="nonexistent", name="bad", category=AssetCategory.UI
    )
    with pytest.raises(StorageError):
        repo.create_asset(db_path, orphan)

    assert repo.find_by_sha256(db_path, project.id, "abc123") is not None
    assert repo.count_assets(db_path, project.id) == 2
    assert len(repo.list_assets(db_path, project.id, search="hero")) == 1
    assert len(repo.list_assets(db_path, project.id, media_kind=MediaKind.VIDEO)) == 1
    assert len(repo.list_assets(db_path, project.id, category=AssetCategory.CHARACTER)) == 1

    by_size = repo.list_assets(db_path, project.id, sort_by="byte_size", sort_desc=True)
    assert [a.id for a in by_size] == ["asset-2", "asset-1"]

    with pytest.raises(ValidationError):
        repo.list_assets(db_path, project.id, sort_by="DROP TABLE assets")

    repo.mark_import_status(db_path, "asset-1", ImportStatus.MISSING, "Missing")
    assert len(repo.list_assets(db_path, project.id, import_status=ImportStatus.MISSING)) == 1

    # SQL LIKE wildcards (_, %) are escaped in search queries
    w1 = Asset(
        id="asset-w1",
        project_id=project.id,
        name="hero_1",
        category=AssetCategory.CHARACTER,
        original_filename="hero_1.png",
        sha256="w1hash",
    )
    w2 = Asset(
        id="asset-w2",
        project_id=project.id,
        name="heroX1",
        category=AssetCategory.CHARACTER,
        original_filename="heroX1.png",
        sha256="w2hash",
    )
    repo.create_asset(db_path, w1)
    repo.create_asset(db_path, w2)
    matched = repo.list_assets(db_path, project.id, search="hero_1")
    assert [a.id for a in matched] == ["asset-w1"]
