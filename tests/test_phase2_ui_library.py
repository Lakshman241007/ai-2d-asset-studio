"""Offscreen UI tests for Phase 2 Asset Library, import flow, filters, and inspector."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication, QDialog, QPushButton

from ai_2d_asset_studio.application.asset_service import AssetService
from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.application.media_import_service import (
    ImportCandidate,
    ImportDecision,
    ImportSummary,
    MediaImportService,
)
from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.asset import AssetCategory
from ai_2d_asset_studio.domain.media_metadata import (
    IngestionLimits,
    MediaKind,
    MediaMetadata,
    PreviewStatus,
)
from ai_2d_asset_studio.infrastructure.config import AppConfig
from ai_2d_asset_studio.infrastructure.job_runner import QtJobRunner
from ai_2d_asset_studio.infrastructure.managed_asset_storage import resolve_managed_path
from ai_2d_asset_studio.infrastructure.media.image_probe import ProbeOutcome
from ai_2d_asset_studio.infrastructure.media.video_probe import FFprobeVideoAdapter
from ai_2d_asset_studio.infrastructure.project_storage import RecentProjectsStore
from ai_2d_asset_studio.presentation.dialogs import ImportSummaryDialog
from ai_2d_asset_studio.presentation.main_window import MainWindow


def _ensure_app() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


def test_asset_library_import_grid_list_filter_inspector_and_missing_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _ensure_app()
    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    proj_svc = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    job_svc = JobService(QtJobRunner(max_threads=1))
    asset_svc = AssetService()
    import_svc = MediaImportService()

    project = proj_svc.create_project("LibProj", config.default_projects_dir)

    img1 = tmp_path / "knight_idle.png"
    img2 = tmp_path / "castle_bg.jpg"
    Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(img1, format="PNG")
    Image.new("RGB", (320, 180), (0, 128, 255)).save(img2, format="JPEG")

    window = MainWindow(
        config=config,
        project_service=proj_svc,
        job_service=job_svc,
        asset_service=asset_svc,
        import_service=import_svc,
    )
    window.show()
    window._open_project_path(project.root_path)

    # Asset Library nav is enabled; Phase 3+ planned buttons remain disabled
    assert window._nav_buttons["assets"].isEnabled()
    planned = [
        btn
        for btn in window.findChildren(QPushButton)
        if btn.objectName() == "NavButton" and "(Planned" in btn.text()
    ]
    assert len(planned) >= 6
    assert all(not btn.isEnabled() for btn in planned)

    assert window.navigate_to("assets")
    lib = window._asset_library_view
    assert lib._content_stack.currentIndex() == 0  # Empty library state

    # Auto-accept ImportSummaryDialog
    def _accept_dialog(_self: ImportSummaryDialog) -> int:
        return int(QDialog.DialogCode.Accepted)

    def _select_character(_self: ImportSummaryDialog) -> AssetCategory:
        return AssetCategory.CHARACTER

    monkeypatch.setattr(ImportSummaryDialog, "exec", _accept_dialog)
    monkeypatch.setattr(ImportSummaryDialog, "selected_category", _select_character)

    window.start_import_paths([img1, img2])

    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and lib._grid_widget.count() < 2:
        app.processEvents()
        time.sleep(0.01)

    assert asset_svc.count_assets(project) == 2
    assert lib._grid_widget.count() == 2
    assert lib._table_widget.rowCount() == 2

    # Switch to List view
    lib.set_view_mode(grid=False)
    assert lib._content_stack.currentIndex() == 3

    # Search filtering + no-results reset
    lib._search_edit.setText("knight")
    assert len(lib._assets) == 1
    assert lib._inspector._filename_val.text() == "knight_idle.png"
    assert lib._inspector._dims_val.text() == "64×64"
    assert lib._inspector._duration_val.text() == "—"

    lib._search_edit.setText("nonexistent_asset_xyz")
    assert lib._content_stack.currentIndex() == 1  # No-results empty state
    lib.reset_filters()
    assert len(lib._assets) == 2

    # Missing source detection on project reopen
    imported = asset_svc.list_assets(project)
    resolve_managed_path(project.root_path, imported[0].managed_relative_path).unlink()
    window._open_project_path(project.root_path)
    assert window.navigate_to("assets")
    assert lib._consistency_banner.isVisible()

    assert window.close()


def test_import_summary_dialog_filters_sorting_clipboard_video_and_thumb_regen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _ensure_app()
    config = AppConfig(
        default_projects_dir=tmp_path / "projects",
        log_dir=tmp_path / "logs",
        state_dir=tmp_path / "state",
    )
    proj_svc = ProjectService(recent_store=RecentProjectsStore(config.state_dir))
    job_svc = JobService(QtJobRunner(max_threads=1))
    asset_svc = AssetService()
    video_adapter = FFprobeVideoAdapter()
    import_svc = MediaImportService(video_adapter=video_adapter)

    # 1. ImportSummaryDialog disables Import button when 0 importable items
    empty_summary = ImportSummary(
        candidates=(
            ImportCandidate(
                source_path=tmp_path / "bad.bin",
                original_filename="bad.bin",
                decision=ImportDecision.REJECTED,
                reason="Unsupported extension",
            ),
        )
    )
    dlg_empty = ImportSummaryDialog(empty_summary)
    assert dlg_empty.selected_category() == AssetCategory.ITEM
    ok_btns = [b for b in dlg_empty.findChildren(QPushButton) if b.objectName() == "PrimaryButton"]
    assert ok_btns and not ok_btns[0].isEnabled()
    dlg_empty.close()

    # 2. Import an image (with thumbnail failure) + mocked video
    project = proj_svc.create_project("FullLibProj", config.default_projects_dir)
    img = tmp_path / "alpha_sprite.png"
    Image.new("RGBA", (64, 64), (10, 200, 100, 255)).save(img, format="PNG")
    vid = tmp_path / "boss_intro.mp4"
    vid.write_bytes(b"video-bytes" * 20)

    def _fake_probe_video(_path: Path, _limits: IngestionLimits) -> ProbeOutcome:
        return ProbeOutcome(
            media_kind=MediaKind.VIDEO,
            mime_type="video/mp4",
            metadata=MediaMetadata(
                width=1280,
                height=720,
                duration_ms=2500,
                fps_numerator=30,
                fps_denominator=1,
                container_format="mp4",
                video_codec="h264",
                audio_codec="aac",
            ),
        )

    monkeypatch.setattr(video_adapter, "probe_video", _fake_probe_video)

    summary_img = import_svc.prepare_import_summary(proj_svc.open_project(project.root_path), [img])
    summary_vid = import_svc.prepare_import_summary(proj_svc.open_project(project.root_path), [vid])

    # Fail thumbnail on first import to verify fallback + regeneration in UI
    def _fail_thumb(_src: Path, _dst: Path, _limits: IngestionLimits) -> None:
        raise RuntimeError("boom")

    with monkeypatch.context() as m:
        m.setattr(import_svc._image_adapter, "generate_thumbnail", _fail_thumb)
        res_img = import_svc.execute_import_batch(project, summary_img, AssetCategory.CHARACTER)
    res_vid = import_svc.execute_import_batch(project, summary_vid, AssetCategory.EFFECT)

    img_asset = res_img.imported_assets[0]
    vid_asset = res_vid.imported_assets[0]
    assert img_asset.preview_status == PreviewStatus.FAILED
    assert vid_asset.preview_status == PreviewStatus.NOT_SUPPORTED

    window = MainWindow(
        config=config,
        project_service=proj_svc,
        job_service=job_svc,
        asset_service=asset_svc,
        import_service=import_svc,
    )
    window.show()
    window._open_project_path(project.root_path)
    assert window.navigate_to("assets")
    lib = window._asset_library_view

    # Kind filter -> VIDEO shows video metadata in Inspector
    lib._kind_filter.setCurrentIndex(lib._kind_filter.findData(MediaKind.VIDEO))
    assert len(lib._assets) == 1
    assert lib._inspector._filename_val.text() == "boss_intro.mp4"
    assert "2.5s" in lib._inspector._duration_val.text()
    assert "30 fps" in lib._inspector._duration_val.text()
    assert lib._inspector._codec_val.text() == "h264 / aac"

    # Copy SHA-256 button populates clipboard
    lib._inspector._copy_sha()
    clipboard = QApplication.clipboard()
    assert clipboard is not None
    assert clipboard.text() == vid_asset.sha256

    # Category filter -> CHARACTER shows failed-thumbnail image with Regenerate button
    lib._kind_filter.setCurrentIndex(0)
    lib._category_filter.setCurrentIndex(lib._category_filter.findData(AssetCategory.CHARACTER))
    assert len(lib._assets) == 1
    assert lib._inspector._warning_banner.isVisible()
    assert lib._inspector._regen_btn.isVisible()

    # Regenerate preview off UI thread and verify PreviewStatus becomes READY
    lib._inspector._regen_btn.click()
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        app.processEvents()
        current = asset_svc.get_asset(project, img_asset.id)
        if current is not None and current.preview_status == PreviewStatus.READY:
            break
        time.sleep(0.01)

    app.processEvents()
    updated = asset_svc.get_asset(project, img_asset.id)
    assert updated is not None
    assert updated.preview_status == PreviewStatus.READY
    assert not lib._inspector._regen_btn.isVisible()

    # Status filter & Sort (Name A-Z)
    lib.reset_filters()
    lib._status_filter.setCurrentIndex(1)  # AVAILABLE
    assert len(lib._assets) == 2
    lib._sort_combo.setCurrentIndex(lib._sort_combo.findData("name:asc"))
    assert [a.original_filename for a in lib._assets] == ["alpha_sprite.png", "boss_intro.mp4"]

    assert window.close()
