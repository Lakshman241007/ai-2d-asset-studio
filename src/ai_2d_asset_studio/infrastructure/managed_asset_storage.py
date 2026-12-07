"""Project-managed asset storage, streaming SHA-256, staging, and consistency checks."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ai_2d_asset_studio.domain.asset import Asset
from ai_2d_asset_studio.shared.errors import StorageError, ValidationError

ORIGINALS_REL_DIR = Path("assets") / "originals"
THUMBNAILS_REL_DIR = Path("assets") / "thumbnails"
STAGING_REL_DIR = Path("assets") / ".staging"
RECOVERY_REL_DIR = Path("assets") / ".recovery"

_SAFE_EXT_RE = re.compile(r"^\.[a-z0-9]{1,10}$")


@dataclass(frozen=True, slots=True)
class ConsistencyReport:
    """Non-destructive project storage consistency scan results."""

    missing_asset_ids: tuple[str, ...] = ()
    staging_remnants: tuple[Path, ...] = ()
    orphan_originals: tuple[Path, ...] = ()

    @property
    def has_issues(self) -> bool:
        """Return True if any missing files, staging remnants, or orphans were found."""
        return bool(self.missing_asset_ids or self.staging_remnants or self.orphan_originals)


def sanitize_extension(raw_ext: str) -> str:
    """Normalize an extension to lowercase '.ext' if safe, otherwise ''."""
    lowered = raw_ext.strip().lower()
    if not lowered:
        return ""
    if not lowered.startswith("."):
        lowered = f".{lowered}"
    return lowered if _SAFE_EXT_RE.match(lowered) else ""


def resolve_managed_path(project_root: Path, relative_path: str) -> Path:
    """Resolve a project-relative path and enforce strict containment inside project_root."""
    if not relative_path or relative_path.startswith(("/", "\\")) or ":" in relative_path:
        raise ValidationError(f"Unsafe managed path: '{relative_path}'.")

    root_resolved = project_root.expanduser().resolve()
    candidate = (root_resolved / relative_path).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise ValidationError(
            f"Path traversal blocked: '{relative_path}' escapes project root."
        ) from exc
    return candidate


class ManagedAssetStorage:
    """Manages immutable project-local source copies, staging, and recovery."""

    def ensure_directories(self, project_root: Path) -> None:
        """Ensure managed asset subdirectories exist."""
        for rel in (ORIGINALS_REL_DIR, THUMBNAILS_REL_DIR, STAGING_REL_DIR, RECOVERY_REL_DIR):
            (project_root / rel).mkdir(parents=True, exist_ok=True)

    def is_inside_managed_storage(self, project_root: Path, source_path: Path) -> bool:
        """Return True if source_path is inside the project's staging or originals folder."""
        resolved_src = source_path.expanduser().resolve()
        for rel in (STAGING_REL_DIR, ORIGINALS_REL_DIR, RECOVERY_REL_DIR):
            target = (project_root.expanduser().resolve() / rel).resolve()
            try:
                resolved_src.relative_to(target)
                return True
            except ValueError:
                continue
        return False

    def compute_sha256_streaming(
        self,
        source_path: Path,
        *,
        chunk_size: int = 2 * 1024 * 1024,
        cancel_check: Callable[[], None] | None = None,
    ) -> tuple[str, int]:
        """Compute SHA-256 and byte size using bounded streaming reads."""
        hasher = hashlib.sha256()
        total_bytes = 0
        try:
            with source_path.open("rb") as handle:
                while True:
                    if cancel_check is not None:
                        cancel_check()
                    chunk = handle.read(chunk_size)
                    if not chunk:
                        break
                    hasher.update(chunk)
                    total_bytes += len(chunk)
        except OSError as exc:
            raise StorageError(f"Failed to read source file '{source_path.name}': {exc}") from exc
        return hasher.hexdigest(), total_bytes

    def stage_and_verify_copy(
        self,
        project_root: Path,
        source_path: Path,
        expected_sha256: str,
        expected_size: int,
        *,
        chunk_size: int = 2 * 1024 * 1024,
        cancel_check: Callable[[], None] | None = None,
    ) -> Path:
        """Stream-copy source bytes to .staging/<uuid>.part and verify size and SHA-256."""
        self.ensure_directories(project_root)
        staging_dir = project_root / STAGING_REL_DIR
        staging_path = staging_dir / f"{uuid.uuid4().hex}.part"

        hasher = hashlib.sha256()
        copied_bytes = 0
        try:
            with (
                source_path.open("rb") as src_handle,
                staging_path.open("wb") as dst_handle,
            ):
                while True:
                    if cancel_check is not None:
                        cancel_check()
                    chunk = src_handle.read(chunk_size)
                    if not chunk:
                        break
                    dst_handle.write(chunk)
                    hasher.update(chunk)
                    copied_bytes += len(chunk)
                dst_handle.flush()
                os.fsync(dst_handle.fileno())
        except Exception:
            staging_path.unlink(missing_ok=True)
            raise

        actual_sha256 = hasher.hexdigest()
        if copied_bytes != expected_size or actual_sha256 != expected_sha256:
            staging_path.unlink(missing_ok=True)
            raise StorageError(
                f"Source file '{source_path.name}' changed or failed verification during import."
            )

        return staging_path

    def finalize_staged_file(
        self,
        project_root: Path,
        staging_path: Path,
        asset_id: str,
        extension: str,
    ) -> str:
        """Atomically move a verified staging file to assets/originals/<asset_id><ext>."""
        safe_ext = sanitize_extension(extension)
        relative = (ORIGINALS_REL_DIR / f"{asset_id}{safe_ext}").as_posix()
        dest = resolve_managed_path(project_root, relative)

        if dest.exists():
            staging_path.unlink(missing_ok=True)
            raise StorageError(f"Destination collision: '{relative}' already exists.")

        try:
            os.replace(staging_path, dest)
        except OSError as exc:
            staging_path.unlink(missing_ok=True)
            raise StorageError(f"Failed to finalize managed asset copy: {exc}") from exc
        return relative

    def compensate_finalized_file(
        self,
        project_root: Path,
        managed_relative_path: str,
        asset_id: str,
        reason: str,
    ) -> bool:
        """Remove a newly finalized file owned by this import after DB failure.

        If removal fails, writes a non-destructive recovery marker in assets/.recovery/.
        """
        try:
            target = resolve_managed_path(project_root, managed_relative_path)
            originals_root = (project_root / ORIGINALS_REL_DIR).resolve()
            target.relative_to(originals_root)
            if target.is_file():
                target.unlink()
            return True
        except Exception as exc:
            self._write_recovery_marker(project_root, asset_id, managed_relative_path, reason, exc)
            return False

    def _write_recovery_marker(
        self,
        project_root: Path,
        asset_id: str,
        managed_relative_path: str,
        reason: str,
        cleanup_error: Exception,
    ) -> None:
        try:
            self.ensure_directories(project_root)
            marker = project_root / RECOVERY_REL_DIR / f"{asset_id}.json"
            payload = {
                "asset_id": asset_id,
                "managed_relative_path": managed_relative_path,
                "reason": reason,
                "cleanup_error": str(cleanup_error),
                "recorded_at": datetime.now(tz=UTC).isoformat(),
            }
            marker.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError:
            pass

    def scan_consistency(self, project_root: Path, assets: list[Asset]) -> ConsistencyReport:
        """Non-destructively inspect originals and staging for missing or orphaned files."""
        missing_ids: list[str] = []
        known_originals: set[Path] = set()

        for asset in assets:
            if not asset.managed_relative_path:
                missing_ids.append(asset.id)
                continue
            try:
                resolved = resolve_managed_path(project_root, asset.managed_relative_path)
            except ValidationError:
                missing_ids.append(asset.id)
                continue
            if resolved.is_file():
                known_originals.add(resolved)
            else:
                missing_ids.append(asset.id)

        staging_dir = project_root / STAGING_REL_DIR
        staging_remnants = (
            tuple(p for p in staging_dir.iterdir() if p.is_file())
            if staging_dir.is_dir()
            else ()
        )

        originals_dir = project_root / ORIGINALS_REL_DIR
        orphan_originals: list[Path] = []
        if originals_dir.is_dir():
            for p in originals_dir.iterdir():
                if p.is_file() and p.resolve() not in known_originals:
                    orphan_originals.append(p)

        return ConsistencyReport(
            missing_asset_ids=tuple(missing_ids),
            staging_remnants=staging_remnants,
            orphan_originals=tuple(orphan_originals),
        )
