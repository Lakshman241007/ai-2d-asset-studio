"""Headless PySide6 smoke test using Qt's offscreen platform."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton, QWidget

from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.infrastructure.config import AppConfig
from ai_2d_asset_studio.infrastructure.project_storage import RecentProjectsStore
from ai_2d_asset_studio.presentation.dialogs import CreateProjectDialog
from ai_2d_asset_studio.presentation.main_window import MainWindow
from ai_2d_asset_studio.shared.errors import ValidationError


def test_main_window_launches_offscreen_and_closes_cleanly(tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    service = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    window = MainWindow(config=config, project_service=service)

    assert window.windowTitle() == "AI 2D Asset Studio"
    planned_buttons = [
        btn
        for btn in window.findChildren(QPushButton)
        if btn.objectName() == "NavButton" and not btn.isEnabled()
    ]
    assert len(planned_buttons) >= 5
    assert window.close()


def test_create_project_dialog_rejects_blank_location_and_preserves_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if QApplication.instance() is None:
        QApplication([])

    warnings: list[str] = []

    def _fake_warning(
        _parent: QWidget | None, title: str, text: str
    ) -> QMessageBox.StandardButton:
        warnings.append(f"{title}: {text}")
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", _fake_warning)

    dialog = CreateProjectDialog(default_location=tmp_path)
    dialog._name_input.setText("MyGame")
    dialog._location_input.setText("   ")
    dialog.accept()

    assert len(warnings) == 1
    assert "Invalid Project Location" in warnings[0]
    assert dialog.project_name() == "MyGame"
    with pytest.raises(ValidationError):
        dialog.project_location()
    dialog.close()
