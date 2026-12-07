"""Offscreen UI flow tests for Phase 1 Dashboard, Workspace, Settings, Art Bible, and Jobs."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton, QWidget

from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.job import JobStatus
from ai_2d_asset_studio.domain.project import ProjectDefaults
from ai_2d_asset_studio.infrastructure.config import AppConfig
from ai_2d_asset_studio.infrastructure.job_runner import JobContext, QtJobRunner
from ai_2d_asset_studio.infrastructure.project_storage import RecentProjectsStore
from ai_2d_asset_studio.presentation.dialogs import CreateProjectDialog
from ai_2d_asset_studio.presentation.main_window import MainWindow


def _ensure_app() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


def test_phase1_navigation_settings_and_art_bible_flows(tmp_path: Path) -> None:
    _ensure_app()

    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    project_service = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    job_service = JobService(QtJobRunner(max_threads=1))

    created = project_service.create_project(
        "Phase1Game",
        config.default_projects_dir,
        defaults=ProjectDefaults(art_style="modern_hd_pixel_art", perspective="isometric"),
    )

    window = MainWindow(config=config, project_service=project_service, job_service=job_service)

    # Before opening project, project-scoped tabs are disabled
    assert not window._nav_buttons["workspace"].isEnabled()
    assert not window._nav_buttons["art_bible"].isEnabled()
    assert not window._nav_buttons["settings"].isEnabled()

    # Open project -> workspace becomes active
    window._open_project_path(created.root_path)
    assert window.active_project() is not None
    assert window._nav_buttons["workspace"].isEnabled()
    assert window._nav_buttons["art_bible"].isEnabled()
    assert window._nav_buttons["settings"].isEnabled()

    # Navigate to Settings, edit description, save, verify persistence
    assert window.navigate_to("settings")
    window._settings_view._description_edit.setPlainText("Phase 1 test description")
    assert window._settings_view.has_unsaved_changes()
    window._settings_view._on_save_clicked()
    assert not window._settings_view.has_unsaved_changes()

    # Navigate to Art Bible, edit notes without reference images, save
    assert window.navigate_to("art_bible")
    window._art_bible_view._palette_edit.setPlainText("Muted forest greens")
    assert window._art_bible_view.has_unsaved_changes()
    window._art_bible_view._on_save_clicked()
    assert not window._art_bible_view.has_unsaved_changes()

    # Planned module buttons remain disabled
    planned = [
        btn
        for btn in window.findChildren(QPushButton)
        if btn.objectName() == "NavButton" and "(Planned" in btn.text()
    ]
    assert len(planned) >= 6
    assert all(not btn.isEnabled() for btn in planned)

    # Reopen and verify saved values
    reopened = project_service.open_project(created.root_path)
    assert reopened.defaults.description == "Phase 1 test description"
    assert project_service.get_art_bible(reopened).palette_notes == "Muted forest greens"

    assert window.close()


@pytest.mark.parametrize(
    ("legacy_style", "legacy_perspective"),
    [
        ("pixel_art", "ui_flat"),
        ("vector_clean", "side_scroller"),
        ("chibi_2d", "top_down"),
        ("future_style_v9", "future_cam_v9"),
    ],
)
def test_settings_preserves_legacy_and_unknown_presets(
    tmp_path: Path, legacy_style: str, legacy_perspective: str
) -> None:
    _ensure_app()
    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    service = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    project = service.create_project(
        f"Legacy_{legacy_style}",
        config.default_projects_dir,
        defaults=ProjectDefaults(art_style=legacy_style, perspective=legacy_perspective),
    )

    window = MainWindow(config=config, project_service=service)
    window.show()
    window._open_project_path(project.root_path)
    assert window.navigate_to("settings")

    # Change unrelated setting and save -> legacy style and perspective must be preserved
    window._settings_view._description_edit.setPlainText("Edited description only")
    window._settings_view._on_save_clicked()

    reopened = service.open_project(project.root_path)
    assert reopened.defaults.art_style == legacy_style
    assert reopened.defaults.perspective == legacy_perspective
    assert reopened.defaults.description == "Edited description only"
    assert window.close()


def test_create_project_dialog_uses_centralized_presets(tmp_path: Path) -> None:
    _ensure_app()
    dialog = CreateProjectDialog(default_location=tmp_path)
    style_keys = [
        dialog._art_style_combo.itemData(i) for i in range(dialog._art_style_combo.count())
    ]
    persp_keys = [
        dialog._perspective_combo.itemData(i) for i in range(dialog._perspective_combo.count())
    ]
    assert "modern_hd_pixel_art" in style_keys
    assert "isometric" in persp_keys
    assert "pixel_art" not in style_keys
    dialog.close()


def test_art_bible_custom_presets_and_reference_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ensure_app()
    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    service = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    project = service.create_project("CustomBibleProj", config.default_projects_dir)

    valid_ref = tmp_path / "valid_ref.png"
    valid_ref.write_bytes(b"fake-png-bytes")
    missing_ref = tmp_path / "missing_ref.png"
    inaccessible_dir_ref = tmp_path / "not_a_file_dir"
    inaccessible_dir_ref.mkdir()

    window = MainWindow(config=config, project_service=service)
    window.show()
    window._open_project_path(project.root_path)
    assert window.navigate_to("art_bible")

    view = window._art_bible_view
    view._style_combo.setCurrentIndex(view._style_combo.findData("custom"))
    view._custom_style_edit.setText("Woodcut Line Art")
    view._perspective_combo.setCurrentIndex(view._perspective_combo.findData("custom"))
    view._custom_perspective_edit.setText("Oblique 30")

    # Add valid, missing, and directory (inaccessible as file) references
    for ref in (valid_ref, missing_ref, inaccessible_dir_ref):
        view._add_reference_item(str(ref))
    view._mark_dirty()
    view._on_save_clicked()

    # Reopen and verify all reference paths and custom style/perspective are preserved
    reopened = service.open_project(project.root_path)
    loaded_bible = service.get_art_bible(reopened)
    assert loaded_bible.art_style == "custom"
    assert loaded_bible.custom_art_style == "Woodcut Line Art"
    assert loaded_bible.perspective == "custom"
    assert loaded_bible.custom_perspective == "Oblique 30"
    assert loaded_bible.reference_paths == (
        str(valid_ref),
        str(missing_ref),
        str(inaccessible_dir_ref),
    )

    # Binding into view warns about missing/inaccessible without deleting paths
    view.set_profile(loaded_bible, str(reopened.root_path))
    assert view._banner.isVisible()
    assert "[Missing / Inaccessible]" in view._refs_list.item(1).text()
    assert "[Missing / Inaccessible]" in view._refs_list.item(2).text()
    assert view.build_profile().reference_paths == loaded_bible.reference_paths
    assert window.close()


def test_settings_reset_invalid_canvas_and_navigation_close_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ensure_app()
    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    service = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    project = service.create_project("GuardProj", config.default_projects_dir)

    window = MainWindow(config=config, project_service=service)
    window.show()

    # Cannot navigate to workspace/settings/art_bible without an open project
    assert window.navigate_to("workspace") is False
    assert window.navigate_to("settings") is False
    assert window.navigate_to("art_bible") is False

    # Missing/invalid project path shows dashboard error banner
    def _fake_critical(
        _parent: QWidget | None, _title: str, _text: str
    ) -> QMessageBox.StandardButton:
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "critical", _fake_critical)
    window._open_project_path(tmp_path / "NonExistentProject")
    assert window._dashboard_view._banner.isVisible()

    # Open valid project and test invalid canvas dimensions + reset
    window._open_project_path(project.root_path)
    assert window.navigate_to("settings")
    sview = window._settings_view
    sview._custom_canvas_check.setChecked(True)
    sview._canvas_width_spin.setValue(0)
    sview._on_save_clicked()
    assert sview._banner.isVisible()

    sview.reset_from_project()
    assert not sview.has_unsaved_changes()

    # Make dirty and cancel navigation / close
    sview._description_edit.setPlainText("Unsaved edit")
    assert sview.has_unsaved_changes()

    def _fake_warning_cancel(
        _parent: QWidget | None,
        _title: str,
        _text: str,
        *_buttons: QMessageBox.StandardButton,
    ) -> QMessageBox.StandardButton:
        return QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(QMessageBox, "warning", _fake_warning_cancel)
    assert window.navigate_to("dashboard") is False

    close_event = QCloseEvent()
    window.closeEvent(close_event)
    assert not close_event.isAccepted()

    # Now discard and close cleanly
    def _fake_warning_discard(
        _parent: QWidget | None,
        _title: str,
        _text: str,
        *_buttons: QMessageBox.StandardButton,
    ) -> QMessageBox.StandardButton:
        return QMessageBox.StandardButton.Discard

    monkeypatch.setattr(QMessageBox, "warning", _fake_warning_discard)
    window.closeEvent(close_event)
    assert close_event.isAccepted()


def test_jobs_view_in_place_updates_sections_cancel_visibility_and_error_expansion(
    tmp_path: Path,
) -> None:
    app = _ensure_app()
    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    service = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    job_service = JobService(QtJobRunner(max_threads=1))
    window = MainWindow(config=config, project_service=service, job_service=job_service)
    window.show()
    assert window.navigate_to("jobs")
    jview = window._jobs_view

    started = threading.Event()
    release = threading.Event()

    def _cancellable_task(ctx: JobContext) -> None:
        started.set()
        ctx.report_progress(20, "Step 1")
        release.wait(timeout=2.0)
        ctx.report_progress(80, "Step 2")

    job1 = job_service.submit_job("t1", "Cancellable Job", _cancellable_task, cancellable=True)
    assert started.wait(timeout=2.0)
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and job1.progress != 20:
        app.processEvents()
        time.sleep(0.01)

    row_before = jview._rows[job1.id]
    assert row_before._cancel_btn.isVisible()
    assert jview._active_layout.count() == 1

    release.set()
    while time.monotonic() < deadline + 1.0 and job1.status != JobStatus.SUCCEEDED:
        app.processEvents()
        time.sleep(0.01)

    # Row was updated in place (same widget instance), moved to completed, cancel hidden
    assert jview._rows[job1.id] is row_before
    assert not row_before._cancel_btn.isVisible()
    assert jview._active_layout.count() == 0
    assert jview._completed_layout.count() == 1

    # Non-cancellable failing job: cancel hidden, error summary expandable
    def _raise_boom(_ctx: JobContext) -> None:
        raise RuntimeError("Boom!")

    fail_job = job_service.submit_job(
        "t2",
        "Non-cancellable Fail",
        _raise_boom,
        cancellable=False,
    )
    assert not jview._rows[fail_job.id]._cancel_btn.isVisible()
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline and fail_job.status != JobStatus.FAILED:
        app.processEvents()
        time.sleep(0.01)

    fail_row = jview._rows[fail_job.id]
    assert fail_row._toggle_error_btn.isVisible()
    assert not fail_row._error_label.isVisible()
    fail_row._toggle_error_details()
    assert fail_row._error_label.isVisible()
    assert "Boom!" in fail_row._error_label.text()

    assert window.close()
