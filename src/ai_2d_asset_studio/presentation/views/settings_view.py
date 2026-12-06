"""Project Settings view with grouped General and Visual Defaults + dirty tracking."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.domain.art_bible import ART_STYLE_PRESETS, PERSPECTIVE_PRESETS
from ai_2d_asset_studio.domain.project import Project, ProjectDefaults
from ai_2d_asset_studio.presentation.components import (
    CardFrame,
    EmptyStateWidget,
    InlineBanner,
    SectionHeader,
    confirm_discard_changes,
)
from ai_2d_asset_studio.shared.errors import ValidationError


class ProjectSettingsView(QWidget):
    """Editable project-level defaults with validation and unsaved-changes protection."""

    save_requested = Signal(ProjectDefaults)
    dirty_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._is_dirty = False
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 28)
        outer.setSpacing(14)

        outer.addWidget(
            SectionHeader(
                "Project Settings",
                "Project defaults apply to newly created assets and never overwrite existing "
                "per-asset settings.",
            )
        )

        self._banner = InlineBanner()
        outer.addWidget(self._banner)

        self._empty_state = EmptyStateWidget(
            "No Project Open",
            "Open or create a project to edit its settings.",
        )
        outer.addWidget(self._empty_state)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        container = QWidget()
        form_root = QVBoxLayout(container)
        form_root.setContentsMargins(0, 0, 8, 0)
        form_root.setSpacing(16)

        # General card
        general_card = CardFrame()
        general_layout = QVBoxLayout(general_card)
        general_layout.setContentsMargins(20, 16, 20, 16)
        general_title = QLabel("General")
        general_title.setObjectName("CardTitleLabel")
        general_layout.addWidget(general_title)

        general_form = QFormLayout()
        general_form.setSpacing(10)

        self._name_edit = QLineEdit()
        self._name_edit.setReadOnly(True)
        self._name_edit.setToolTip(
            "Project renaming is disabled in Phase 1 to prevent unsafe folder moves."
        )

        self._location_edit = QLineEdit()
        self._location_edit.setReadOnly(True)
        self._location_edit.setToolTip("Project folder moves are not supported in Phase 1.")

        self._description_edit = QPlainTextEdit()
        self._description_edit.setMaximumHeight(80)
        self._description_edit.setPlaceholderText("Optional project description...")

        self._engine_combo = QComboBox()
        self._engine_combo.addItems(["generic", "roblox", "godot", "unity"])

        general_form.addRow("Project Name (read-only):", self._name_edit)
        general_form.addRow("Location (read-only):", self._location_edit)
        general_form.addRow("Description:", self._description_edit)
        general_form.addRow("Target Engine Preference:", self._engine_combo)
        general_layout.addLayout(general_form)
        form_root.addWidget(general_card)

        # Visual defaults card
        visual_card = CardFrame()
        visual_layout = QVBoxLayout(visual_card)
        visual_layout.setContentsMargins(20, 16, 20, 16)
        visual_title = QLabel("Visual Defaults")
        visual_title.setObjectName("CardTitleLabel")
        visual_layout.addWidget(visual_title)

        visual_form = QFormLayout()
        visual_form.setSpacing(10)

        self._style_combo = QComboBox()
        self._style_combo.addItem("Unspecified", "unspecified")
        for key, label in ART_STYLE_PRESETS.items():
            self._style_combo.addItem(label, key)

        self._perspective_combo = QComboBox()
        self._perspective_combo.addItem("Unspecified", "unspecified")
        for key, label in PERSPECTIVE_PRESETS.items():
            self._perspective_combo.addItem(label, key)

        self._custom_canvas_check = QCheckBox("Use default canvas dimensions")
        self._canvas_width_spin = QSpinBox()
        self._canvas_width_spin.setRange(0, 16384)
        self._canvas_height_spin = QSpinBox()
        self._canvas_height_spin.setRange(0, 16384)

        canvas_row = QHBoxLayout()
        canvas_row.addWidget(self._custom_canvas_check)
        canvas_row.addWidget(QLabel("W:"))
        canvas_row.addWidget(self._canvas_width_spin)
        canvas_row.addWidget(QLabel("H:"))
        canvas_row.addWidget(self._canvas_height_spin)
        canvas_row.addStretch(1)

        self._fps_spin = QSpinBox()
        self._fps_spin.setRange(1, 240)

        self._transparency_combo = QComboBox()
        self._transparency_combo.addItems(["alpha_rgba", "premultiplied", "opaque"])

        visual_form.addRow("Default Art Style:", self._style_combo)
        visual_form.addRow("Default Perspective:", self._perspective_combo)
        visual_form.addRow("Canvas Profile:", canvas_row)
        visual_form.addRow("Default FPS:", self._fps_spin)
        visual_form.addRow("Transparency:", self._transparency_combo)
        visual_layout.addLayout(visual_form)
        form_root.addWidget(visual_card)

        form_root.addStretch(1)
        self._scroll.setWidget(container)
        outer.addWidget(self._scroll, stretch=1)

        self._action_bar = QWidget()
        action_layout = QHBoxLayout(self._action_bar)
        action_layout.setContentsMargins(0, 0, 0, 0)
        self._cancel_btn = QPushButton("Reset")
        self._cancel_btn.clicked.connect(self.reset_from_project)
        self._save_btn = QPushButton("Save Settings")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._on_save_clicked)

        action_layout.addStretch(1)
        action_layout.addWidget(self._cancel_btn)
        action_layout.addWidget(self._save_btn)
        outer.addWidget(self._action_bar)

        self._connect_dirty_signals()
        self.set_project(None)

    def _connect_dirty_signals(self) -> None:
        self._description_edit.textChanged.connect(self._mark_dirty)
        self._engine_combo.currentIndexChanged.connect(self._mark_dirty)
        self._style_combo.currentIndexChanged.connect(self._mark_dirty)
        self._perspective_combo.currentIndexChanged.connect(self._mark_dirty)
        self._custom_canvas_check.toggled.connect(self._on_canvas_toggled)
        self._canvas_width_spin.valueChanged.connect(self._mark_dirty)
        self._canvas_height_spin.valueChanged.connect(self._mark_dirty)
        self._fps_spin.valueChanged.connect(self._mark_dirty)
        self._transparency_combo.currentIndexChanged.connect(self._mark_dirty)

    def _on_canvas_toggled(self, checked: bool) -> None:
        self._canvas_width_spin.setEnabled(checked)
        self._canvas_height_spin.setEnabled(checked)
        if checked and self._canvas_width_spin.value() == 0:
            self._canvas_width_spin.setValue(64)
            self._canvas_height_spin.setValue(64)
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        if self._loading or self._project is None:
            return
        if not self._is_dirty:
            self._is_dirty = True
            self._update_buttons()
            self.dirty_changed.emit(True)

    def _update_buttons(self) -> None:
        self._save_btn.setEnabled(self._is_dirty)
        self._cancel_btn.setEnabled(self._is_dirty)

    def has_unsaved_changes(self) -> bool:
        """Return True if the settings form has unsaved edits."""
        return self._is_dirty and self._project is not None

    def confirm_leave(self) -> bool:
        """Prompt before discarding unsaved settings changes."""
        if not self.has_unsaved_changes():
            return True
        if confirm_discard_changes(self, "Project Settings"):
            self.reset_from_project()
            return True
        return False

    def set_project(self, project: Project | None) -> None:
        """Bind a Project to the settings form."""
        self._project = project
        has_project = project is not None
        self._empty_state.setVisible(not has_project)
        self._scroll.setVisible(has_project)
        self._action_bar.setVisible(has_project)
        self._banner.clear()

        if project is None:
            self._is_dirty = False
            self._update_buttons()
            return
        self.reset_from_project()

    def reset_from_project(self) -> None:
        """Reload all fields from the active project without emitting dirty state."""
        if self._project is None:
            return
        self._loading = True
        try:
            d = self._project.defaults
            self._name_edit.setText(self._project.name)
            self._location_edit.setText(str(self._project.root_path))
            self._description_edit.setPlainText(d.description)

            self._set_combo_by_text(self._engine_combo, d.target_engine)
            self._set_combo_by_data(self._style_combo, d.art_style)
            self._set_combo_by_data(self._perspective_combo, d.perspective)

            has_canvas = d.canvas_width is not None and d.canvas_height is not None
            self._custom_canvas_check.setChecked(has_canvas)
            self._canvas_width_spin.setEnabled(has_canvas)
            self._canvas_height_spin.setEnabled(has_canvas)
            self._canvas_width_spin.setValue(d.canvas_width or 0)
            self._canvas_height_spin.setValue(d.canvas_height or 0)

            self._fps_spin.setValue(d.fps)
            self._set_combo_by_text(self._transparency_combo, d.transparency_mode)
        finally:
            self._loading = False

        self._is_dirty = False
        self._update_buttons()
        self.dirty_changed.emit(False)

    def build_defaults(self) -> ProjectDefaults:
        """Construct and validate ProjectDefaults from the current form values."""
        canvas_w: int | None = None
        canvas_h: int | None = None
        if self._custom_canvas_check.isChecked():
            canvas_w = self._canvas_width_spin.value()
            canvas_h = self._canvas_height_spin.value()

        return ProjectDefaults(
            art_style=str(self._style_combo.currentData()),
            perspective=str(self._perspective_combo.currentData()),
            target_engine=self._engine_combo.currentText(),
            fps=self._fps_spin.value(),
            description=self._description_edit.toPlainText().strip(),
            canvas_width=canvas_w,
            canvas_height=canvas_h,
            transparency_mode=self._transparency_combo.currentText(),
        )

    def _on_save_clicked(self) -> None:
        try:
            defaults = self.build_defaults()
        except ValidationError as exc:
            self._banner.show_message(str(exc), variant="error")
            return
        self._banner.clear()
        self.save_requested.emit(defaults)

    def mark_saved(self, project: Project) -> None:
        """Update form state after successful persistence."""
        self._project = project
        self._is_dirty = False
        self._update_buttons()
        self.dirty_changed.emit(False)
        self._banner.show_message("Project settings saved.", variant="success")

    def show_error(self, message: str) -> None:
        """Show a persistence error without discarding user edits."""
        self._banner.show_message(message, variant="error")

    @staticmethod
    def _set_combo_by_text(combo: QComboBox, value: str) -> None:
        idx = combo.findText(value)
        combo.setCurrentIndex(idx if idx >= 0 else 0)

    @staticmethod
    def _set_combo_by_data(combo: QComboBox, value: str) -> None:
        # Remove any previously added dynamic legacy entries before matching.
        for i in range(combo.count() - 1, -1, -1):
            if combo.itemText(i).startswith("Legacy ("):
                combo.removeItem(i)

        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)
            return

        if value:
            combo.addItem(f"Legacy ({value})", value)
            combo.setCurrentIndex(combo.count() - 1)
        else:
            combo.setCurrentIndex(0)
