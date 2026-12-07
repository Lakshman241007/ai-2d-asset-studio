"""Application entry point for AI 2D Asset Studio."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from ai_2d_asset_studio.application.asset_service import AssetService
from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.application.media_import_service import MediaImportService
from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.infrastructure.config import AppConfig, load_config
from ai_2d_asset_studio.infrastructure.logging_setup import configure_logging
from ai_2d_asset_studio.infrastructure.project_storage import RecentProjectsStore
from ai_2d_asset_studio.presentation.main_window import MainWindow
from ai_2d_asset_studio.presentation.theme import DARK_STYLESHEET

logger = logging.getLogger(__name__)


def resolve_config_dir() -> Path | None:
    """Locate configuration directory across PyInstaller bundles, source checkouts, and CWD."""
    candidates: list[Path] = []

    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and isinstance(meipass, str):
        candidates.append(Path(meipass) / "config")

    candidates.append(Path(__file__).resolve().parents[2] / "config")
    candidates.append(Path.cwd() / "config")

    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None


def create_application(argv: list[str] | None = None) -> tuple[QApplication, MainWindow, AppConfig]:
    """Wire configuration, logging, services, and the PySide6 main window."""
    config = load_config(resolve_config_dir())
    configure_logging(log_level=config.log_level, log_dir=config.log_dir)
    logger.info("Starting %s", config.app_name)

    app = QApplication.instance()
    if app is None:
        app = QApplication(argv if argv is not None else sys.argv)
    assert isinstance(app, QApplication)
    app.setApplicationName(config.app_name)
    app.setStyleSheet(DARK_STYLESHEET)

    recent_store = RecentProjectsStore(
        state_dir=config.state_dir,
        limit=config.recent_projects_limit,
    )
    project_service = ProjectService(recent_store=recent_store)
    job_service = JobService()
    asset_service = AssetService()
    import_service = MediaImportService()
    window = MainWindow(
        config=config,
        project_service=project_service,
        job_service=job_service,
        asset_service=asset_service,
        import_service=import_service,
    )
    return app, window, config


def main() -> int:
    """Launch AI 2D Asset Studio desktop application."""
    app, window, _ = create_application()
    window.show()
    exit_code = app.exec()
    logger.info("Exiting AI 2D Asset Studio with code %d", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
