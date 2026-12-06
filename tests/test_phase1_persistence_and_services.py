"""Persistence tests for Phase 0 -> Phase 1 migration, settings, and Art Bible."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.art_bible import ArtBibleProfile
from ai_2d_asset_studio.domain.project import Project, ProjectDefaults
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
    PROJECT_METADATA_FILENAME,
    ProjectStorage,
)
from ai_2d_asset_studio.shared.errors import CorruptProjectError, StorageError


def test_opening_phase0_v1_project_migrates_to_v2_and_preserves_records(tmp_path: Path) -> None:
    project_root = tmp_path / "LegacyPhase0Project"
    storage = ProjectStorage()
    storage.create_baseline_directories(project_root)

    # Create a Phase 0 project with only Migration 1 applied
    phase0_defaults = ProjectDefaults(
        art_style="pixel_art",
        perspective="top_down",
        target_engine="generic",
        fps=12,
    )
    project = Project.create_new("LegacyPhase0Project", project_root, defaults=phase0_defaults)
    # Write Phase 0 style project.json (without Phase 1 defaults keys)
    meta = project.to_dict()
    meta["defaults"] = {
        "art_style": "pixel_art",
        "perspective": "top_down",
        "target_engine": "generic",
        "fps": 12,
    }
    (project_root / PROJECT_METADATA_FILENAME).write_text(json.dumps(meta), encoding="utf-8")

    db_path = project_root / PROJECT_DB_RELATIVE_PATH
    conn = create_connection(db_path)
    try:
        v1 = apply_migrations(conn, migrations=MIGRATIONS[:1])
        assert v1 == 1
    finally:
        conn.close()

    repo = SqliteProjectRepository()
    repo.save_project(db_path, project)

    # Insert an existing asset record in v1 schema
    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO assets (
                    id, project_id, name, category, status, created_at, updated_at
                )
                VALUES (
                    'CH-001', ?, 'HeroKnight', 'characters', 'approved',
                    '2026-01-01', '2026-01-01'
                )
                """,
                (project.id,),
            )
    finally:
        conn.close()

    assert inspect_database_version(db_path) == 1

    # Open with Phase 1 ProjectService -> migrates to v2 without losing existing records
    service = ProjectService()
    opened = service.open_project(project_root)
    assert opened.id == project.id
    assert inspect_database_version(db_path) == LATEST_DB_SCHEMA_VERSION

    conn = create_connection(db_path)
    try:
        asset_row = conn.execute(
            "SELECT id, name, status FROM assets WHERE id = 'CH-001'"
        ).fetchone()
        assert asset_row is not None
        assert asset_row["name"] == "HeroKnight"
        assert asset_row["status"] == "approved"
    finally:
        conn.close()


def test_project_settings_and_art_bible_persist_across_reopen(tmp_path: Path) -> None:
    service = ProjectService()
    project = service.create_project("StudioGame", tmp_path)

    new_defaults = ProjectDefaults(
        art_style="modern_hd_pixel_art",
        perspective="isometric",
        target_engine="godot",
        fps=24,
        description="Isometric tactical RPG",
        canvas_width=128,
        canvas_height=128,
        transparency_mode="alpha_rgba",
    )
    service.update_project_settings(project, new_defaults)

    bible = ArtBibleProfile(
        project_id=project.id,
        visual_direction="Crisp 2.5D isometric tiles with warm torchlight",
        art_style="modern_hd_pixel_art",
        perspective="isometric",
        palette_notes="Muted slate + amber accents",
        lighting_notes="Top-left 45deg key light",
        outline_notes="Colored sel-out",
        texture_notes="Minimal noise",
        character_consistency_notes="3-head chibi proportions",
        reference_paths=(),
    )
    service.save_art_bible(project, bible)

    # Reopen from disk in a fresh service instance
    reopened_service = ProjectService()
    reopened = reopened_service.open_project(project.root_path)
    assert reopened.defaults == new_defaults

    loaded_bible = reopened_service.get_art_bible(reopened)
    assert loaded_bible.art_style == "modern_hd_pixel_art"
    assert loaded_bible.perspective == "isometric"
    assert loaded_bible.palette_notes == "Muted slate + amber accents"
    assert loaded_bible.character_consistency_notes == "3-head chibi proportions"
    assert loaded_bible.reference_paths == ()


def test_update_project_settings_dual_write_compensation_on_failures(tmp_path: Path) -> None:
    storage = ProjectStorage()
    repo = SqliteProjectRepository()
    service = ProjectService(storage=storage, repository=repo)

    initial_defaults = ProjectDefaults(
        art_style="modern_hd_pixel_art",
        perspective="top_down",
        fps=12,
        description="Initial",
    )
    project = service.create_project("DualWriteProj", tmp_path, defaults=initial_defaults)

    new_defaults = ProjectDefaults(
        art_style="hand_painted",
        perspective="isometric",
        fps=24,
        description="Updated",
    )

    # 1. project.json write failure -> SQLite and project.json remain at initial_defaults
    with (
        patch.object(storage, "write_project_metadata", side_effect=StorageError("json fail")),
        pytest.raises(StorageError, match="json fail"),
    ):
        service.update_project_settings(project, new_defaults)

    reopened_after_json_fail = service.open_project(project.root_path)
    assert reopened_after_json_fail.defaults == initial_defaults

    # 2. SQLite save failure -> project.json is compensated back to initial_defaults
    with (
        patch.object(repo, "save_project", side_effect=StorageError("db fail")),
        pytest.raises(StorageError, match="db fail"),
    ):
        service.update_project_settings(project, new_defaults)

    reopened_after_db_fail = service.open_project(project.root_path)
    assert reopened_after_db_fail.defaults == initial_defaults


def test_art_bible_error_contract_and_foreign_key_enforcement(tmp_path: Path) -> None:
    service = ProjectService()
    project = service.create_project("ArtBibleErrors", tmp_path)
    db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
    art_repo = SqliteArtBibleRepository()

    # Foreign-key enforcement for nonexistent project_id
    orphan = ArtBibleProfile(project_id="missing-project-id")
    with pytest.raises(StorageError):
        art_repo.save_art_bible(db_path, orphan)

    # Malformed JSON in reference_paths_json -> CorruptProjectError with cause
    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO art_bibles (project_id, reference_paths_json, updated_at)
                VALUES (?, '{bad-json', '2026-01-01T00:00:00+00:00')
                """,
                (project.id,),
            )
    finally:
        conn.close()

    with pytest.raises(CorruptProjectError) as json_err:
        art_repo.get_art_bible(db_path, project.id)
    assert json_err.value.__cause__ is not None

    # Invalid preset -> CorruptProjectError
    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                UPDATE art_bibles
                SET reference_paths_json = '[]', art_style = 'invalid_preset'
                WHERE project_id = ?
                """,
                (project.id,),
            )
    finally:
        conn.close()

    with pytest.raises(CorruptProjectError) as preset_err:
        art_repo.get_art_bible(db_path, project.id)
    assert preset_err.value.__cause__ is not None

    # Invalid custom value (art_style='custom' with empty custom_art_style) -> CorruptProjectError
    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                UPDATE art_bibles
                SET art_style = 'custom', custom_art_style = ''
                WHERE project_id = ?
                """,
                (project.id,),
            )
    finally:
        conn.close()

    with pytest.raises(CorruptProjectError):
        art_repo.get_art_bible(db_path, project.id)
