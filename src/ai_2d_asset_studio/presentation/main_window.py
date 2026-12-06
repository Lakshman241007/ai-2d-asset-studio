"""Main PySide6 desktop application shell for Phase 0."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.application.project_service import ProjectService
from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.presentation.dialogs import CreateProjectDialog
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
    ("Source Media (Planned — Phase 3)", "Import images, videos, and archives safely."),
    ("Frame Extraction (Planned — Phase 4)", "Extract and sample video frames."),
    ("Image Refinement (Planned — Phase 5)", "Non-destructive crop, pad, and alpha cleanup."),
    ("Animation Studio (Planned — Phase 6)", "Timeline, playback, and pivot editing."),
    ("Quality Validator (Planned — Phase 9)", "Technical and heuristic QA checks."),
    ("Export Manager (Planned — Phase 10)", "Sprite sheets and engine export packages."),
)


class MainWindow(QMainWindow):
    """Phase 0 desktop shell: navigation, welcome/project overview, and project actions."""

    def __init__(self, config: ShellConfig, project_service: ProjectService) -> None:
        super().__init__()
        self._config = config
        self._project_service = project_service
        self._active_project: Project | None = None

        self.setWindowTitle(config.app_name)
        self.setMinimumSize(config.window_min_width, config.window_min_height)

        self._build_menu_bar()
        self._build_central_ui()
        self._refresh_recent_projects()
        self._update_view_state()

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

        file_menu.addSeparator()

        exit_action = QAction("E&xit", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    def _build_central_ui(self) -> None:
        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = self._build_sidebar()
        root_layout.addWidget(sidebar)

        self._stack = QStackedWidget()
        self._welcome_page = self._build_welcome_page()
        self._project_page = self._build_project_overview_page()
        self._stack.addWidget(self._welcome_page)
        self._stack.addWidget(self._project_page)

        root_layout.addWidget(self._stack, stretch=1)
        self.setCentralWidget(root)

        self.statusBar().showMessage("Ready — No project open")

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(250)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(6)

        title = QLabel(self._config.app_name)
        title.setObjectName("SidebarTitle")
        layout.addWidget(title)

        phase_badge = QLabel("Phase 0 — Foundation")
        phase_badge.setObjectName("SubtitleLabel")
        layout.addWidget(phase_badge)

        workspace_header = QLabel("ACTIVE")
        workspace_header.setObjectName("SectionHeader")
        layout.addWidget(workspace_header)

        workspace_btn = QPushButton("Project Workspace")
        workspace_btn.setObjectName("NavButton")
        workspace_btn.setProperty("active", True)
        layout.addWidget(workspace_btn)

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

    def _build_welcome_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(20)

        header = QLabel("Welcome to AI 2D Asset Studio")
        header.setObjectName("TitleLabel")
        layout.addWidget(header)

        subtitle = QLabel(
            "Local-first 2D game asset production studio. Create a new project or open an "
            "existing workspace to initialize project storage and metadata."
        )
        subtitle.setObjectName("SubtitleLabel")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        action_row = QHBoxLayout()
        create_btn = QPushButton("Create Project")
        create_btn.setObjectName("PrimaryButton")
        create_btn.clicked.connect(self._on_create_project)

        open_btn = QPushButton("Open Project...")
        open_btn.clicked.connect(self._on_open_project_dialog)

        action_row.addWidget(create_btn)
        action_row.addWidget(open_btn)
        action_row.addStretch(1)
        layout.addLayout(action_row)

        recent_card = QFrame()
        recent_card.setObjectName("Card")
        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(18, 16, 18, 16)
        recent_layout.setSpacing(10)

        recent_title = QLabel("Recent Projects")
        recent_title.setObjectName("SidebarTitle")
        recent_layout.addWidget(recent_title)

        self._recent_list = QListWidget()
        self._recent_list.itemDoubleClicked.connect(self._on_recent_item_activated)
        recent_layout.addWidget(self._recent_list)

        self._recent_empty_label = QLabel(
            "No recent projects yet. Create a new project or open an existing folder."
        )
        self._recent_empty_label.setObjectName("EmptyStateLabel")
        self._recent_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        recent_layout.addWidget(self._recent_empty_label)

        open_recent_row = QHBoxLayout()
        self._open_selected_btn = QPushButton("Open Selected")
        self._open_selected_btn.clicked.connect(self._on_open_selected_recent)
        open_recent_row.addStretch(1)
        open_recent_row.addWidget(self._open_selected_btn)
        recent_layout.addLayout(open_recent_row)

        layout.addWidget(recent_card, stretch=1)
        return page

    def _build_project_overview_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(18)

        header_row = QHBoxLayout()
        self._project_title_label = QLabel("Project")
        self._project_title_label.setObjectName("TitleLabel")
        header_row.addWidget(self._project_title_label)
        header_row.addStretch(1)

        close_btn = QPushButton("Close Project")
        close_btn.clicked.connect(self._on_close_project)
        header_row.addWidget(close_btn)
        layout.addLayout(header_row)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(10)

        self._project_id_value = QLabel()
        self._project_path_value = QLabel()
        self._project_schema_value = QLabel()
        self._project_created_value = QLabel()
        self._project_defaults_value = QLabel()

        for lbl in (
            self._project_id_value,
            self._project_path_value,
            self._project_schema_value,
            self._project_created_value,
            self._project_defaults_value,
        ):
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        form.addRow("Project ID:", self._project_id_value)
        form.addRow("Root Path:", self._project_path_value)
        form.addRow("Schema Version:", self._project_schema_value)
        form.addRow("Created (UTC):", self._project_created_value)
        form.addRow("Defaults:", self._project_defaults_value)

        layout.addWidget(card)

        notice = QLabel(
            "Phase 0 foundation active: project metadata, directory layout, and SQLite "
            "storage are initialized. Asset registry, media import, extraction, and export "
            "modules will be enabled in subsequent phases."
        )
        notice.setObjectName("SubtitleLabel")
        notice.setWordWrap(True)
        layout.addWidget(notice)
        layout.addStretch(1)
        return page

    def _refresh_recent_projects(self) -> None:
        self._recent_list.clear()
        entries = self._project_service.list_recent_projects()
        has_entries = len(entries) > 0
        self._recent_list.setVisible(has_entries)
        self._recent_empty_label.setVisible(not has_entries)
        self._open_selected_btn.setEnabled(has_entries)

        for entry in entries:
            item = QListWidgetItem(f"{entry.name}  —  {entry.root_path}")
            item.setData(Qt.ItemDataRole.UserRole, str(entry.root_path))
            self._recent_list.addItem(item)

    def _update_view_state(self) -> None:
        if self._active_project is None:
            self._stack.setCurrentWidget(self._welcome_page)
            self._close_action.setEnabled(False)
            self.statusBar().showMessage("Ready — No project open")
            return

        proj = self._active_project
        self._project_title_label.setText(proj.name)
        self._project_id_value.setText(proj.id)
        self._project_path_value.setText(str(proj.root_path))
        self._project_schema_value.setText(str(proj.schema_version))
        self._project_created_value.setText(proj.created_at.isoformat())
        self._project_defaults_value.setText(
            f"style={proj.defaults.art_style}, "
            f"perspective={proj.defaults.perspective}, "
            f"engine={proj.defaults.target_engine}, "
            f"fps={proj.defaults.fps}"
        )

        self._stack.setCurrentWidget(self._project_page)
        self._close_action.setEnabled(True)
        self.statusBar().showMessage(f"Active project: {proj.name} ({proj.root_path})")

    def _on_create_project(self) -> None:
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

            self._active_project = project
            self._refresh_recent_projects()
            self._update_view_state()
            break

    def _on_open_project_dialog(self) -> None:
        start_dir = str(self._config.default_projects_dir)
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Open Existing AI 2D Asset Studio Project",
            start_dir,
        )
        if not chosen:
            return
        self._open_project_path(Path(chosen))

    def _on_recent_item_activated(self, item: QListWidgetItem) -> None:
        raw_path = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(raw_path, str) and raw_path:
            self._open_project_path(Path(raw_path))

    def _on_open_selected_recent(self) -> None:
        item = self._recent_list.currentItem()
        if item is not None:
            self._on_recent_item_activated(item)

    def _open_project_path(self, path: Path) -> None:
        try:
            project = self._project_service.open_project(path)
        except StudioError as exc:
            QMessageBox.critical(self, "Could Not Open Project", str(exc))
            return

        self._active_project = project
        self._refresh_recent_projects()
        self._update_view_state()

    def _on_close_project(self) -> None:
        self._active_project = None
        self._refresh_recent_projects()
        self._update_view_state()
