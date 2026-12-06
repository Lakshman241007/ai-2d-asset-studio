"""Shared utilities and domain-independent error types."""

from ai_2d_asset_studio.shared.errors import (
    ConfigurationError,
    CorruptProjectError,
    ProjectAlreadyExistsError,
    ProjectNotFoundError,
    StorageError,
    StudioError,
    UnsupportedSchemaVersionError,
    ValidationError,
)

__all__ = [
    "ConfigurationError",
    "CorruptProjectError",
    "ProjectAlreadyExistsError",
    "ProjectNotFoundError",
    "StorageError",
    "StudioError",
    "UnsupportedSchemaVersionError",
    "ValidationError",
]
