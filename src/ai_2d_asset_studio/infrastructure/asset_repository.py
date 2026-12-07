"""SQLite-backed Asset repository for Phase 2."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_2d_asset_studio.domain.asset import Asset, AssetCategory, AssetStatus
from ai_2d_asset_studio.domain.media_metadata import (
    ImportStatus,
    MediaKind,
    MediaMetadata,
    PreviewStatus,
)
from ai_2d_asset_studio.domain.project import utc_now
from ai_2d_asset_studio.infrastructure.database import create_connection
from ai_2d_asset_studio.shared.errors import (
    CorruptProjectError,
    DuplicateAssetError,
    StorageError,
    ValidationError,
)

_ALLOWED_SORT_COLUMNS: dict[str, str] = {
    "name": "COALESCE(NULLIF(original_filename, ''), name)",
    "imported_at": "COALESCE(NULLIF(imported_at, ''), created_at)",
    "byte_size": "byte_size",
    "media_kind": "media_kind",
    "width": "COALESCE(width, 0)",
    "height": "COALESCE(height, 0)",
    "duration_ms": "COALESCE(duration_ms, 0)",
}

_ASSET_SELECT_COLUMNS = """
    id, project_id, name, category, status,
    art_style_profile_id, perspective_profile_id,
    created_at, updated_at,
    original_filename, managed_relative_path, media_kind, extension, mime_type,
    byte_size, sha256, width, height, color_mode, has_alpha, is_animated,
    duration_ms, frame_count, fps_numerator, fps_denominator,
    container_format, video_codec, audio_codec,
    import_status, preview_status, warnings_json, metadata_json,
    error_summary, imported_at
"""


def _parse_dt(raw: Any, fallback: datetime) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        return fallback
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _opt_bool(raw: Any) -> bool | None:
    if raw is None:
        return None
    return bool(int(raw))


def _row_to_asset(row: sqlite3.Row) -> Asset:
    try:
        now = utc_now()
        created_at = _parse_dt(row["created_at"], now)
        updated_at = _parse_dt(row["updated_at"], created_at)
        imported_at = _parse_dt(row["imported_at"], created_at)

        raw_warnings = json.loads(str(row["warnings_json"] or "[]"))
        warnings = (
            tuple(str(w) for w in raw_warnings if isinstance(w, str))
            if isinstance(raw_warnings, list)
            else ()
        )

        metadata = MediaMetadata(
            width=row["width"],
            height=row["height"],
            color_mode=row["color_mode"],
            has_alpha=_opt_bool(row["has_alpha"]),
            is_animated=_opt_bool(row["is_animated"]),
            duration_ms=row["duration_ms"],
            frame_count=row["frame_count"],
            fps_numerator=row["fps_numerator"],
            fps_denominator=row["fps_denominator"],
            container_format=row["container_format"],
            video_codec=row["video_codec"],
            audio_codec=row["audio_codec"],
            extra_json=str(row["metadata_json"] or "{}"),
        )

        return Asset(
            id=str(row["id"]),
            project_id=str(row["project_id"]),
            name=str(row["name"]),
            category=AssetCategory(str(row["category"])),
            status=AssetStatus(str(row["status"])),
            art_style_profile_id=row["art_style_profile_id"],
            perspective_profile_id=row["perspective_profile_id"],
            created_at=created_at,
            updated_at=updated_at,
            original_filename=str(row["original_filename"] or row["name"]),
            managed_relative_path=str(row["managed_relative_path"] or ""),
            media_kind=MediaKind(str(row["media_kind"] or MediaKind.UNKNOWN.value)),
            extension=str(row["extension"] or ""),
            mime_type=row["mime_type"],
            byte_size=int(row["byte_size"] or 0),
            sha256=str(row["sha256"] or ""),
            metadata=metadata,
            import_status=ImportStatus(str(row["import_status"] or ImportStatus.AVAILABLE.value)),
            preview_status=PreviewStatus(str(row["preview_status"] or PreviewStatus.PENDING.value)),
            warnings=warnings,
            error_summary=row["error_summary"],
            imported_at=imported_at,
        )
    except (json.JSONDecodeError, ValueError, ValidationError) as exc:
        raise CorruptProjectError(f"Malformed asset record in database: {exc}") from exc


class SqliteAssetRepository:
    """Transactional SQLite repository for Asset records."""

    def create_asset(self, db_path: Path, asset: Asset) -> None:
        """Persist a new Asset record, raising DuplicateAssetError on project SHA-256 collision."""
        conn = create_connection(db_path)
        try:
            with conn:
                if asset.sha256:
                    existing = conn.execute(
                        "SELECT id FROM assets WHERE project_id = ? AND sha256 = ?",
                        (asset.project_id, asset.sha256),
                    ).fetchone()
                    if existing is not None:
                        raise DuplicateAssetError(
                            f"An asset with identical content already exists (id={existing['id']})."
                        )

                m = asset.metadata
                conn.execute(
                    """
                    INSERT INTO assets (
                        id, project_id, name, category, status,
                        art_style_profile_id, perspective_profile_id,
                        created_at, updated_at,
                        original_filename, managed_relative_path, media_kind, extension,
                        mime_type, byte_size, sha256,
                        width, height, color_mode, has_alpha, is_animated,
                        duration_ms, frame_count, fps_numerator, fps_denominator,
                        container_format, video_codec, audio_codec,
                        import_status, preview_status, warnings_json, metadata_json,
                        error_summary, imported_at
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        asset.id,
                        asset.project_id,
                        asset.name,
                        asset.category.value,
                        asset.status.value,
                        asset.art_style_profile_id,
                        asset.perspective_profile_id,
                        asset.created_at.isoformat(),
                        asset.updated_at.isoformat(),
                        asset.original_filename,
                        asset.managed_relative_path,
                        asset.media_kind.value,
                        asset.extension,
                        asset.mime_type,
                        asset.byte_size,
                        asset.sha256,
                        m.width,
                        m.height,
                        m.color_mode,
                        None if m.has_alpha is None else int(m.has_alpha),
                        None if m.is_animated is None else int(m.is_animated),
                        m.duration_ms,
                        m.frame_count,
                        m.fps_numerator,
                        m.fps_denominator,
                        m.container_format,
                        m.video_codec,
                        m.audio_codec,
                        asset.import_status.value,
                        asset.preview_status.value,
                        json.dumps(list(asset.warnings)),
                        m.extra_json,
                        asset.error_summary,
                        asset.imported_at.isoformat(),
                    ),
                )
        except DuplicateAssetError:
            raise
        except sqlite3.IntegrityError as exc:
            if "idx_assets_unique_project_sha256" in str(exc):
                raise DuplicateAssetError(
                    "An asset with identical content already exists in this project."
                ) from exc
            raise StorageError(f"Failed to create asset '{asset.name}': {exc}") from exc
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to create asset '{asset.name}': {exc}") from exc
        finally:
            conn.close()

    def get_by_id(self, db_path: Path, asset_id: str) -> Asset | None:
        """Fetch an Asset by ID, or None if not found."""
        conn = create_connection(db_path)
        try:
            row = conn.execute(
                f"SELECT {_ASSET_SELECT_COLUMNS} FROM assets WHERE id = ?",
                (asset_id,),
            ).fetchone()
            return _row_to_asset(row) if row is not None else None
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to query asset '{asset_id}': {exc}") from exc
        finally:
            conn.close()

    def find_by_sha256(self, db_path: Path, project_id: str, sha256: str) -> Asset | None:
        """Find an existing asset in project_id matching sha256."""
        if not sha256:
            return None
        conn = create_connection(db_path)
        try:
            row = conn.execute(
                f"SELECT {_ASSET_SELECT_COLUMNS} FROM assets WHERE project_id = ? AND sha256 = ?",
                (project_id, sha256),
            ).fetchone()
            return _row_to_asset(row) if row is not None else None
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to check duplicate SHA-256: {exc}") from exc
        finally:
            conn.close()

    def list_assets(
        self,
        db_path: Path,
        project_id: str,
        *,
        search: str = "",
        media_kind: MediaKind | None = None,
        category: AssetCategory | None = None,
        import_status: ImportStatus | None = None,
        sort_by: str = "imported_at",
        sort_desc: bool = True,
        limit: int = 500,
        offset: int = 0,
    ) -> list[Asset]:
        """List project assets with parameterized filtering and allowlisted sorting."""
        sort_expr = _ALLOWED_SORT_COLUMNS.get(sort_by)
        if sort_expr is None:
            raise ValidationError(f"Unsupported sort column: '{sort_by}'.")

        where_clauses, params = self._build_filter_clause(
            project_id=project_id,
            search=search,
            media_kind=media_kind,
            category=category,
            import_status=import_status,
        )
        direction = "DESC" if sort_desc else "ASC"
        sql = (
            f"SELECT {_ASSET_SELECT_COLUMNS} FROM assets "
            f"WHERE {' AND '.join(where_clauses)} "
            f"ORDER BY {sort_expr} {direction}, id ASC "
            f"LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])

        conn = create_connection(db_path)
        try:
            rows = conn.execute(sql, params).fetchall()
            return [_row_to_asset(row) for row in rows]
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to list assets: {exc}") from exc
        finally:
            conn.close()

    def count_assets(
        self,
        db_path: Path,
        project_id: str,
        *,
        search: str = "",
        media_kind: MediaKind | None = None,
        category: AssetCategory | None = None,
        import_status: ImportStatus | None = None,
    ) -> int:
        """Count matching project assets."""
        where_clauses, params = self._build_filter_clause(
            project_id=project_id,
            search=search,
            media_kind=media_kind,
            category=category,
            import_status=import_status,
        )
        sql = f"SELECT COUNT(*) AS cnt FROM assets WHERE {' AND '.join(where_clauses)}"
        conn = create_connection(db_path)
        try:
            row = conn.execute(sql, params).fetchone()
            return int(row["cnt"]) if row is not None else 0
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to count assets: {exc}") from exc
        finally:
            conn.close()

    def update_preview_status(
        self,
        db_path: Path,
        asset_id: str,
        preview_status: PreviewStatus,
        error_summary: str | None = None,
        *,
        clear_error: bool = False,
    ) -> None:
        """Update an asset's preview_status without touching original source metadata."""
        conn = create_connection(db_path)
        try:
            with conn:
                if clear_error:
                    conn.execute(
                        """
                        UPDATE assets
                        SET preview_status = ?, error_summary = NULL, updated_at = ?
                        WHERE id = ?
                        """,
                        (preview_status.value, utc_now().isoformat(), asset_id),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE assets
                        SET preview_status = ?, error_summary = COALESCE(?, error_summary),
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            preview_status.value,
                            error_summary,
                            utc_now().isoformat(),
                            asset_id,
                        ),
                    )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to update preview status for '{asset_id}': {exc}") from exc
        finally:
            conn.close()

    def mark_import_status(
        self,
        db_path: Path,
        asset_id: str,
        import_status: ImportStatus,
        error_summary: str | None = None,
    ) -> None:
        """Update an asset's import_status (e.g. AVAILABLE -> MISSING)."""
        conn = create_connection(db_path)
        try:
            with conn:
                conn.execute(
                    """
                    UPDATE assets
                    SET import_status = ?, error_summary = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        import_status.value,
                        error_summary,
                        utc_now().isoformat(),
                        asset_id,
                    ),
                )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to update import status for '{asset_id}': {exc}") from exc
        finally:
            conn.close()

    @staticmethod
    def _build_filter_clause(
        *,
        project_id: str,
        search: str,
        media_kind: MediaKind | None,
        category: AssetCategory | None,
        import_status: ImportStatus | None,
    ) -> tuple[list[str], list[Any]]:
        clauses = ["project_id = ?"]
        params: list[Any] = [project_id]

        cleaned_search = search.strip()
        if cleaned_search:
            escaped = (
                cleaned_search.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            like = f"%{escaped}%"
            clauses.append(
                "(original_filename LIKE ? ESCAPE '\\' OR name LIKE ? ESCAPE '\\' "
                "OR extension LIKE ? ESCAPE '\\' "
                "OR COALESCE(video_codec, '') LIKE ? ESCAPE '\\' "
                "OR COALESCE(container_format, '') LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like, like])

        if media_kind is not None:
            clauses.append("media_kind = ?")
            params.append(str(media_kind))
        if category is not None:
            clauses.append("category = ?")
            params.append(str(category))
        if import_status is not None:
            clauses.append("import_status = ?")
            params.append(str(import_status))

        return clauses, params
