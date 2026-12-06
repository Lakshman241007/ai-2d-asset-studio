"""SQLite connection management and project persistence repository."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.infrastructure.migrations import (
    LATEST_DB_SCHEMA_VERSION,
    apply_migrations,
    get_schema_version,
)
from ai_2d_asset_studio.shared.errors import StorageError, UnsupportedSchemaVersionError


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
