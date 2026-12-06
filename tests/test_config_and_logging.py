"""Tests for configuration loading and structured logging setup."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pytest

from ai_2d_asset_studio.infrastructure.config import AppConfig, load_config
from ai_2d_asset_studio.infrastructure.logging_setup import configure_logging
from ai_2d_asset_studio.main import resolve_config_dir
from ai_2d_asset_studio.shared.errors import ConfigurationError


def test_load_config_defaults_and_local_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("AI2D_LOG_LEVEL", raising=False)
    monkeypatch.delenv("AI2D_RECENT_PROJECTS_LIMIT", raising=False)

    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / "default_config.json").write_text(
        json.dumps(
            {
                "app_name": "AI 2D Asset Studio",
                "log_level": "INFO",
                "recent_projects_limit": 8,
            }
        ),
        encoding="utf-8",
    )
    (cfg_dir / "local_config.json").write_text(
        json.dumps({"log_level": "DEBUG"}),
        encoding="utf-8",
    )

    cfg = load_config(cfg_dir)
    assert isinstance(cfg, AppConfig)
    assert cfg.log_level == "DEBUG"
    assert cfg.recent_projects_limit == 8

    monkeypatch.setenv("AI2D_LOG_LEVEL", "WARNING")
    cfg_env = load_config(cfg_dir)
    assert cfg_env.log_level == "WARNING"


def test_load_config_rejects_invalid_values(tmp_path: Path) -> None:
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / "default_config.json").write_text(
        json.dumps({"log_level": "TRACE_INVALID"}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(cfg_dir)


def test_configure_logging_writes_formatted_file_and_handles_failure(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    logger = configure_logging(log_level="INFO", log_dir=log_dir, force=True)
    log_file = log_dir / "studio.log"
    assert isinstance(logger, logging.Logger)
    assert log_file.is_file()

    test_logger = logging.getLogger("ai_2d_asset_studio.test")
    test_logger.info("Phase 0 logging check")

    for handler in logger.handlers:
        handler.flush()

    contents = log_file.read_text(encoding="utf-8")
    assert "INFO" in contents
    assert "ai_2d_asset_studio.test" in contents
    assert "Phase 0 logging check" in contents

    # Point log_dir to an existing regular file so mkdir fails gracefully
    blocked_path = tmp_path / "not_a_directory"
    blocked_path.write_text("blocker", encoding="utf-8")
    fallback_logger = configure_logging(log_level="INFO", log_dir=blocked_path, force=True)
    assert isinstance(fallback_logger, logging.Logger)
    assert len(fallback_logger.handlers) == 1


def test_configure_logging_repeated_and_forced_reconfiguration(tmp_path: Path) -> None:
    log_dir_1 = tmp_path / "logs1"
    log_dir_2 = tmp_path / "logs2"

    first = configure_logging(log_level="INFO", log_dir=log_dir_1, force=True)
    handler_count = len(first.handlers)
    assert handler_count == 2

    second = configure_logging(log_level="DEBUG", log_dir=log_dir_2, force=False)
    assert second is first
    assert len(second.handlers) == handler_count
    assert second.level == logging.INFO

    reconfigured = configure_logging(log_level="DEBUG", log_dir=log_dir_2, force=True)
    assert reconfigured is first
    assert reconfigured.level == logging.DEBUG
    assert (log_dir_2 / "studio.log").is_file()


def test_load_config_uses_bundled_defaults_when_config_dir_is_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AI2D_LOG_LEVEL", raising=False)
    cfg = load_config(None)
    assert cfg.app_name == "AI 2D Asset Studio"
    assert cfg.log_level == "INFO"


def test_resolve_config_dir_supports_pyinstaller_meipass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle_dir = tmp_path / "bundle"
    bundle_cfg = bundle_dir / "config"
    bundle_cfg.mkdir(parents=True)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle_dir), raising=False)

    assert resolve_config_dir() == bundle_cfg
