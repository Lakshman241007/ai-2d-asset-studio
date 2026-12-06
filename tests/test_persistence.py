"""Tests for SQLite initialization, foreign keys, and schema migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from ai_2d_asset_studio.infrastructure.database import (
    SqliteProjectRepository,
    create_connection,
    initialize_database,
    inspect_database_version,
)
from ai_2d_asset_studio.infrastructure.migrations import (
    LATEST_DB_SCHEMA_VERSION,
    MIGRATIONS,
    Migration,
    apply_migrations,
    get_schema_version,
)
from ai_2d_asset_studio.shared.errors import StorageError, UnsupportedSchemaVersionError


def test_fresh_database_initialization_and_idempotency(tmp_path: Path) -> None:
    db_path = tmp_path / "database" / "project.sqlite"
    version = initialize_database(db_path)

    assert version == LATEST_DB_SCHEMA_VERSION
    assert inspect_database_version(db_path) == LATEST_DB_SCHEMA_VERSION

    # Re-applying migrations on an up-to-date DB should be a safe no-op.
    conn = create_connection(db_path)
    try:
        assert apply_migrations(conn) == LATEST_DB_SCHEMA_VERSION
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"schema_migrations", "projects", "assets"}.issubset(tables)
    finally:
        conn.close()


def test_foreign_key_enforcement_is_active(tmp_path: Path) -> None:
    db_path = tmp_path / "project.sqlite"
    initialize_database(db_path)

    conn = create_connection(db_path)
    try:
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_enabled == 1

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO assets (
                    id, project_id, name, category, status, created_at, updated_at
                )
                VALUES ('CH-001', 'nonexistent-project', 'Hero', 'characters', 'draft', 't', 't')
                """
            )
    finally:
        conn.close()


def test_newer_schema_version_raises_unsupported_error(tmp_path: Path) -> None:
    db_path = tmp_path / "future.sqlite"
    initialize_database(db_path)

    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO schema_migrations (version, description, applied_at)
                VALUES (?, 'Future migration', '2026-01-01T00:00:00+00:00')
                """,
                (LATEST_DB_SCHEMA_VERSION + 5,),
            )
        assert get_schema_version(conn) == LATEST_DB_SCHEMA_VERSION + 5
        with pytest.raises(UnsupportedSchemaVersionError):
            apply_migrations(conn)
    finally:
        conn.close()


def test_failed_multi_statement_migration_rolls_back_atomically_and_retries(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "atomic.sqlite"
    initialize_database(db_path)

    next_version = LATEST_DB_SCHEMA_VERSION + 1
    broken_next = Migration(
        version=next_version,
        description="Broken migration",
        statements=(
            "CREATE TABLE temp_m_next (id INTEGER PRIMARY KEY)",
            "CREATE TABLE broken (",
        ),
    )
    fixed_next = Migration(
        version=next_version,
        description="Fixed migration",
        statements=("CREATE TABLE temp_m_next (id INTEGER PRIMARY KEY)",),
    )

    conn = create_connection(db_path)
    try:
        with pytest.raises(StorageError):
            apply_migrations(conn, migrations=(*MIGRATIONS, broken_next))

        assert get_schema_version(conn) == LATEST_DB_SCHEMA_VERSION
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'temp_m_next'"
        ).fetchone()
        assert row is None

        # Database remains usable and retrying a corrected migration succeeds.
        new_version = apply_migrations(conn, migrations=(*MIGRATIONS, fixed_next))
        assert new_version == next_version
        row_after = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'temp_m_next'"
        ).fetchone()
        assert row_after is not None
    finally:
        conn.close()


def test_verify_project_database_supports_current_older_and_rejects_future(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "versions.sqlite"
    initialize_database(db_path)
    repo = SqliteProjectRepository()

    # Current supported schema
    assert repo.verify_project_database(db_path) == LATEST_DB_SCHEMA_VERSION

    # Older supported schema (DB at current while latest supported is +1)
    monkeypatch.setattr(
        "ai_2d_asset_studio.infrastructure.database.LATEST_DB_SCHEMA_VERSION",
        LATEST_DB_SCHEMA_VERSION + 1,
    )
    assert repo.verify_project_database(db_path) == LATEST_DB_SCHEMA_VERSION

    # Unsupported future schema
    monkeypatch.undo()
    conn = create_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO schema_migrations (version, description, applied_at)
                VALUES (?, 'Future', '2026-01-01T00:00:00+00:00')
                """,
                (LATEST_DB_SCHEMA_VERSION + 2,),
            )
    finally:
        conn.close()

    with pytest.raises(UnsupportedSchemaVersionError):
        repo.verify_project_database(db_path)
