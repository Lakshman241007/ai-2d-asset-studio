"""Main PySide6 desktop application shell for Phase 1."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.application.asset_service import AssetService
from ai_2d_asset_studio.application.job_service import JobService
from ai_2d_asset_studio.application.media_import_service import (
    ImportBatchResult,
    ImportSummary,
    MediaImportService,
)
from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.art_bible import ArtBibleProfile
from ai_2d_asset_studio.domain.job import JobStatus
from ai_2d_asset_studio.domain.project import Project, ProjectDefaults
from ai_2d_asset_studio.infrastructure.job_runner import JobContext
from ai_2d_asset_studio.presentation.components import StatusBadge
from ai_2d_asset_studio.presentation.dialogs import CreateProjectDialog, ImportSummaryDialog
from ai_2d_asset_studio.presentation.views import (
    ArtBibleView,
    AssetLibraryView,
    DashboardView,
    JobsView,
    ProjectSettingsView,
    ProjectWorkspaceView,
)
from ai_2d_asset_studio.shared.errors import StudioError


class ShellConfig(Protocol):
    """Minimal configuration interface required by the desktop shell."""

    @property
    def app_name(self) -> str: ...

    @property
    def window_min_width(self) -> int: ...

    @property
    def window_min_height(self) -> int: ...

    @property
    def default_projects_dir(self) -> Path: ...


_PLANNED_SECTIONS: tuple[tuple[str, str], ...] = (
    ("Source Media (Planned — Phase 3)", "External provider and archive import workflows."),
    ("Frame Extraction (Planned — Phase 4)", "Extract and sample video frames."),
    ("Image Refinement (Planned — Phase 5)", "Non-destructive crop, pad, and alpha cleanup."),
    ("Animation Studio (Planned — Phase 6)", "Timeline, playback, and pivot editing."),
    ("Quality Validator (Planned — Phase 9)", "Technical and heuristic QA checks."),
    ("Export Manager (Planned — Phase 10)", "Sprite sheets and engine export packages."),
)


class MainWindow(QMainWindow):
    """Phase 2 desktop shell: navigation rail, Asset Library, workspace, settings, Art Bible."""

    _probe_ready = Signal(object, object)
    _import_completed = Signal(object)
    _thumbnail_regenerated = Signal(str)

    def __init__(
        self,
        config: ShellConfig,
        project_service: ProjectService,
        job_service: JobService | None = None,
        asset_service: AssetService | None = None,
        import_service: MediaImportService | None = None,
    ) -> None:
        super().__init__()
        self._config = config
        self._project_service = project_service
        self._job_service = job_service or JobService()
        self._asset_service = asset_service or AssetService()
        self._import_service = import_service or MediaImportService()
        self._active_project: Project | None = None
        self._nav_buttons: dict[str, QPushButton] = {}
        self._current_section: str = "dashboard"

        self.setWindowTitle(config.app_name)
        self.setMinimumSize(config.window_min_width, config.window_min_height)

        self._breadcrumb_label = QLabel("Home / Dashboard")
        self._breadcrumb_label.setObjectName("SubtitleLabel")
        self._project_pill = StatusBadge("No Project", variant="neutral")

        self._build_menu_bar()
        self._build_central_ui()
        self._connect_signals()
        self._refresh_recent_projects()
        self._update_navigation_state()
        self.navigate_to("dashboard")

    def _build_menu_bar(self) -> None:
        file_menu = self.menuBar().addMenu("&File")

        new_action = QAction("&New Project...", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._on_create_project)
        file_menu.addAction(new_action)

        open_action = QAction("&Open Project...", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self._on_open_project_dialog)
        file_menu.addAction(open_action)

        self._close_action = QAction("&Close Project", self)
        self._close_action.triggered.connect(self._on_close_project)
        file_menu.addAction(self._close_action)

        self._import_action = QAction("&Import Media...", self)
        self._import_action.setShortcut(QKeySequence("Ctrl+I"))
        self._import_action.triggered.connect(self._on_import_media_requested)
        file_menu.addAction(self._import_action)

        file_menu.addSeparator()

        exit_action = QAction("E&xit", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        view_menu = self.menuBar().addMenu("&Navigate")
        for key, label, shortcut in (
            ("dashboard", "Home / &Dashboard", "Ctrl+1"),
            ("workspace", "Project &Workspace", "Ctrl+2"),
            ("assets", "Asset &Library", "Ctrl+3"),
            ("art_bible", "&Art Bible", "Ctrl+4"),
            ("settings", "Project &Settings", "Ctrl+5"),
            ("jobs", "&Jobs / Activity", "Ctrl+6"),
        ):
            action = QAction(label, self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(lambda _checked=False, k=key: self.navigate_to(k))
            view_menu.addAction(action)

    def _build_central_ui(self) -> None:
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_sidebar())

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        right_layout.addWidget(self._build_top_bar())

        self._stack = QStackedWidget()
        self._dashboard_view = DashboardView()
        self._workspace_view = ProjectWorkspaceView()
        self._asset_library_view = AssetLibraryView(self._asset_service)
        self._art_bible_view = ArtBibleView()
        self._settings_view = ProjectSettingsView()
        self._jobs_view = JobsView(self._job_service)

        self._views: dict[str, QWidget] = {
            "dashboard": self._dashboard_view,
            "workspace": self._workspace_view,
            "assets": self._asset_library_view,
            "art_bible": self._art_bible_view,
            "settings": self._settings_view,
            "jobs": self._jobs_view,
        }
        for widget in self._views.values():
            self._stack.addWidget(widget)

        right_layout.addWidget(self._stack, stretch=1)
        root_layout.addWidget(right_panel, stretch=1)
        self.setCentralWidget(root)

        self._job_status_badge = StatusBadge("Jobs: Idle", variant="neutral")
        self.statusBar().addPermanentWidget(self._job_status_badge)
        self.statusBar().showMessage("Ready — No project open")

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(256)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(6)

        title = QLabel(self._config.app_name)
        title.setObjectName("SidebarTitle")
        layout.addWidget(title)

        phase_badge = QLabel("Phase 1 — Desktop UX Foundation")
        phase_badge.setObjectName("MutedLabel")
        layout.addWidget(phase_badge)

        nav_header = QLabel("WORKSPACE")
        nav_header.setObjectName("SectionHeader")
        layout.addWidget(nav_header)

        for key, label in (
            ("dashboard", "Home / Dashboard"),
            ("workspace", "Project Workspace"),
            ("assets", "Asset Library"),
            ("art_bible", "Art Bible"),
            ("settings", "Project Settings"),
            ("jobs", "Jobs / Activity"),
        ):
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setProperty("active", False)
            btn.clicked.connect(lambda _checked=False, k=key: self.navigate_to(k))
            self._nav_buttons[key] = btn
            layout.addWidget(btn)

        planned_header = QLabel("PLANNED MODULES")
        planned_header.setObjectName("SectionHeader")
        layout.addWidget(planned_header)

        for label, tooltip in _PLANNED_SECTIONS:
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setEnabled(False)
            btn.setToolTip(tooltip)
            layout.addWidget(btn)

        layout.addStretch(1)
        return sidebar

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(24, 10, 24, 10)
        layout.setSpacing(10)

        layout.addWidget(self._breadcrumb_label, stretch=1)
        layout.addWidget(self._project_pill)
        return bar

    def _connect_signals(self) -> None:
        self._dashboard_view.create_project_requested.connect(self._on_create_project)
        self._dashboard_view.open_project_requested.connect(self._on_open_project_dialog)
        self._dashboard_view.open_recent_requested.connect(self._open_project_path)
        self._dashboard_view.refresh_requested.connect(self._refresh_recent_projects)

        self._workspace_view.open_settings_requested.connect(
            lambda: self.navigate_to("settings")
        )
        self._workspace_view.open_art_bible_requested.connect(
            lambda: self.navigate_to("art_bible")
        )
        self._workspace_view.open_jobs_requested.connect(lambda: self.navigate_to("jobs"))
        self._workspace_view.close_project_requested.connect(self._on_close_project)

        self._settings_view.save_requested.connect(self._on_save_settings)
        self._settings_view.dirty_changed.connect(self._on_dirty_changed)

        self._art_bible_view.save_requested.connect(self._on_save_art_bible)
        self._art_bible_view.dirty_changed.connect(self._on_dirty_changed)

        self._asset_library_view.import_requested.connect(self._on_import_media_requested)
        self._asset_library_view.regenerate_preview_requested.connect(
            self._on_regenerate_thumbnail_requested
        )
        self._probe_ready.connect(self._on_probe_summary_ready)
        self._import_completed.connect(self._on_import_batch_completed)
        self._thumbnail_regenerated.connect(self._on_thumbnail_regenerated)

        self._job_service.job_updated.connect(self._on_job_updated)

    def navigate_to(self, section: str) -> bool:
        """Navigate to a named workspace section, checking unsaved changes first."""
        if section not in self._views:
            return False
        if (
            section in {"workspace", "assets", "art_bible", "settings"}
            and self._active_project is None
        ):
            return False
        if section != self._current_section and not self._confirm_leave_current_section():
            return False

        self._current_section = section
        self._stack.setCurrentWidget(self._views[section])
        for key, btn in self._nav_buttons.items():
            btn.setProperty("active", key == section)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self._update_top_bar()
        return True

    def _confirm_leave_current_section(self) -> bool:
        if self._current_section == "settings":
            return self._settings_view.confirm_leave()
        if self._current_section == "art_bible":
            return self._art_bible_view.confirm_leave()
        return True

    def _has_any_unsaved_changes(self) -> bool:
        return (
            self._settings_view.has_unsaved_changes()
            or self._art_bible_view.has_unsaved_changes()
        )

    def _confirm_discard_all_unsaved(self) -> bool:
        if not self._settings_view.confirm_leave():
            return False
        return self._art_bible_view.confirm_leave()

    def _update_navigation_state(self) -> None:
        has_project = self._active_project is not None
        for key in ("workspace", "assets", "art_bible", "settings"):
            self._nav_buttons[key].setEnabled(has_project)
        self._close_action.setEnabled(has_project)
        self._import_action.setEnabled(has_project)
        self._update_top_bar()

    def _update_top_bar(self) -> None:
        section_titles = {
            "dashboard": "Home / Dashboard",
            "workspace": "Project Workspace",
            "assets": "Asset Library",
            "art_bible": "Art Bible",
            "settings": "Project Settings",
            "jobs": "Jobs / Activity",
        }
        title = section_titles.get(self._current_section, self._current_section)
        if self._active_project is None:
            self._breadcrumb_label.setText(title)
            self._project_pill.setText("No Project")
            self._project_pill.set_variant("neutral")
            return

        self._breadcrumb_label.setText(f"{self._active_project.name}  ›  {title}")
        if self._has_any_unsaved_changes():
            self._project_pill.setText("Unsaved Changes")
            self._project_pill.set_variant("warning")
        else:
            self._project_pill.setText(self._active_project.name)
            self._project_pill.set_variant("success")

    def _on_dirty_changed(self, _dirty: bool) -> None:
        if self._active_project is not None:
            self._workspace_view.set_project(
                self._active_project, dirty=self._has_any_unsaved_changes()
            )
        self._update_top_bar()

    def _refresh_recent_projects(self) -> None:
        entries = self._project_service.list_recent_projects()
        self._dashboard_view.set_recent_projects(entries)

    def _bind_active_project(self, project: Project | None) -> None:
        self._active_project = project
        self._workspace_view.set_project(project)
        self._settings_view.set_project(project)

        if project is None:
            self._art_bible_view.set_profile(None)
            self._asset_library_view.set_project(None)
            self.statusBar().showMessage("Ready — No project open")
        else:
            profile = self._project_service.get_art_bible(project)
            self._art_bible_view.set_profile(profile, str(project.root_path))
            consistency = self._asset_service.scan_consistency(project, mark_missing=True)
            self._asset_library_view.set_project(project, consistency=consistency)
            self.statusBar().showMessage(f"Active project: {project.name} ({project.root_path})")

        self._update_navigation_state()

    def _on_create_project(self) -> None:
        if self._active_project is not None and not self._confirm_discard_all_unsaved():
            return

        dialog = CreateProjectDialog(self._config.default_projects_dir, parent=self)
        while dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                project = self._project_service.create_project(
                    name=dialog.project_name(),
                    location=dialog.project_location(),
                    defaults=dialog.project_defaults(),
                )
            except StudioError as exc:
                QMessageBox.warning(dialog, "Could Not Create Project", str(exc))
                continue

            self._dashboard_view.clear_banner()
            self._bind_active_project(project)
            self._refresh_recent_projects()
            self.navigate_to("workspace")
            self.statusBar().showMessage(f"Created project '{project.name}'", 5000)
            break

    def _on_open_project_dialog(self) -> None:
        if self._active_project is not None and not self._confirm_discard_all_unsaved():
            return

        start_dir = str(self._config.default_projects_dir)
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Open Existing AI 2D Asset Studio Project",
            start_dir,
        )
        if chosen:
            self._open_project_path(Path(chosen))

    def _open_project_path(self, path: Path) -> None:
        if self._active_project is not None and not self._confirm_discard_all_unsaved():
            return

        try:
            project = self._project_service.open_project(path)
        except StudioError as exc:
            self._dashboard_view.show_error(str(exc))
            self._refresh_recent_projects()
            QMessageBox.critical(self, "Could Not Open Project", str(exc))
            return

        self._dashboard_view.clear_banner()
        self._bind_active_project(project)
        self._refresh_recent_projects()
        self.navigate_to("workspace")
        self.statusBar().showMessage(f"Opened project '{project.name}'", 5000)

    def _on_close_project(self) -> None:
        if not self._confirm_discard_all_unsaved():
            return
        self._bind_active_project(None)
        self._refresh_recent_projects()
        self.navigate_to("dashboard")

    def _on_save_settings(self, defaults: ProjectDefaults) -> None:
        if self._active_project is None:
            return
        try:
            updated = self._project_service.update_project_settings(self._active_project, defaults)
        except StudioError as exc:
            self._settings_view.show_error(str(exc))
            return

        self._active_project = updated
        self._settings_view.mark_saved(updated)
        self._workspace_view.set_project(updated, dirty=self._has_any_unsaved_changes())
        self._update_top_bar()
        self.statusBar().showMessage("Project settings saved", 4000)

    def _on_save_art_bible(self, profile: ArtBibleProfile) -> None:
        if self._active_project is None:
            return
        try:
            saved = self._project_service.save_art_bible(self._active_project, profile)
        except StudioError as exc:
            self._art_bible_view.show_error(str(exc))
            return

        self._art_bible_view.mark_saved(saved)
        self._update_top_bar()
        self.statusBar().showMessage("Art Bible saved", 4000)

    def _on_job_updated(self, job_id: str) -> None:
        jobs = self._job_service.list_jobs()
        active = [j for j in jobs if not j.is_terminal]
        if active:
            self._job_status_badge.setText(f"Jobs: {len(active)} active")
            self._job_status_badge.set_variant("info")
        else:
            job = self._job_service.get_job(job_id)
            if job is not None and job.status == JobStatus.FAILED:
                self._job_status_badge.setText("Jobs: Last failed")
                self._job_status_badge.set_variant("error")
            else:
                self._job_status_badge.setText("Jobs: Idle")
                self._job_status_badge.set_variant("neutral")

        changed_job = self._job_service.get_job(job_id)
        if changed_job is not None and changed_job.is_terminal:
            self.statusBar().showMessage(
                f"{changed_job.display_name}: {changed_job.status.value}", 4000
            )

    def closeEvent(self, event: QCloseEvent) -> None:
        """Guard unsaved changes and cleanly shut down background workers on exit."""
        if not self._confirm_discard_all_unsaved():
            event.ignore()
            return
        self._job_service.shutdown()
        event.accept()

    def _on_import_media_requested(self) -> None:
        if self._active_project is None:
            return
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Import Media into Project",
            str(self._active_project.root_path),
            "Media Files (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff "
            "*.mp4 *.mov *.webm *.avi *.mkv);;All Files (*)",
        )
        if not files:
            return
        self.start_import_paths([Path(f) for f in files])

    def start_import_paths(self, paths: list[Path]) -> None:
        """Probe selected paths off the UI thread and present ImportSummaryDialog."""
        project = self._active_project
        if project is None or not paths:
            return

        self.statusBar().showMessage(f"Inspecting {len(paths)} selected file(s)...")

        def _probe_task(ctx: JobContext) -> None:
            summary = self._import_service.prepare_import_summary(
                project,
                paths,
                cancel_check=ctx.check_cancelled,
            )
            self._probe_ready.emit(project, summary)

        self._job_service.submit_job(
            kind="media_probe",
            display_name=f"Inspect {len(paths)} media file(s)",
            task=_probe_task,
            cancellable=True,
        )

    def _on_probe_summary_ready(self, project: Project, summary: ImportSummary) -> None:
        if self._active_project is None or self._active_project.id != project.id:
            return

        dialog = ImportSummaryDialog(summary, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.statusBar().showMessage("Import cancelled", 4000)
            return

        category = dialog.selected_category()
        self._import_service.submit_import_job(
            project,
            summary,
            category=category,
            job_service=self._job_service,
            on_complete=lambda res: self._import_completed.emit(res),
        )
        self.navigate_to("assets")

    def _on_import_batch_completed(self, result: ImportBatchResult) -> None:
        self._asset_library_view.refresh()
        msg = (
            f"Import complete: {len(result.imported_assets)} imported, "
            f"{result.skipped_duplicates} duplicate(s), "
            f"{len(result.failed_items)} failed"
        )
        if result.cancelled:
            msg += " (cancelled)"
        self.statusBar().showMessage(msg, 6000)

    def _on_regenerate_thumbnail_requested(self, asset_id: str) -> None:
        project = self._active_project
        if project is None:
            return

        def _regen_task(ctx: JobContext) -> None:
            ctx.report_progress(20, "Regenerating preview thumbnail...")
            self._asset_service.regenerate_thumbnail(project, asset_id)
            ctx.report_progress(100, "Preview regenerated")
            self._thumbnail_regenerated.emit(asset_id)

        self._job_service.submit_job(
            kind="thumbnail_regenerate",
            display_name="Regenerate asset preview",
            task=_regen_task,
            cancellable=False,
        )

    def _on_thumbnail_regenerated(self, asset_id: str) -> None:
        self._asset_library_view.invalidate_thumbnail(asset_id)
        self.statusBar().showMessage("Asset preview regenerated", 4000)

    def active_project(self) -> Project | None:
        """Return the currently open Project, if any."""
        return self._active_project
