"""Unit tests for the Qt-independent Project and Asset domain models."""

from __future__ import annotations

import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from ai_2d_asset_studio.domain.asset import Asset, AssetCategory, AssetStatus
from ai_2d_asset_studio.domain.project import (
    CURRENT_SCHEMA_VERSION,
    Project,
    ProjectDefaults,
    resolve_project_root,
    validate_project_name,
)
from ai_2d_asset_studio.shared.errors import (
    CorruptProjectError,
    UnsupportedSchemaVersionError,
    ValidationError,
)


def test_domain_does_not_import_pyside6() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, ai_2d_asset_studio.domain; assert 'PySide6' not in sys.modules",
        ],
        check=False,
    )
    assert result.returncode == 0


def test_validate_project_name_accepts_valid_names() -> None:
    assert validate_project_name("  My_Game-01  ") == "My_Game-01"
    assert validate_project_name("Pixel Knight") == "Pixel Knight"
    assert validate_project_name("v1..v2") == "v1..v2"
    assert validate_project_name("part..1") == "part..1"


@pytest.mark.parametrize(
    "bad_name",
    [
        "",
        "   ",
        ".",
        "..",
        "trailing.",
        "bad<name",
        "bad>name",
        "bad:name",
        'bad"name',
        "bad/name",
        "bad\\name",
        "bad|name",
        "bad?name",
        "bad*name",
        "CON",
        "nul",
        "COM1",
        "LPT9",
        "a" * 101,
    ],
)
def test_validate_project_name_rejects_invalid_names(bad_name: str) -> None:
    with pytest.raises(ValidationError):
        validate_project_name(bad_name)


def test_resolve_project_root_prevents_traversal(tmp_path: Path) -> None:
    root = resolve_project_root("ValidProject", tmp_path)
    assert root == (tmp_path / "ValidProject").resolve()

    with pytest.raises(ValidationError):
        resolve_project_root("../Escape", tmp_path)


def test_project_serialization_roundtrip(tmp_path: Path) -> None:
    defaults = ProjectDefaults(
        art_style="pixel_art",
        perspective="top_down",
        target_engine="godot",
        fps=24,
    )
    project = Project.create_new("TestGame", tmp_path / "TestGame", defaults=defaults)
    payload = project.to_dict()

    loaded = Project.from_dict(payload, actual_root_path=tmp_path / "TestGame")
    assert loaded.id == project.id
    assert loaded.name == "TestGame"
    assert loaded.schema_version == CURRENT_SCHEMA_VERSION
    assert loaded.defaults == defaults
    assert loaded.created_at == project.created_at
    assert loaded.updated_at == project.updated_at


def test_project_from_dict_rejects_unsupported_schema_version(tmp_path: Path) -> None:
    data = {
        "id": str(uuid.uuid4()),
        "name": "FutureGame",
        "schema_version": CURRENT_SCHEMA_VERSION + 10,
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    }
    with pytest.raises(UnsupportedSchemaVersionError):
        Project.from_dict(data, actual_root_path=tmp_path)


@pytest.mark.parametrize(
    "bad_payload",
    [
        "not-a-dict",
        {},
        {"schema_version": 1, "id": "not-a-uuid", "name": "Test"},
        {
            "schema_version": 1,
            "id": str(uuid.uuid4()),
            "name": "CON",
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
        },
        {
            "schema_version": 1,
            "id": str(uuid.uuid4()),
            "name": "Valid",
            "created_at": "not-a-date",
            "updated_at": "2026-01-01T00:00:00+00:00",
        },
    ],
)
def test_project_from_dict_rejects_corrupt_metadata(bad_payload: object, tmp_path: Path) -> None:
    with pytest.raises(CorruptProjectError):
        Project.from_dict(bad_payload, actual_root_path=tmp_path)


def test_asset_domain_model_validation() -> None:
    asset = Asset(
        id="CH-001",
        project_id=str(uuid.uuid4()),
        name="Knight",
        category=AssetCategory.CHARACTER,
    )
    assert asset.status == AssetStatus.DRAFT

    with pytest.raises(ValidationError):
        Asset(id="", project_id="p1", name="Knight", category=AssetCategory.CHARACTER)
