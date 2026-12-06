"""Project lifecycle, settings, and Art Bible orchestration service."""

from __future__ import annotations

import logging
from pathlib import Path

from ai_2d_asset_studio.domain.art_bible import (
    ART_STYLE_PRESETS,
    PERSPECTIVE_PRESETS,
    ArtBibleProfile,
)
from ai_2d_asset_studio.domain.project import (
    Project,
    ProjectDefaults,
    resolve_project_root,
    utc_now,
)
from ai_2d_asset_studio.infrastructure.database import (
    SqliteArtBibleRepository,
    SqliteProjectRepository,
    ensure_database_up_to_date,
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
    """Coordinates project creation, opening, settings, Art Bible, and recent-project tracking."""

    def __init__(
        self,
        storage: ProjectStorage | None = None,
        repository: SqliteProjectRepository | None = None,
        art_bible_repository: SqliteArtBibleRepository | None = None,
        recent_store: RecentProjectsStore | None = None,
    ) -> None:
        self._storage = storage or ProjectStorage()
        self._repository = repository or SqliteProjectRepository()
        self._art_bible_repository = art_bible_repository or SqliteArtBibleRepository()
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
        """Open, validate, and apply forward-only DB migrations if needed."""
        project = self.validate_project(path)
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)

        if self._recent_store is not None:
            try:
                self._recent_store.record(project)
            except StorageError as exc:
                logger.warning("Could not update recent projects list: %s", exc)

        logger.info("Opened project '%s' (id=%s).", project.name, project.id)
        return project

    def update_project_settings(self, project: Project, defaults: ProjectDefaults) -> Project:
        """Validate and persist updated project defaults consistently across JSON and SQLite.

        Consistency strategy:
        1. Ensure DB schema is up to date before mutating state.
        2. Write project.json atomically first; if that fails, restore in-memory state.
        3. Persist to SQLite; if SQLite fails, compensate by restoring the previous
           project.json atomically and restoring in-memory state so both stores remain
           consistent on the next open.
        """
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)

        previous_defaults = project.defaults
        previous_updated_at = project.updated_at

        project.update_defaults(defaults)
        try:
            self._storage.write_project_metadata(project)
        except Exception:
            project.defaults = previous_defaults
            project.updated_at = previous_updated_at
            raise

        try:
            self._repository.save_project(db_path, project)
        except Exception:
            project.defaults = previous_defaults
            project.updated_at = previous_updated_at
            try:
                self._storage.write_project_metadata(project)
            except StorageError as comp_exc:
                logger.error(
                    "Failed to compensate project.json after SQLite save error: %s",
                    comp_exc,
                )
            raise

        logger.info("Saved settings for project '%s' (id=%s).", project.name, project.id)
        return project

    def get_art_bible(self, project: Project) -> ArtBibleProfile:
        """Load the project's Art Bible profile, or return an unsaved default profile."""
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)
        existing = self._art_bible_repository.get_art_bible(db_path, project.id)
        if existing is not None:
            return existing

        default_style = (
            project.defaults.art_style
            if project.defaults.art_style in ART_STYLE_PRESETS
            else "modern_hd_pixel_art"
        )
        default_perspective = (
            project.defaults.perspective
            if project.defaults.perspective in PERSPECTIVE_PRESETS
            else "side_scroller"
        )
        return ArtBibleProfile(
            project_id=project.id,
            art_style=default_style,
            perspective=default_perspective,
        )

    def save_art_bible(self, project: Project, profile: ArtBibleProfile) -> ArtBibleProfile:
        """Persist the project's Art Bible profile to SQLite."""
        if profile.project_id != project.id:
            raise ValidationError("Art Bible profile does not belong to the active project.")
        db_path = project.root_path / PROJECT_DB_RELATIVE_PATH
        ensure_database_up_to_date(db_path)
        profile.updated_at = utc_now()
        self._art_bible_repository.save_art_bible(db_path, profile)
        logger.info("Saved Art Bible for project '%s' (id=%s).", project.name, project.id)
        return profile

    def list_recent_projects(self) -> list[RecentProjectEntry]:
        """Return recently opened or created projects that still exist on disk."""
        if self._recent_store is None:
            return []
        return self._recent_store.list_recent()
