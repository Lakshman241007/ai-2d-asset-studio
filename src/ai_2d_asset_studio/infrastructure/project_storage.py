"""Safe filesystem storage for project directories, metadata, and recent projects."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.shared.errors import (
    CorruptProjectError,
    ProjectAlreadyExistsError,
    ProjectNotFoundError,
    StorageError,
)

PROJECT_METADATA_FILENAME = "project.json"
PROJECT_DB_RELATIVE_PATH = Path("database") / "project.sqlite"

BASELINE_PROJECT_DIRS: tuple[str, ...] = (
    "database",
    "source/images",
    "source/videos",
    "source/references",
    "working/extracted_frames",
    "working/cleaned_frames",
    "working/previews",
    "assets/characters",
    "assets/buildings",
    "assets/environment",
    "assets/terrain",
    "assets/effects",
    "assets/items",
    "assets/ui",
    "exports/generic",
    "exports/roblox",
    "exports/godot",
    "exports/unity",
    "reports",
)


def atomic_write_text(target: Path, content: str) -> None:
    """Write text atomically to target by writing to a sibling temp file and replacing."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent),
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except OSError as exc:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise StorageError(f"Failed to write '{target}': {exc}") from exc


class ProjectStorage:
    """Manages project directory creation and project.json serialization."""

    def ensure_new_project_target(self, project_root: Path) -> None:
        """Verify that creating a project at project_root will not overwrite existing data."""
        if project_root.exists():
            if not project_root.is_dir():
                raise ProjectAlreadyExistsError(
                    f"Target path '{project_root}' already exists and is not a directory."
                )
            if any(project_root.iterdir()):
                raise ProjectAlreadyExistsError(
                    f"Target directory '{project_root}' already exists and is not empty."
                )

    def create_baseline_directories(self, project_root: Path) -> list[Path]:
        """Create baseline project folders, returning all newly created paths for rollback."""
        created_dirs: list[Path] = []
        try:
            if not project_root.exists():
                project_root.mkdir(parents=True, exist_ok=False)
                created_dirs.append(project_root)

            for rel in BASELINE_PROJECT_DIRS:
                current = project_root
                for part in Path(rel).parts:
                    current = current / part
                    if not current.exists():
                        current.mkdir(exist_ok=False)
                        created_dirs.append(current)
            return created_dirs
        except OSError as exc:
            self.rollback_created_paths(created_dirs)
            raise StorageError(
                f"Failed to create project directory structure at '{project_root}': {exc}"
            ) from exc

    def rollback_created_paths(self, created_paths: list[Path]) -> None:
        """Remove only paths created during a failed creation attempt."""
        for path in reversed(created_paths):
            try:
                if path.is_file():
                    path.unlink(missing_ok=True)
                elif path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
            except OSError:
                # Best-effort cleanup of newly created partial artifacts.
                pass

    def write_project_metadata(self, project: Project) -> Path:
        """Write project.json atomically inside project.root_path."""
        metadata_path = project.root_path / PROJECT_METADATA_FILENAME
        payload = json.dumps(project.to_dict(), indent=2) + "\n"
        atomic_write_text(metadata_path, payload)
        return metadata_path

    def read_project_metadata(self, project_path: Path) -> Project:
        """Read and validate project.json from a project folder or direct project.json path."""
        resolved = project_path.expanduser().resolve()
        if resolved.is_file() and resolved.name == PROJECT_METADATA_FILENAME:
            project_root = resolved.parent
            metadata_path = resolved
        elif resolved.is_dir():
            project_root = resolved
            metadata_path = resolved / PROJECT_METADATA_FILENAME
        elif not resolved.exists():
            raise ProjectNotFoundError(f"Project path does not exist: '{resolved}'.")
        else:
            raise CorruptProjectError(
                f"Expected a project folder or '{PROJECT_METADATA_FILENAME}', got '{resolved}'."
            )

        if not metadata_path.is_file():
            raise ProjectNotFoundError(
                f"Missing '{PROJECT_METADATA_FILENAME}' in '{project_root}'."
            )

        try:
            raw = metadata_path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except OSError as exc:
            raise StorageError(f"Failed to read '{metadata_path}': {exc}") from exc
        except json.JSONDecodeError as exc:
            raise CorruptProjectError(
                f"Project metadata '{metadata_path}' contains invalid JSON: {exc}"
            ) from exc

        return Project.from_dict(data, actual_root_path=project_root)


@dataclass(frozen=True, slots=True)
class RecentProjectEntry:
    """Lightweight record for the Recent Projects list."""

    id: str
    name: str
    root_path: Path
    last_opened_at: str


class RecentProjectsStore:
    """Persists a list of recently opened or created projects in local app state."""

    def __init__(self, state_dir: Path, limit: int = 10) -> None:
        self._file_path = state_dir / "recent_projects.json"
        self._limit = limit

    def list_recent(self) -> list[RecentProjectEntry]:
        """Return recent projects that still have a project.json on disk."""
        if not self._file_path.is_file():
            return []

        try:
            raw = self._file_path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except (OSError, json.JSONDecodeError):
            return []

        if not isinstance(data, list):
            return []

        entries: list[RecentProjectEntry] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            raw_id = item.get("id")
            raw_name = item.get("name")
            raw_path = item.get("root_path")
            raw_opened = item.get("last_opened_at")
            if (
                not isinstance(raw_id, str)
                or not raw_id
                or not isinstance(raw_name, str)
                or not raw_name
                or not isinstance(raw_path, str)
                or not raw_path
                or not isinstance(raw_opened, str)
                or not raw_opened
            ):
                continue
            path = Path(raw_path)
            if (path / PROJECT_METADATA_FILENAME).is_file():
                entries.append(
                    RecentProjectEntry(
                        id=raw_id,
                        name=raw_name,
                        root_path=path,
                        last_opened_at=raw_opened,
                    )
                )
        return entries[: self._limit]

    def record(self, project: Project) -> None:
        """Record a project at the top of the recent projects list."""
        existing = self.list_recent()
        resolved_root = str(project.root_path.resolve())
        filtered = [e for e in existing if str(e.root_path.resolve()) != resolved_root]

        updated: list[dict[str, Any]] = [
            {
                "id": project.id,
                "name": project.name,
                "root_path": resolved_root,
                "last_opened_at": datetime.now(tz=UTC).isoformat(),
            }
        ]
        for entry in filtered[: self._limit - 1]:
            updated.append(
                {
                    "id": entry.id,
                    "name": entry.name,
                    "root_path": str(entry.root_path),
                    "last_opened_at": entry.last_opened_at,
                }
            )

        atomic_write_text(self._file_path, json.dumps(updated, indent=2) + "\n")
