"""Project domain model and validation rules."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_2d_asset_studio.shared.errors import (
    CorruptProjectError,
    UnsupportedSchemaVersionError,
    ValidationError,
)

CURRENT_SCHEMA_VERSION = 1

_MAX_PROJECT_NAME_LENGTH = 100
_INVALID_WINDOWS_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(tz=UTC)


def validate_project_name(name: str) -> str:
    """Validate and normalize a project name for safe cross-platform/Windows filesystem use."""
    if not isinstance(name, str):
        raise ValidationError("Project name must be a string.")

    cleaned = name.strip()
    if not cleaned:
        raise ValidationError("Project name cannot be empty.")

    if len(cleaned) > _MAX_PROJECT_NAME_LENGTH:
        raise ValidationError(
            f"Project name must be at most {_MAX_PROJECT_NAME_LENGTH} characters."
        )

    if cleaned in {".", ".."}:
        raise ValidationError("Project name cannot be '.' or '..'.")

    if cleaned.endswith("."):
        raise ValidationError("Project name cannot end with a period.")

    if _INVALID_WINDOWS_CHARS_RE.search(cleaned):
        raise ValidationError(
            'Project name contains invalid characters (< > : " / \\ | ? * or control characters).'
        )

    stem = cleaned.split(".")[0].upper()
    if stem in _WINDOWS_RESERVED_NAMES:
        raise ValidationError(f"Project name '{cleaned}' is a reserved Windows device name.")

    return cleaned


def resolve_project_root(name: str, parent_dir: Path) -> Path:
    """Resolve a project's root directory safely, preventing path traversal."""
    cleaned_name = validate_project_name(name)
    resolved_parent = parent_dir.expanduser().resolve()
    candidate = (resolved_parent / cleaned_name).resolve()

    if candidate.parent != resolved_parent:
        raise ValidationError("Invalid project path: path traversal is not allowed.")

    return candidate


@dataclass(frozen=True, slots=True)
class ProjectDefaults:
    """Project-level default settings for style, perspective, canvas, and export target."""

    art_style: str = "unspecified"
    perspective: str = "unspecified"
    target_engine: str = "generic"
    fps: int = 12
    description: str = ""
    canvas_width: int | None = None
    canvas_height: int | None = None
    transparency_mode: str = "alpha_rgba"

    def __post_init__(self) -> None:
        if self.fps <= 0 or self.fps > 240:
            raise ValidationError("Default FPS must be between 1 and 240.")
        if (self.canvas_width is None) != (self.canvas_height is None):
            raise ValidationError("Both canvas width and canvas height must be set together.")
        if self.canvas_width is not None and (
            self.canvas_width < 1 or self.canvas_width > 16384
        ):
            raise ValidationError("Canvas width must be between 1 and 16384 pixels.")
        if self.canvas_height is not None and (
            self.canvas_height < 1 or self.canvas_height > 16384
        ):
            raise ValidationError("Canvas height must be between 1 and 16384 pixels.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize defaults to a JSON-compatible dictionary."""
        return {
            "art_style": self.art_style,
            "perspective": self.perspective,
            "target_engine": self.target_engine,
            "fps": self.fps,
            "description": self.description,
            "canvas_width": self.canvas_width,
            "canvas_height": self.canvas_height,
            "transparency_mode": self.transparency_mode,
        }

    @classmethod
    def from_dict(cls, data: Any) -> ProjectDefaults:
        """Deserialize defaults from a dictionary, raising CorruptProjectError on bad types."""
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise CorruptProjectError("Project 'defaults' field must be a JSON object.")

        art_style = data.get("art_style", "unspecified")
        perspective = data.get("perspective", "unspecified")
        target_engine = data.get("target_engine", "generic")
        fps = data.get("fps", 12)
        description = data.get("description", "")
        canvas_width = data.get("canvas_width")
        canvas_height = data.get("canvas_height")
        transparency_mode = data.get("transparency_mode", "alpha_rgba")

        if not all(
            isinstance(v, str)
            for v in (art_style, perspective, target_engine, description, transparency_mode)
        ):
            raise CorruptProjectError("Project defaults string fields must be strings.")
        if isinstance(fps, bool) or not isinstance(fps, int):
            raise CorruptProjectError("Project defaults 'fps' must be an integer.")
        for dim_name, dim_val in (
            ("canvas_width", canvas_width),
            ("canvas_height", canvas_height),
        ):
            if dim_val is not None and (isinstance(dim_val, bool) or not isinstance(dim_val, int)):
                raise CorruptProjectError(
                    f"Project defaults '{dim_name}' must be an integer or null."
                )

        try:
            return cls(
                art_style=art_style,
                perspective=perspective,
                target_engine=target_engine,
                fps=fps,
                description=description,
                canvas_width=canvas_width,
                canvas_height=canvas_height,
                transparency_mode=transparency_mode,
            )
        except ValidationError as exc:
            raise CorruptProjectError(str(exc)) from exc


@dataclass(slots=True)
class Project:
    """Core Project aggregate root."""

    id: str
    name: str
    root_path: Path
    schema_version: int
    created_at: datetime
    updated_at: datetime
    defaults: ProjectDefaults = field(default_factory=ProjectDefaults)

    @classmethod
    def create_new(
        cls,
        name: str,
        root_path: Path,
        defaults: ProjectDefaults | None = None,
    ) -> Project:
        """Construct a new Project instance with a fresh UUID and UTC timestamps."""
        cleaned_name = validate_project_name(name)
        now = utc_now()
        return cls(
            id=str(uuid.uuid4()),
            name=cleaned_name,
            root_path=root_path.resolve(),
            schema_version=CURRENT_SCHEMA_VERSION,
            created_at=now,
            updated_at=now,
            defaults=defaults or ProjectDefaults(),
        )

    def update_defaults(self, defaults: ProjectDefaults) -> None:
        """Update project defaults and refresh the updated_at timestamp."""
        self.defaults = defaults
        self.updated_at = utc_now()

    def to_dict(self) -> dict[str, Any]:
        """Serialize project metadata for project.json storage."""
        return {
            "id": self.id,
            "name": self.name,
            "root_path": str(self.root_path),
            "schema_version": self.schema_version,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "defaults": self.defaults.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Any, actual_root_path: Path) -> Project:
        """Deserialize and validate project metadata loaded from disk."""
        if not isinstance(data, dict):
            raise CorruptProjectError("Project metadata must be a JSON object.")

        schema_version = data.get("schema_version")
        if isinstance(schema_version, bool) or not isinstance(schema_version, int):
            raise CorruptProjectError(
                "Project metadata is missing a valid integer 'schema_version'."
            )

        if schema_version < 1 or schema_version > CURRENT_SCHEMA_VERSION:
            raise UnsupportedSchemaVersionError(
                f"Project schema version {schema_version} is not supported "
                f"(supported: 1..{CURRENT_SCHEMA_VERSION})."
            )

        raw_id = data.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise CorruptProjectError("Project metadata is missing a valid 'id'.")
        try:
            uuid.UUID(raw_id)
        except ValueError as exc:
            raise CorruptProjectError(f"Project 'id' is not a valid UUID: {raw_id}") from exc

        raw_name = data.get("name")
        if not isinstance(raw_name, str):
            raise CorruptProjectError("Project metadata is missing a valid 'name'.")
        try:
            validated_name = validate_project_name(raw_name)
        except ValidationError as exc:
            raise CorruptProjectError(f"Invalid project name in metadata: {exc}") from exc

        created_at = _parse_timestamp(data.get("created_at"), "created_at")
        updated_at = _parse_timestamp(data.get("updated_at"), "updated_at")
        defaults = ProjectDefaults.from_dict(data.get("defaults"))

        return cls(
            id=raw_id,
            name=validated_name,
            root_path=actual_root_path.resolve(),
            schema_version=schema_version,
            created_at=created_at,
            updated_at=updated_at,
            defaults=defaults,
        )


def _parse_timestamp(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise CorruptProjectError(f"Project metadata is missing '{field_name}'.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise CorruptProjectError(
            f"Project metadata field '{field_name}' is not a valid ISO-8601 timestamp."
        ) from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)
