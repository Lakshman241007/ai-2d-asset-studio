"""Tests for ProjectService lifecycle, safety, and error handling."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.project import ProjectDefaults
from ai_2d_asset_studio.infrastructure.project_storage import (
    BASELINE_PROJECT_DIRS,
    PROJECT_DB_RELATIVE_PATH,
    PROJECT_METADATA_FILENAME,
    ProjectStorage,
    RecentProjectsStore,
)
from ai_2d_asset_studio.shared.errors import (
    CorruptProjectError,
    ProjectAlreadyExistsError,
    ProjectNotFoundError,
    StorageError,
    UnsupportedSchemaVersionError,
)


def test_create_and_open_project_lifecycle(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    projects_parent = tmp_path / "projects"
    projects_parent.mkdir()

    recent_store = RecentProjectsStore(state_dir=state_dir, limit=5)
    service = ProjectService(recent_store=recent_store)

    created = service.create_project(
        name="SkyPlatformer",
        location=projects_parent,
        defaults=ProjectDefaults(art_style="pixel_art", target_engine="roblox", fps=16),
    )

    project_root = projects_parent / "SkyPlatformer"
    assert created.root_path == project_root.resolve()
    assert (project_root / PROJECT_METADATA_FILENAME).is_file()
    assert (project_root / PROJECT_DB_RELATIVE_PATH).is_file()
    for rel in BASELINE_PROJECT_DIRS:
        assert (project_root / rel).is_dir()

    raw_before = (project_root / PROJECT_METADATA_FILENAME).read_text(encoding="utf-8")
    opened = service.open_project(project_root)
    raw_after = (project_root / PROJECT_METADATA_FILENAME).read_text(encoding="utf-8")

    assert opened.id == created.id
    assert opened.defaults.target_engine == "roblox"
    assert raw_before == raw_after  # Opening must not silently mutate project.json

    recent = service.list_recent_projects()
    assert len(recent) == 1
    assert recent[0].name == "SkyPlatformer"


def test_create_project_refuses_overwrite_of_non_empty_directory(tmp_path: Path) -> None:
    existing = tmp_path / "ExistingProject"
    existing.mkdir()
    marker = existing / "user_notes.txt"
    marker.write_text("keep me", encoding="utf-8")

    service = ProjectService()
    with pytest.raises(ProjectAlreadyExistsError):
        service.create_project("ExistingProject", tmp_path)

    assert marker.read_text(encoding="utf-8") == "keep me"


def test_create_project_rolls_back_only_newly_created_files_on_failure(tmp_path: Path) -> None:
    sibling = tmp_path / "unrelated_user_file.txt"
    sibling.write_text("do not touch", encoding="utf-8")

    storage = ProjectStorage()
    service = ProjectService(storage=storage)

    with (
        patch.object(storage, "write_project_metadata", side_effect=StorageError("disk full")),
        pytest.raises(StorageError, match="disk full"),
    ):
        service.create_project("BrokenProject", tmp_path)

    assert not (tmp_path / "BrokenProject").exists()
    assert sibling.read_text(encoding="utf-8") == "do not touch"


def test_create_project_rolls_back_intermediate_dirs_on_preexisting_empty_root(
    tmp_path: Path,
) -> None:
    empty_root = tmp_path / "EmptyRoot"
    empty_root.mkdir()

    storage = ProjectStorage()
    service = ProjectService(storage=storage)

    with (
        patch.object(storage, "write_project_metadata", side_effect=StorageError("disk full")),
        pytest.raises(StorageError, match="disk full"),
    ):
        service.create_project("EmptyRoot", tmp_path)

    assert empty_root.is_dir()
    assert list(empty_root.iterdir()) == []


def test_open_project_errors_on_missing_or_corrupt_metadata(tmp_path: Path) -> None:
    service = ProjectService()

    with pytest.raises(ProjectNotFoundError):
        service.open_project(tmp_path / "DoesNotExist")

    empty_dir = tmp_path / "EmptyDir"
    empty_dir.mkdir()
    with pytest.raises(ProjectNotFoundError):
        service.open_project(empty_dir)

    corrupt_dir = tmp_path / "CorruptDir"
    corrupt_dir.mkdir()
    (corrupt_dir / PROJECT_METADATA_FILENAME).write_text("{not valid json", encoding="utf-8")
    with pytest.raises(CorruptProjectError):
        service.open_project(corrupt_dir)


def test_open_project_detects_unsupported_schema_and_missing_db(tmp_path: Path) -> None:
    service = ProjectService()
    project = service.create_project("ValidProj", tmp_path)

    # Remove SQLite database
    (project.root_path / PROJECT_DB_RELATIVE_PATH).unlink()
    with pytest.raises(StorageError):
        service.open_project(project.root_path)

    # Bump schema_version in project.json
    meta_path = project.root_path / PROJECT_METADATA_FILENAME
    data = json.loads(meta_path.read_text(encoding="utf-8"))
    data["schema_version"] = 999
    meta_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(UnsupportedSchemaVersionError):
        service.open_project(project.root_path)
