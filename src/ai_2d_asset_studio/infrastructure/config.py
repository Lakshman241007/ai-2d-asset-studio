"""Application configuration loading with safe defaults and local/env overrides."""

from __future__ import annotations

import importlib.resources
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_2d_asset_studio.shared.errors import ConfigurationError

_VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


def _default_app_data_dir() -> Path:
    """Return an OS-appropriate user-local application data directory."""
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "AI2DAssetStudio"
    return Path.home() / ".ai_2d_asset_studio"


def _default_projects_directory() -> Path:
    """Return a sensible default parent folder for new projects."""
    documents = Path.home() / "Documents"
    if documents.exists():
        return documents / "AI2DAssetStudioProjects"
    return Path.home() / "AI2DAssetStudioProjects"


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Resolved application configuration."""

    app_name: str = "AI 2D Asset Studio"
    log_level: str = "INFO"
    recent_projects_limit: int = 10
    default_projects_dir: Path = _default_projects_directory()
    log_dir: Path = _default_app_data_dir() / "logs"
    state_dir: Path = _default_app_data_dir() / "state"
    window_min_width: int = 1024
    window_min_height: int = 680

    def __post_init__(self) -> None:
        if self.log_level not in _VALID_LOG_LEVELS:
            raise ConfigurationError(
                f"Invalid log_level '{self.log_level}'. "
                f"Expected one of: {', '.join(sorted(_VALID_LOG_LEVELS))}."
            )
        if self.recent_projects_limit < 1 or self.recent_projects_limit > 100:
            raise ConfigurationError("recent_projects_limit must be between 1 and 100.")
        if self.window_min_width < 640 or self.window_min_height < 480:
            raise ConfigurationError("Window minimum dimensions must be at least 640x480.")


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except OSError as exc:
        raise ConfigurationError(f"Failed to read configuration file '{path}': {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigurationError(f"Invalid JSON in configuration file '{path}': {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigurationError(f"Configuration file '{path}' must contain a JSON object.")
    return data


def _read_bundled_default_config() -> dict[str, Any]:
    """Load default_config.json bundled inside the package, if available."""
    try:
        resource = importlib.resources.files("ai_2d_asset_studio").joinpath("default_config.json")
        if not resource.is_file():
            return {}
        data = json.loads(resource.read_text(encoding="utf-8"))
    except (ModuleNotFoundError, OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def load_config(config_dir: Path | None = None) -> AppConfig:
    """Load configuration from bundled/repo defaults, optional local_config.json, and env vars."""
    merged: dict[str, Any] = _read_bundled_default_config()

    if config_dir is not None:
        default_file = config_dir / "default_config.json"
        if default_file.is_file():
            merged.update(_read_json_file(default_file))

        local_file = config_dir / "local_config.json"
        if local_file.is_file():
            merged.update(_read_json_file(local_file))

    app_data = _default_app_data_dir()

    app_name = str(merged.get("app_name") or "AI 2D Asset Studio")
    log_level = str(os.environ.get("AI2D_LOG_LEVEL") or merged.get("log_level") or "INFO").upper()

    raw_limit = os.environ.get("AI2D_RECENT_PROJECTS_LIMIT") or merged.get(
        "recent_projects_limit", 10
    )
    try:
        recent_projects_limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError("recent_projects_limit must be an integer.") from exc

    raw_projects_dir = os.environ.get("AI2D_DEFAULT_PROJECTS_DIR") or merged.get(
        "default_projects_dir"
    )
    default_projects_dir = (
        Path(str(raw_projects_dir)).expanduser()
        if raw_projects_dir
        else _default_projects_directory()
    )

    raw_log_dir = os.environ.get("AI2D_LOG_DIR") or merged.get("log_dir")
    log_dir = Path(str(raw_log_dir)).expanduser() if raw_log_dir else app_data / "logs"

    raw_state_dir = os.environ.get("AI2D_STATE_DIR") or merged.get("state_dir")
    state_dir = Path(str(raw_state_dir)).expanduser() if raw_state_dir else app_data / "state"

    try:
        window_min_width = int(merged.get("window_min_width", 1024))
        window_min_height = int(merged.get("window_min_height", 680))
    except (TypeError, ValueError) as exc:
        raise ConfigurationError("Window dimensions must be integers.") from exc

    return AppConfig(
        app_name=app_name,
        log_level=log_level,
        recent_projects_limit=recent_projects_limit,
        default_projects_dir=default_projects_dir,
        log_dir=log_dir,
        state_dir=state_dir,
        window_min_width=window_min_width,
        window_min_height=window_min_height,
    )
