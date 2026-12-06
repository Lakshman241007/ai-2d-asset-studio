"""Explicit, versioned, atomic SQLite schema migrations."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

from ai_2d_asset_studio.shared.errors import StorageError, UnsupportedSchemaVersionError


@dataclass(frozen=True, slots=True)
class Migration:
    """Represents a single forward schema migration."""

    version: int
    description: str
    statements: tuple[str, ...]


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        version=1,
        description="Initialize schema_migrations, projects, and assets foundation tables",
        statements=(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                defaults_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                status TEXT NOT NULL,
                art_style_profile_id TEXT,
                perspective_profile_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
            """,
        ),
    ),
    Migration(
        version=2,
        description="Add art_bibles table for project-level style and perspective profiles",
        statements=(
            """
            CREATE TABLE IF NOT EXISTS art_bibles (
                project_id TEXT PRIMARY KEY,
                visual_direction TEXT NOT NULL DEFAULT '',
                art_style TEXT NOT NULL DEFAULT 'modern_hd_pixel_art',
                custom_art_style TEXT NOT NULL DEFAULT '',
                perspective TEXT NOT NULL DEFAULT 'side_scroller',
                custom_perspective TEXT NOT NULL DEFAULT '',
                palette_notes TEXT NOT NULL DEFAULT '',
                lighting_notes TEXT NOT NULL DEFAULT '',
                outline_notes TEXT NOT NULL DEFAULT '',
                texture_notes TEXT NOT NULL DEFAULT '',
                character_consistency_notes TEXT NOT NULL DEFAULT '',
                reference_paths_json TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
            """,
        ),
    ),
)

LATEST_DB_SCHEMA_VERSION = MIGRATIONS[-1].version


def get_schema_version(conn: sqlite3.Connection) -> int:
    """Return the current database schema version (0 if uninitialized)."""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
    ).fetchone()
    if row is None:
        return 0

    version_row = conn.execute(
        "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
    ).fetchone()
    return int(version_row["version"]) if version_row is not None else 0


def apply_migrations(
    conn: sqlite3.Connection,
    migrations: tuple[Migration, ...] = MIGRATIONS,
) -> int:
    """Apply all pending migrations atomically inside explicit transactions."""
    if not migrations:
        return get_schema_version(conn)

    latest_supported = migrations[-1].version
    prev_isolation = conn.isolation_level
    try:
        current_version = get_schema_version(conn)
        if current_version > latest_supported:
            raise UnsupportedSchemaVersionError(
                f"Database schema version {current_version} is newer than supported "
                f"version {latest_supported}."
            )

        conn.isolation_level = None
        for migration in migrations:
            if migration.version <= current_version:
                continue

            conn.execute("BEGIN")
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version INTEGER PRIMARY KEY,
                        description TEXT NOT NULL,
                        applied_at TEXT NOT NULL
                    )
                    """
                )
                for statement in migration.statements:
                    conn.execute(statement)

                conn.execute(
                    """
                    INSERT INTO schema_migrations (version, description, applied_at)
                    VALUES (?, ?, ?)
                    """,
                    (
                        migration.version,
                        migration.description,
                        datetime.now(tz=UTC).isoformat(),
                    ),
                )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

            current_version = migration.version

        return current_version
    except UnsupportedSchemaVersionError:
        raise
    except sqlite3.Error as exc:
        raise StorageError(f"Database migration failed: {exc}") from exc
    finally:
        conn.isolation_level = prev_isolation
