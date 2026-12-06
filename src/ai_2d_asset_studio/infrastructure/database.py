"""SQLite connection management, migrations, and repositories."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from ai_2d_asset_studio.domain.art_bible import ArtBibleProfile
from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.infrastructure.migrations import (
    LATEST_DB_SCHEMA_VERSION,
    apply_migrations,
    get_schema_version,
)
from ai_2d_asset_studio.shared.errors import (
    CorruptProjectError,
    StorageError,
    UnsupportedSchemaVersionError,
    ValidationError,
)


def create_connection(db_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and row factory configured."""
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn
    except sqlite3.Error as exc:
        raise StorageError(f"Failed to open SQLite database '{db_path}': {exc}") from exc


def initialize_database(db_path: Path) -> int:
    """Create parent directory if needed, open DB, apply migrations, and return schema version."""
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StorageError(
            f"Failed to create database directory '{db_path.parent}': {exc}"
        ) from exc

    conn = create_connection(db_path)
    try:
        return apply_migrations(conn)
    finally:
        conn.close()


def ensure_database_up_to_date(db_path: Path) -> int:
    """Apply forward-only migrations to an existing project database if needed."""
    if not db_path.is_file():
        raise StorageError(f"Project database file not found: '{db_path}'.")
    conn = create_connection(db_path)
    try:
        return apply_migrations(conn)
    finally:
        conn.close()


def inspect_database_version(db_path: Path) -> int:
    """Read the schema version of an existing database without mutating it."""
    if not db_path.is_file():
        raise StorageError(f"Project database file not found: '{db_path}'.")
    conn = create_connection(db_path)
    try:
        return get_schema_version(conn)
    finally:
        conn.close()


class SqliteProjectRepository:
    """SQLite-backed persistence for Project records."""

    def save_project(self, db_path: Path, project: Project) -> None:
        """Insert or update the project record inside a transaction."""
        conn = create_connection(db_path)
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO projects (
                        id, name, schema_version, defaults_json, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        name = excluded.name,
                        schema_version = excluded.schema_version,
                        defaults_json = excluded.defaults_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        project.id,
                        project.name,
                        project.schema_version,
                        json.dumps(project.defaults.to_dict()),
                        project.created_at.isoformat(),
                        project.updated_at.isoformat(),
                    ),
                )
        except sqlite3.Error as exc:
            raise StorageError(
                f"Failed to persist project '{project.name}' to SQLite: {exc}"
            ) from exc
        finally:
            conn.close()

    def verify_project_database(self, db_path: Path) -> int:
        """Verify that an existing project database is readable and has a supported version."""
        version = inspect_database_version(db_path)
        if version < 1:
            raise StorageError(f"Project database '{db_path}' is uninitialized.")
        if version > LATEST_DB_SCHEMA_VERSION:
            raise UnsupportedSchemaVersionError(
                f"Project database schema version {version} is not supported "
                f"(supported: 1..{LATEST_DB_SCHEMA_VERSION})."
            )
        return version


class SqliteArtBibleRepository:
    """SQLite-backed persistence for project Art Bible profiles."""

    def get_art_bible(self, db_path: Path, project_id: str) -> ArtBibleProfile | None:
        """Load the Art Bible profile for project_id, or None if not yet created."""
        conn = create_connection(db_path)
        try:
            row = conn.execute(
                """
                SELECT
                    project_id,
                    visual_direction,
                    art_style,
                    custom_art_style,
                    perspective,
                    custom_perspective,
                    palette_notes,
                    lighting_notes,
                    outline_notes,
                    texture_notes,
                    character_consistency_notes,
                    reference_paths_json,
                    updated_at
                FROM art_bibles
                WHERE project_id = ?
                """,
                (project_id,),
            ).fetchone()
            if row is None:
                return None

            raw_refs = json.loads(str(row["reference_paths_json"]))
            refs = (
                tuple(str(item) for item in raw_refs if isinstance(item, str))
                if isinstance(raw_refs, list)
                else ()
            )
            parsed_updated = datetime.fromisoformat(str(row["updated_at"]))
            if parsed_updated.tzinfo is None:
                parsed_updated = parsed_updated.replace(tzinfo=UTC)

            return ArtBibleProfile(
                project_id=str(row["project_id"]),
                visual_direction=str(row["visual_direction"]),
                art_style=str(row["art_style"]),
                custom_art_style=str(row["custom_art_style"]),
                perspective=str(row["perspective"]),
                custom_perspective=str(row["custom_perspective"]),
                palette_notes=str(row["palette_notes"]),
                lighting_notes=str(row["lighting_notes"]),
                outline_notes=str(row["outline_notes"]),
                texture_notes=str(row["texture_notes"]),
                character_consistency_notes=str(row["character_consistency_notes"]),
                reference_paths=refs,
                updated_at=parsed_updated,
            )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to load Art Bible profile: {exc}") from exc
        except (json.JSONDecodeError, ValueError, ValidationError) as exc:
            raise CorruptProjectError(
                f"Malformed Art Bible record for project '{project_id}': {exc}"
            ) from exc
        finally:
            conn.close()

    def save_art_bible(self, db_path: Path, profile: ArtBibleProfile) -> None:
        """Insert or update the Art Bible profile inside a transaction."""
        conn = create_connection(db_path)
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO art_bibles (
                        project_id,
                        visual_direction,
                        art_style,
                        custom_art_style,
                        perspective,
                        custom_perspective,
                        palette_notes,
                        lighting_notes,
                        outline_notes,
                        texture_notes,
                        character_consistency_notes,
                        reference_paths_json,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id) DO UPDATE SET
                        visual_direction = excluded.visual_direction,
                        art_style = excluded.art_style,
                        custom_art_style = excluded.custom_art_style,
                        perspective = excluded.perspective,
                        custom_perspective = excluded.custom_perspective,
                        palette_notes = excluded.palette_notes,
                        lighting_notes = excluded.lighting_notes,
                        outline_notes = excluded.outline_notes,
                        texture_notes = excluded.texture_notes,
                        character_consistency_notes = excluded.character_consistency_notes,
                        reference_paths_json = excluded.reference_paths_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        profile.project_id,
                        profile.visual_direction,
                        profile.art_style,
                        profile.custom_art_style,
                        profile.perspective,
                        profile.custom_perspective,
                        profile.palette_notes,
                        profile.lighting_notes,
                        profile.outline_notes,
                        profile.texture_notes,
                        profile.character_consistency_notes,
                        json.dumps(list(profile.reference_paths)),
                        profile.updated_at.isoformat(),
                    ),
                )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to save Art Bible profile: {exc}") from exc
        finally:
            conn.close()
