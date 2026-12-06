"""Project lifecycle orchestration service."""

from __future__ import annotations

import logging
from pathlib import Path

from ai_2d_asset_studio.domain.project import Project, ProjectDefaults, resolve_project_root
from ai_2d_asset_studio.infrastructure.database import (
    SqliteProjectRepository,
    initialize_database,
)
from ai_2d_asset_studio.infrastructure.project_storage import (
    PROJECT_DB_RELATIVE_PATH,
    ProjectStorage,
    RecentProjectEntry,
    RecentProjectsStore,
)
from ai_2d_asset_studio.shared.errors import StorageError, ValidationError

logger = logging.getLogger(__name__)


class ProjectService:
    """Coordinates project creation, opening, validation, and recent-project tracking."""

    def __init__(
        self,
        storage: ProjectStorage | None = None,
        repository: SqliteProjectRepository | None = None,
        recent_store: RecentProjectsStore | None = None,
    ) -> None:
        self._storage = storage or ProjectStorage()
        self._repository = repository or SqliteProjectRepository()
        self._recent_store = recent_store

    def create_project(
        self,
        name: str,
        location: Path,
        defaults: ProjectDefaults | None = None,
    ) -> Project:
        """Create a new project directory, SQLite database, and project.json metadata."""
        if not isinstance(location, Path):
            raise ValidationError("Project location must be a valid filesystem path.")

        resolved_location = location.expanduser().resolve()
        if resolved_location.exists() and not resolved_location.is_dir():
            raise ValidationError(
                f"Project location '{resolved_location}' exists and is not a directory."
            )

        project_root = resolve_project_root(name, resolved_location)
        self._storage.ensure_new_project_target(project_root)

        project = Project.create_new(name=name, root_path=project_root, defaults=defaults)
        created_paths = self._storage.create_baseline_directories(project_root)

        try:
            db_path = project_root / PROJECT_DB_RELATIVE_PATH
            initialize_database(db_path)
            self._repository.save_project(db_path, project)
            metadata_path = self._storage.write_project_metadata(project)
            created_paths.append(metadata_path)
        except Exception:
            logger.exception("Project creation failed for '%s'; rolling back.", project_root)
            self._storage.rollback_created_paths(created_paths)
            raise

        if self._recent_store is not None:
            try:
                self._recent_store.record(project)
            except StorageError as exc:
                logger.warning("Could not update recent projects list: %s", exc)

        logger.info("Created project '%s' (id=%s) at '%s'.", project.name, project.id, project_root)
        return project

    def validate_project(self, path: Path) -> Project:
        """Validate an existing project's metadata and SQLite database without modifying it."""
        project = self._storage.read_project_metadata(path)
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        self._repository.verify_project_database(db_path)
        return project

    def open_project(self, path: Path) -> Project:
        """Open and validate an existing project."""
        project = self.validate_project(path)

        if self._recent_store is not None:
            try:
                self._recent_store.record(project)
            except StorageError as exc:
                logger.warning("Could not update recent projects list: %s", exc)

        logger.info("Opened project '%s' (id=%s).", project.name, project.id)
        return project

    def list_recent_projects(self) -> list[RecentProjectEntry]:
        """Return recently opened or created projects that still exist on disk."""
        if self._recent_store is None:
            return []
        return self._recent_store.list_recent()
