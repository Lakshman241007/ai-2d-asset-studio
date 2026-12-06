"""Home / Dashboard view for creating, opening, and resuming projects."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.infrastructure.project_storage import RecentProjectEntry
from ai_2d_asset_studio.presentation.components import (
    CardFrame,
    EmptyStateWidget,
    InlineBanner,
    SectionHeader,
)


def _format_last_opened(iso_ts: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_ts)
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        return iso_ts


class DashboardView(QWidget):
    """First-run and returning-user dashboard."""

    create_project_requested = Signal()
    open_project_requested = Signal()
    open_recent_requested = Signal(Path)
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        layout.addWidget(
            SectionHeader(
                "Dashboard",
                "Local-first 2D game asset production studio. Create a new project or resume "
                "an existing workspace.",
            )
        )

        self._banner = InlineBanner()
        layout.addWidget(self._banner)

        action_row = QHBoxLayout()
        create_btn = QPushButton("Create Project")
        create_btn.setObjectName("PrimaryButton")
        create_btn.clicked.connect(self.create_project_requested.emit)

        open_btn = QPushButton("Open Existing Project...")
        open_btn.clicked.connect(self.open_project_requested.emit)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setToolTip("Reload recent projects from disk")
        refresh_btn.clicked.connect(self.refresh_requested.emit)

        action_row.addWidget(create_btn)
        action_row.addWidget(open_btn)
        action_row.addStretch(1)
        action_row.addWidget(refresh_btn)
        layout.addLayout(action_row)

        recent_card = CardFrame()
        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(18, 16, 18, 16)
        recent_layout.setSpacing(10)

        recent_header = QLabel("Recent Projects")
        recent_header.setObjectName("CardTitleLabel")
        recent_layout.addWidget(recent_header)

        self._recent_list = QListWidget()
        self._recent_list.itemDoubleClicked.connect(self._on_item_activated)
        recent_layout.addWidget(self._recent_list, stretch=1)

        self._empty_state = EmptyStateWidget(
            "No Recent Projects",
            "Create your first project to initialize project metadata, Art Bible, and local "
            "storage.",
            action_text="Create Project",
        )
        self._empty_state.action_clicked.connect(self.create_project_requested.emit)
        recent_layout.addWidget(self._empty_state)

        footer_row = QHBoxLayout()
        self._open_selected_btn = QPushButton("Open Selected")
        self._open_selected_btn.clicked.connect(self._on_open_selected)
        footer_row.addStretch(1)
        footer_row.addWidget(self._open_selected_btn)
        recent_layout.addLayout(footer_row)

        layout.addWidget(recent_card, stretch=1)

    def set_recent_projects(self, entries: list[RecentProjectEntry]) -> None:
        """Populate the recent projects list from persisted entries."""
        self._recent_list.clear()
        has_entries = len(entries) > 0
        self._recent_list.setVisible(has_entries)
        self._open_selected_btn.setVisible(has_entries)
        self._empty_state.setVisible(not has_entries)

        for entry in entries:
            opened_str = _format_last_opened(entry.last_opened_at)
            item = QListWidgetItem(
                f"{entry.name}\n{entry.root_path}  •  Last opened: {opened_str}"
            )
            item.setToolTip(str(entry.root_path))
            item.setData(Qt.ItemDataRole.UserRole, str(entry.root_path))
            self._recent_list.addItem(item)

        if has_entries:
            self._recent_list.setCurrentRow(0)

    def show_error(self, message: str) -> None:
        """Display a recoverable error message on the dashboard."""
        self._banner.show_message(message, variant="error")

    def clear_banner(self) -> None:
        """Hide any active dashboard banner."""
        self._banner.clear()

    def _on_item_activated(self, item: QListWidgetItem) -> None:
        raw_path = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(raw_path, str) and raw_path:
            self.open_recent_requested.emit(Path(raw_path))

    def _on_open_selected(self) -> None:
        item = self._recent_list.currentItem()
        if item is not None:
            self._on_item_activated(item)
