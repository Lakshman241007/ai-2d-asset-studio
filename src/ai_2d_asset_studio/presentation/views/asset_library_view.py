"""Asset Library view with grid/list modes, search, filters, sorting, and inspector."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.application.asset_service import AssetService
from ai_2d_asset_studio.domain.asset import Asset, AssetCategory
from ai_2d_asset_studio.domain.media_metadata import ImportStatus, MediaKind, PreviewStatus
from ai_2d_asset_studio.domain.project import Project
from ai_2d_asset_studio.infrastructure.managed_asset_storage import ConsistencyReport
from ai_2d_asset_studio.presentation.components import (
    CardFrame,
    EmptyStateWidget,
    InlineBanner,
    SectionHeader,
    StatusBadge,
)


def _format_bytes(size: int) -> str:
    if size <= 0:
        return "—"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


def _format_duration(duration_ms: int | None) -> str:
    if duration_ms is None:
        return "—"
    secs = duration_ms / 1000.0
    if secs < 60:
        return f"{secs:.1f}s"
    mins = int(secs // 60)
    rem = secs % 60
    return f"{mins}m {rem:.0f}s"


def _format_dimensions(asset: Asset) -> str:
    w, h = asset.metadata.width, asset.metadata.height
    if w is not None and h is not None:
        return f"{w}×{h}"
    return "—"


def _build_placeholder_pixmap(label: str, size: int = 128) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor("#1a1e26"))
    painter = QPainter(pixmap)
    painter.setPen(QColor("#8b93a7"))
    painter.drawRect(1, 1, size - 2, size - 2)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, label)
    painter.end()
    return pixmap


class AssetInspectorPanel(CardFrame):
    """Right-side read-only metadata and provenance inspector."""

    regenerate_preview_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(280)
        self.setMaximumWidth(380)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)

        title = QLabel("Asset Inspector")
        title.setObjectName("CardTitleLabel")
        outer.addWidget(title)

        self._empty_label = QLabel("Select an asset to inspect its metadata and provenance.")
        self._empty_label.setObjectName("SubtitleLabel")
        self._empty_label.setWordWrap(True)
        outer.addWidget(self._empty_label)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(10)

        self._warning_banner = InlineBanner()
        layout.addWidget(self._warning_banner)

        self._preview_frame = QFrame()
        self._preview_frame.setStyleSheet(
            "background-color: #14171d; border: 1px solid #2b313e; border-radius: 6px;"
        )
        preview_layout = QVBoxLayout(self._preview_frame)
        preview_layout.setContentsMargins(8, 8, 8, 8)
        self._preview_label = QLabel()
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setMinimumHeight(140)
        preview_layout.addWidget(self._preview_label)
        layout.addWidget(self._preview_frame)

        badge_row = QHBoxLayout()
        self._import_badge = StatusBadge("AVAILABLE", "success")
        self._preview_badge = StatusBadge("READY", "info")
        badge_row.addWidget(self._import_badge)
        badge_row.addWidget(self._preview_badge)
        badge_row.addStretch(1)
        layout.addLayout(badge_row)

        form = QFormLayout()
        form.setSpacing(6)
        self._filename_val = QLabel()
        self._kind_val = QLabel()
        self._dims_val = QLabel()
        self._duration_val = QLabel()
        self._codec_val = QLabel()
        self._size_val = QLabel()
        self._alpha_val = QLabel()
        self._category_val = QLabel()
        self._imported_val = QLabel()
        self._path_val = QLabel()
        self._sha_val = QLabel()
        self._warnings_val = QLabel()

        for lbl in (
            self._filename_val,
            self._kind_val,
            self._dims_val,
            self._duration_val,
            self._codec_val,
            self._size_val,
            self._alpha_val,
            self._category_val,
            self._imported_val,
            self._path_val,
            self._sha_val,
            self._warnings_val,
        ):
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        form.addRow("Original Name:", self._filename_val)
        form.addRow("Media Kind:", self._kind_val)
        form.addRow("Dimensions:", self._dims_val)
        form.addRow("Duration / FPS:", self._duration_val)
        form.addRow("Container / Codec:", self._codec_val)
        form.addRow("File Size:", self._size_val)
        form.addRow("Color / Alpha:", self._alpha_val)
        form.addRow("Category:", self._category_val)
        form.addRow("Imported:", self._imported_val)
        form.addRow("Managed Path:", self._path_val)
        form.addRow("SHA-256:", self._sha_val)
        form.addRow("Warnings:", self._warnings_val)
        layout.addLayout(form)

        copy_sha_btn = QPushButton("Copy SHA-256")
        copy_sha_btn.clicked.connect(self._copy_sha)
        layout.addWidget(copy_sha_btn)

        self._regen_btn = QPushButton("Regenerate Preview")
        self._regen_btn.setToolTip(
            "Regenerate preview thumbnail from the preserved managed original"
        )
        self._regen_btn.clicked.connect(self._request_regen)
        layout.addWidget(self._regen_btn)
        layout.addStretch(1)

        self._scroll.setWidget(content)
        outer.addWidget(self._scroll, stretch=1)
        self._current_sha = ""
        self._current_asset_id = ""
        self.clear()

    def clear(self) -> None:
        """Show the unselected empty state."""
        self._current_sha = ""
        self._current_asset_id = ""
        self._regen_btn.setVisible(False)
        self._empty_label.setVisible(True)
        self._scroll.setVisible(False)

    def set_asset(self, asset: Asset | None, thumbnail_path: Path | None) -> None:
        """Populate inspector fields from an Asset and optional thumbnail path."""
        if asset is None:
            self.clear()
            return

        self._current_asset_id = asset.id
        self._empty_label.setVisible(False)
        self._scroll.setVisible(True)
        self._warning_banner.clear()

        can_regen = (
            asset.import_status == ImportStatus.AVAILABLE
            and asset.media_kind in {MediaKind.IMAGE, MediaKind.ANIMATED_IMAGE}
            and asset.preview_status in {PreviewStatus.FAILED, PreviewStatus.PENDING}
        )
        self._regen_btn.setVisible(can_regen)

        if asset.import_status == ImportStatus.MISSING:
            self._warning_banner.show_message(
                "Managed source file is missing from project storage.",
                variant="error",
            )
        elif asset.preview_status == PreviewStatus.FAILED:
            self._warning_banner.show_message(
                "Preview thumbnail failed to generate; original source is preserved.",
                variant="warning",
            )

        if thumbnail_path is not None and thumbnail_path.is_file():
            pix = QPixmap(str(thumbnail_path))
            if not pix.isNull():
                scaled = pix.scaled(
                    220,
                    160,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self._preview_label.setPixmap(scaled)
            else:
                self._preview_label.setPixmap(_build_placeholder_pixmap("Preview Error"))
        elif asset.media_kind == MediaKind.VIDEO:
            self._preview_label.setPixmap(_build_placeholder_pixmap("VIDEO"))
        else:
            self._preview_label.setPixmap(_build_placeholder_pixmap("No Preview"))

        self._import_badge.setText(asset.import_status.value.upper())
        self._import_badge.set_variant(
            "success" if asset.import_status == ImportStatus.AVAILABLE else "error"
        )
        self._preview_badge.setText(f"PREVIEW: {asset.preview_status.value.upper()}")
        self._preview_badge.set_variant(
            "success"
            if asset.preview_status == PreviewStatus.READY
            else "warning"
            if asset.preview_status == PreviewStatus.FAILED
            else "neutral"
        )

        self._filename_val.setText(asset.original_filename or asset.name)
        fmt = f" ({asset.metadata.container_format})" if asset.metadata.container_format else ""
        self._kind_val.setText(f"{asset.media_kind.value}{fmt}")
        self._dims_val.setText(_format_dimensions(asset))

        fps_str = f" @ {asset.metadata.fps_display} fps" if asset.metadata.fps_display else ""
        self._duration_val.setText(f"{_format_duration(asset.metadata.duration_ms)}{fps_str}")

        codecs = [
            c for c in (asset.metadata.video_codec, asset.metadata.audio_codec) if c is not None
        ]
        self._codec_val.setText(" / ".join(codecs) if codecs else "—")
        self._size_val.setText(_format_bytes(asset.byte_size))

        alpha_str = (
            "Yes"
            if asset.metadata.has_alpha is True
            else "No"
            if asset.metadata.has_alpha is False
            else "—"
        )
        mode_str = asset.metadata.color_mode or "—"
        self._alpha_val.setText(f"{mode_str} / Alpha: {alpha_str}")
        self._category_val.setText(asset.category.value)
        self._imported_val.setText(asset.imported_at.strftime("%Y-%m-%d %H:%M UTC"))
        self._path_val.setText(asset.managed_relative_path or "—")
        self._current_sha = asset.sha256
        self._sha_val.setText(asset.sha256 or "—")

        warn_lines = list(asset.warnings)
        if asset.error_summary:
            warn_lines.append(asset.error_summary)
        self._warnings_val.setText("\n".join(warn_lines) if warn_lines else "None")

    def _copy_sha(self) -> None:
        if self._current_sha:
            clipboard = QApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(self._current_sha)

    def _request_regen(self) -> None:
        if self._current_asset_id:
            self.regenerate_preview_requested.emit(self._current_asset_id)


class AssetLibraryView(QWidget):
    """Browse, search, filter, sort, and inspect imported project assets."""

    import_requested = Signal()
    regenerate_preview_requested = Signal(str)

    def __init__(self, asset_service: AssetService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._asset_service = asset_service
        self._project: Project | None = None
        self._assets: list[Asset] = []
        self._selected_index: int = -1
        self._icon_cache: dict[str, QIcon] = {}
        self._is_grid_mode = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.addWidget(
            SectionHeader(
                "Asset Library",
                "Browse imported project media. Source originals are immutable and stored locally.",
            ),
            stretch=1,
        )
        import_btn = QPushButton("Import Media")
        import_btn.setObjectName("PrimaryButton")
        import_btn.clicked.connect(self.import_requested.emit)
        header_row.addWidget(import_btn, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header_row)

        self._consistency_banner = InlineBanner()
        layout.addWidget(self._consistency_banner)

        # Toolbar: search, filters, sort, grid/list toggle
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Search filename, format, codec...")
        self._search_edit.textChanged.connect(self.refresh)
        toolbar.addWidget(self._search_edit, stretch=2)

        self._kind_filter = QComboBox()
        self._kind_filter.addItem("All Kinds", None)
        for kind in MediaKind:
            self._kind_filter.addItem(kind.value, kind.value)
        self._kind_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self._kind_filter)

        self._category_filter = QComboBox()
        self._category_filter.addItem("All Categories", None)
        for cat in AssetCategory:
            self._category_filter.addItem(cat.value.title(), cat.value)
        self._category_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self._category_filter)

        self._status_filter = QComboBox()
        self._status_filter.addItem("All Statuses", None)
        for st in ImportStatus:
            self._status_filter.addItem(st.value.title(), st.value)
        self._status_filter.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self._status_filter)

        self._sort_combo = QComboBox()
        self._sort_combo.addItem("Newest First", "imported_at:desc")
        self._sort_combo.addItem("Oldest First", "imported_at:asc")
        self._sort_combo.addItem("Name (A–Z)", "name:asc")
        self._sort_combo.addItem("Name (Z–A)", "name:desc")
        self._sort_combo.addItem("Largest Size", "byte_size:desc")
        self._sort_combo.addItem("Media Kind", "media_kind:asc")
        self._sort_combo.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self._sort_combo)

        self._grid_btn = QPushButton("Grid")
        self._list_btn = QPushButton("List")
        self._grid_btn.clicked.connect(lambda: self.set_view_mode(grid=True))
        self._list_btn.clicked.connect(lambda: self.set_view_mode(grid=False))
        toolbar.addWidget(self._grid_btn)
        toolbar.addWidget(self._list_btn)

        layout.addLayout(toolbar)

        self._count_label = QLabel("0 assets")
        self._count_label.setObjectName("MutedLabel")
        layout.addWidget(self._count_label)

        # Main splitter: content + inspector
        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_container = QWidget()
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 8, 0)

        self._empty_library = EmptyStateWidget(
            "No Imported Assets Yet",
            "Click 'Import Media' to add images or videos into project-managed storage.",
            action_text="Import Media",
        )
        self._empty_library.action_clicked.connect(self.import_requested.emit)

        self._no_results = EmptyStateWidget(
            "No Matching Assets",
            "No assets match your current search or filter criteria.",
            action_text="Reset Filters",
        )
        self._no_results.action_clicked.connect(self.reset_filters)

        self._grid_widget = QListWidget()
        self._grid_widget.setViewMode(QListWidget.ViewMode.IconMode)
        self._grid_widget.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._grid_widget.setIconSize(QSize(112, 112))
        self._grid_widget.setGridSize(QSize(156, 174))
        self._grid_widget.setWordWrap(True)
        self._grid_widget.setSpacing(8)
        self._grid_widget.currentRowChanged.connect(self._on_grid_selection)

        self._table_widget = QTableWidget(0, 7)
        self._table_widget.setHorizontalHeaderLabels(
            ["Name", "Type", "Dimensions", "Duration", "File Size", "Imported", "Status"]
        )
        self._table_widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table_widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table_widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self._table_widget.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table_widget.currentCellChanged.connect(self._on_table_selection)

        self._content_stack = QStackedWidget()
        self._content_stack.addWidget(self._empty_library)  # 0
        self._content_stack.addWidget(self._no_results)     # 1
        self._content_stack.addWidget(self._grid_widget)    # 2
        self._content_stack.addWidget(self._table_widget)   # 3
        left_layout.addWidget(self._content_stack)

        self._inspector = AssetInspectorPanel()
        self._inspector.regenerate_preview_requested.connect(
            self.regenerate_preview_requested.emit
        )
        splitter.addWidget(left_container)
        splitter.addWidget(self._inspector)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter, stretch=1)
        self.set_view_mode(grid=True)

    def set_project(
        self, project: Project | None, consistency: ConsistencyReport | None = None
    ) -> None:
        """Bind an active Project and optional consistency scan report."""
        self._project = project
        self._icon_cache.clear()
        self._consistency_banner.clear()
        self._inspector.clear()

        if consistency is not None and consistency.has_issues:
            self._consistency_banner.show_message(
                f"Storage consistency check: {len(consistency.missing_asset_ids)} missing "
                f"source(s), {len(consistency.staging_remnants)} staging remnant(s), "
                f"{len(consistency.orphan_originals)} unlinked original(s).",
                variant="warning",
            )
        self.refresh()

    def set_view_mode(self, *, grid: bool) -> None:
        """Switch between Grid and List views while keeping selection synchronized."""
        self._is_grid_mode = grid
        self._grid_btn.setEnabled(not grid)
        self._list_btn.setEnabled(grid)
        if 0 <= self._selected_index < len(self._assets):
            if grid:
                self._grid_widget.setCurrentRow(self._selected_index)
            else:
                self._table_widget.selectRow(self._selected_index)
        self._update_stack_visibility()

    def invalidate_thumbnail(self, asset_id: str) -> None:
        """Clear cached thumbnail icon for asset_id and refresh view."""
        self._icon_cache.pop(asset_id, None)
        self.refresh()

    def reset_filters(self) -> None:
        """Clear search and filter controls."""
        self._search_edit.clear()
        self._kind_filter.setCurrentIndex(0)
        self._category_filter.setCurrentIndex(0)
        self._status_filter.setCurrentIndex(0)
        self.refresh()

    def refresh(self) -> None:
        """Reload filtered/sorted assets from AssetService."""
        if self._project is None:
            self._assets = []
            self._count_label.setText("0 assets")
            self._update_stack_visibility()
            return

        raw_kind = self._kind_filter.currentData()
        raw_cat = self._category_filter.currentData()
        raw_status = self._status_filter.currentData()
        raw_sort = str(self._sort_combo.currentData() or "imported_at:desc")
        sort_by, sort_dir = raw_sort.split(":", 1)
        sort_desc = sort_dir == "desc"

        self._assets = self._asset_service.list_assets(
            self._project,
            search=self._search_edit.text(),
            media_kind=MediaKind(str(raw_kind)) if raw_kind else None,
            category=AssetCategory(str(raw_cat)) if raw_cat else None,
            import_status=ImportStatus(str(raw_status)) if raw_status else None,
            sort_by=sort_by,
            sort_desc=sort_desc,
        )
        total_in_project = self._asset_service.count_assets(self._project)
        self._count_label.setText(f"Showing {len(self._assets)} of {total_in_project} asset(s)")

        self._populate_grid()
        self._populate_table()
        self._update_stack_visibility(total_in_project=total_in_project)

        if self._assets:
            target_idx = (
                self._selected_index if 0 <= self._selected_index < len(self._assets) else 0
            )
            self._select_asset_at(target_idx)
        else:
            self._selected_index = -1
            self._inspector.clear()

    def _update_stack_visibility(self, *, total_in_project: int | None = None) -> None:
        if not self._assets:
            total = (
                total_in_project
                if total_in_project is not None
                else (
                    self._asset_service.count_assets(self._project)
                    if self._project is not None
                    else 0
                )
            )
            self._content_stack.setCurrentIndex(0 if total == 0 else 1)
            return

        self._content_stack.setCurrentIndex(2 if self._is_grid_mode else 3)

    def _icon_for_asset(self, asset: Asset) -> QIcon:
        cached = self._icon_cache.get(asset.id)
        if cached is not None:
            return cached

        icon: QIcon | None = None
        if self._project is not None and asset.preview_status == PreviewStatus.READY:
            thumb_path = self._asset_service.resolve_thumbnail_path(self._project, asset)
            if thumb_path is not None:
                pix = QPixmap(str(thumb_path))
                if not pix.isNull():
                    icon = QIcon(pix)

        if icon is None:
            label = (
                "MISSING"
                if asset.import_status == ImportStatus.MISSING
                else "VIDEO"
                if asset.media_kind == MediaKind.VIDEO
                else "NO PREVIEW"
            )
            icon = QIcon(_build_placeholder_pixmap(label, size=112))

        if len(self._icon_cache) > 500:
            self._icon_cache.clear()
        self._icon_cache[asset.id] = icon
        return icon

    def _populate_grid(self) -> None:
        self._grid_widget.blockSignals(True)
        self._grid_widget.clear()
        for asset in self._assets:
            name = asset.original_filename or asset.name
            dims = _format_dimensions(asset)
            suffix = f"\n{asset.media_kind.value} • {dims}"
            item = QListWidgetItem(self._icon_for_asset(asset), f"{name}{suffix}")
            item.setToolTip(name)
            self._grid_widget.addItem(item)
        self._grid_widget.blockSignals(False)

    def _populate_table(self) -> None:
        self._table_widget.blockSignals(True)
        self._table_widget.setRowCount(len(self._assets))
        for row_idx, asset in enumerate(self._assets):
            values = (
                asset.original_filename or asset.name,
                asset.media_kind.value,
                _format_dimensions(asset),
                _format_duration(asset.metadata.duration_ms),
                _format_bytes(asset.byte_size),
                asset.imported_at.strftime("%Y-%m-%d %H:%M"),
                asset.import_status.value,
            )
            for col_idx, text in enumerate(values):
                self._table_widget.setItem(row_idx, col_idx, QTableWidgetItem(text))
        self._table_widget.blockSignals(False)

    def _on_grid_selection(self, row: int) -> None:
        if 0 <= row < len(self._assets):
            self._select_asset_at(row)

    def _on_table_selection(self, row: int, _col: int, _prev_row: int, _prev_col: int) -> None:
        if 0 <= row < len(self._assets):
            self._select_asset_at(row)

    def _select_asset_at(self, idx: int) -> None:
        if not (0 <= idx < len(self._assets)) or self._project is None:
            self._selected_index = -1
            self._inspector.clear()
            return
        self._selected_index = idx
        asset = self._assets[idx]
        thumb = self._asset_service.resolve_thumbnail_path(self._project, asset)
        self._inspector.set_asset(asset, thumb)
