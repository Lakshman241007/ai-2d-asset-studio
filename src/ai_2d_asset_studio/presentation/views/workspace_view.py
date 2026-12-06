"""Project Workspace overview view."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.presentation.components import (
    CardFrame,
    EmptyStateWidget,
    SectionHeader,
    StatusBadge,
)


class ProjectWorkspaceView(QWidget):
    """Displays real active project metadata, defaults summary, and quick actions."""

    open_settings_requested = Signal()
    open_art_bible_requested = Signal()
    open_jobs_requested = Signal()
    close_project_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        header_row = QHBoxLayout()
        self._header = SectionHeader("Project Workspace", "")
        header_row.addWidget(self._header, stretch=1)

        self._status_badge = StatusBadge("Active", variant="success")
        header_row.addWidget(self._status_badge, alignment=Qt.AlignmentFlag.AlignTop)

        close_btn = QPushButton("Close Project")
        close_btn.clicked.connect(self.close_project_requested.emit)
        header_row.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header_row)

        self._empty_state = EmptyStateWidget(
            "No Project Open",
            "Open an existing project or create a new one from the Dashboard.",
        )
        layout.addWidget(self._empty_state)

        self._content = QWidget()
        content_layout = QVBoxLayout(self._content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(16)

        meta_card = CardFrame()
        meta_form = QFormLayout(meta_card)
        meta_form.setContentsMargins(20, 18, 20, 18)
        meta_form.setSpacing(10)

        self._id_label = QLabel()
        self._path_label = QLabel()
        self._schema_label = QLabel()
        self._desc_label = QLabel()
        self._defaults_label = QLabel()
        for lbl in (
            self._id_label,
            self._path_label,
            self._schema_label,
            self._desc_label,
            self._defaults_label,
        ):
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl.setWordWrap(True)

        meta_form.addRow("Project ID:", self._id_label)
        meta_form.addRow("Location:", self._path_label)
        meta_form.addRow("Schema Version:", self._schema_label)
        meta_form.addRow("Description:", self._desc_label)
        meta_form.addRow("Visual Defaults:", self._defaults_label)
        content_layout.addWidget(meta_card)

        actions_card = CardFrame()
        actions_layout = QVBoxLayout(actions_card)
        actions_layout.setContentsMargins(20, 16, 20, 16)
        actions_layout.setSpacing(10)

        actions_title = QLabel("Workspace Actions")
        actions_title.setObjectName("CardTitleLabel")
        actions_layout.addWidget(actions_title)

        actions_hint = QLabel(
            "Configure project defaults, define your independent Art Style and Perspective "
            "in the Art Bible, or inspect background job activity. Asset Library and media "
            "pipelines will be enabled in Phase 2+."
        )
        actions_hint.setObjectName("SubtitleLabel")
        actions_hint.setWordWrap(True)
        actions_layout.addWidget(actions_hint)

        btn_row = QHBoxLayout()
        settings_btn = QPushButton("Project Settings")
        settings_btn.setObjectName("PrimaryButton")
        settings_btn.clicked.connect(self.open_settings_requested.emit)

        bible_btn = QPushButton("Open Art Bible")
        bible_btn.clicked.connect(self.open_art_bible_requested.emit)

        jobs_btn = QPushButton("Jobs / Activity")
        jobs_btn.clicked.connect(self.open_jobs_requested.emit)

        btn_row.addWidget(settings_btn)
        btn_row.addWidget(bible_btn)
        btn_row.addWidget(jobs_btn)
        btn_row.addStretch(1)
        actions_layout.addLayout(btn_row)

        content_layout.addWidget(actions_card)
        content_layout.addStretch(1)

        layout.addWidget(self._content, stretch=1)
        self.set_project(None)

    def set_project(self, project: Project | None, *, dirty: bool = False) -> None:
        """Bind an active Project or show the empty state."""
        has_project = project is not None
        self._empty_state.setVisible(not has_project)
        self._content.setVisible(has_project)
        self._status_badge.setVisible(has_project)

        if project is None:
            self._header.set_title("Project Workspace")
            self._header.set_subtitle("No project is currently open.")
            return

        self._header.set_title(project.name)
        self._header.set_subtitle(str(project.root_path))

        if dirty:
            self._status_badge.setText("Unsaved Changes")
            self._status_badge.set_variant("warning")
        else:
            self._status_badge.setText("Saved")
            self._status_badge.set_variant("success")

        self._id_label.setText(project.id)
        self._path_label.setText(str(project.root_path))
        self._path_label.setToolTip(str(project.root_path))
        self._schema_label.setText(str(project.schema_version))
        self._desc_label.setText(project.defaults.description or "No description set.")

        canvas_text = (
            f"{project.defaults.canvas_width}×{project.defaults.canvas_height}px"
            if project.defaults.canvas_width and project.defaults.canvas_height
            else "Per-asset / unspecified"
        )
        self._defaults_label.setText(
            f"Style: {project.defaults.art_style}  •  "
            f"Perspective: {project.defaults.perspective}  •  "
            f"Canvas: {canvas_text}  •  "
            f"FPS: {project.defaults.fps}  •  "
            f"Target: {project.defaults.target_engine}  •  "
            f"Alpha: {project.defaults.transparency_mode}"
        )
