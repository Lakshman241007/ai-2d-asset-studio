"""Application-wide exception hierarchy for AI 2D Asset Studio."""


class StudioError(Exception):
    """Base exception for all expected application errors."""


class ValidationError(StudioError):
    """Raised when user input or domain invariants fail validation."""


class ProjectNotFoundError(StudioError):
    """Raised when a project directory or metadata file cannot be found."""


class ProjectAlreadyExistsError(StudioError):
    """Raised when creating a project would overwrite an existing directory or project."""


class CorruptProjectError(StudioError):
    """Raised when project metadata is malformed or unreadable."""


class UnsupportedSchemaVersionError(StudioError):
    """Raised when a project's schema version is newer or unsupported by this build."""


class StorageError(StudioError):
    """Raised when filesystem or SQLite persistence operations fail."""


class ConfigurationError(StudioError):
    """Raised when application configuration cannot be loaded or validated."""


class DuplicateAssetError(StudioError):
    """Raised when an asset with an identical SHA-256 already exists in the project."""
