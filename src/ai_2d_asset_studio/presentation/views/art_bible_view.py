"""Art Bible workspace view with independent style/perspective and notes."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.domain.art_bible import (
    ART_STYLE_PRESETS,
    PERSPECTIVE_PRESETS,
    ArtBibleProfile,
)
from ai_2d_asset_studio.presentation.components import (
    CardFrame,
    EmptyStateWidget,
    InlineBanner,
    SectionHeader,
    confirm_discard_changes,
)
from ai_2d_asset_studio.shared.errors import ValidationError


class ArtBibleView(QWidget):
    """Project Art Bible editor keeping art style and perspective independent."""

    save_requested = Signal(ArtBibleProfile)
    dirty_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._profile: ArtBibleProfile | None = None
        self._project_root_str: str = ""
        self._is_dirty = False
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 28)
        outer.setSpacing(14)

        outer.addWidget(
            SectionHeader(
                "Art Bible",
                "Define your project's visual identity. Art style and camera perspective are "
                "independent dimensions; references are optional.",
            )
        )

        self._banner = InlineBanner()
        outer.addWidget(self._banner)

        self._empty_state = EmptyStateWidget(
            "No Project Open",
            "Open or create a project to edit its Art Bible.",
        )
        outer.addWidget(self._empty_state)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        container = QWidget()
        root = QVBoxLayout(container)
        root.setContentsMargins(0, 0, 8, 0)
        root.setSpacing(16)

        # Style & Perspective Card
        style_card = CardFrame()
        style_layout = QVBoxLayout(style_card)
        style_layout.setContentsMargins(20, 16, 20, 16)
        style_title = QLabel("Art Style & Camera Perspective")
        style_title.setObjectName("CardTitleLabel")
        style_layout.addWidget(style_title)

        style_form = QFormLayout()
        style_form.setSpacing(10)

        self._style_combo = QComboBox()
        for key, label in ART_STYLE_PRESETS.items():
            self._style_combo.addItem(label, key)

        self._custom_style_edit = QLineEdit()
        self._custom_style_edit.setPlaceholderText("Enter custom art style name...")

        self._perspective_combo = QComboBox()
        for key, label in PERSPECTIVE_PRESETS.items():
            self._perspective_combo.addItem(label, key)

        self._custom_perspective_edit = QLineEdit()
        self._custom_perspective_edit.setPlaceholderText("Enter custom perspective name...")

        self._visual_direction_edit = QPlainTextEdit()
        self._visual_direction_edit.setMaximumHeight(75)
        self._visual_direction_edit.setPlaceholderText(
            "Overall visual direction summary for this project..."
        )

        style_form.addRow("Art Style:", self._style_combo)
        style_form.addRow("Custom Art Style:", self._custom_style_edit)
        style_form.addRow("Camera / Perspective:", self._perspective_combo)
        style_form.addRow("Custom Perspective:", self._custom_perspective_edit)
        style_form.addRow("Visual Direction:", self._visual_direction_edit)
        style_layout.addLayout(style_form)
        root.addWidget(style_card)

        # Notes Card
        notes_card = CardFrame()
        notes_layout = QVBoxLayout(notes_card)
        notes_layout.setContentsMargins(20, 16, 20, 16)
        notes_title = QLabel("Direction Notes")
        notes_title.setObjectName("CardTitleLabel")
        notes_layout.addWidget(notes_title)

        notes_form = QFormLayout()
        notes_form.setSpacing(10)

        self._palette_edit = QPlainTextEdit()
        self._lighting_edit = QPlainTextEdit()
        self._outline_edit = QPlainTextEdit()
        self._texture_edit = QPlainTextEdit()
        self._consistency_edit = QPlainTextEdit()

        for editor, placeholder in (
            (self._palette_edit, "Color palette, saturation, value range..."),
            (self._lighting_edit, "Key light direction, shadow style, rim lighting..."),
            (self._outline_edit, "Line weight, sel-out, hard vs soft edges..."),
            (self._texture_edit, "Brushwork, dithering, noise, surface detail..."),
            (self._consistency_edit, "Proportions, silhouette rules, character anchors..."),
        ):
            editor.setMaximumHeight(68)
            editor.setPlaceholderText(placeholder)

        notes_form.addRow("Palette:", self._palette_edit)
        notes_form.addRow("Lighting:", self._lighting_edit)
        notes_form.addRow("Outline & Edges:", self._outline_edit)
        notes_form.addRow("Texture & Detail:", self._texture_edit)
        notes_form.addRow("Character Consistency:", self._consistency_edit)
        notes_layout.addLayout(notes_form)
        root.addWidget(notes_card)

        # References Card (Optional)
        refs_card = CardFrame()
        refs_layout = QVBoxLayout(refs_card)
        refs_layout.setContentsMargins(20, 16, 20, 16)
        refs_layout.setSpacing(8)
        refs_title = QLabel("Reference Images (Optional)")
        refs_title.setObjectName("CardTitleLabel")
        refs_layout.addWidget(refs_title)

        self._refs_list = QListWidget()
        self._refs_list.setMaximumHeight(100)
        refs_layout.addWidget(self._refs_list)

        refs_btns = QHBoxLayout()
        add_ref_btn = QPushButton("Add Local Reference...")
        add_ref_btn.clicked.connect(self._on_add_reference)
        remove_ref_btn = QPushButton("Remove Selected")
        remove_ref_btn.clicked.connect(self._on_remove_reference)
        refs_btns.addWidget(add_ref_btn)
        refs_btns.addWidget(remove_ref_btn)
        refs_btns.addStretch(1)
        refs_layout.addLayout(refs_btns)
        root.addWidget(refs_card)

        self._scroll.setWidget(container)
        outer.addWidget(self._scroll, stretch=1)

        self._action_bar = QWidget()
        action_layout = QHBoxLayout(self._action_bar)
        action_layout.setContentsMargins(0, 0, 0, 0)
        self._reset_btn = QPushButton("Reset")
        self._reset_btn.clicked.connect(self.reset_from_profile)
        self._save_btn = QPushButton("Save Art Bible")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._on_save_clicked)

        action_layout.addStretch(1)
        action_layout.addWidget(self._reset_btn)
        action_layout.addWidget(self._save_btn)
        outer.addWidget(self._action_bar)

        self._connect_dirty_signals()
        self.set_profile(None)

    def _connect_dirty_signals(self) -> None:
        self._style_combo.currentIndexChanged.connect(self._on_style_changed)
        self._perspective_combo.currentIndexChanged.connect(self._on_perspective_changed)
        self._custom_style_edit.textChanged.connect(self._mark_dirty)
        self._custom_perspective_edit.textChanged.connect(self._mark_dirty)
        self._visual_direction_edit.textChanged.connect(self._mark_dirty)
        self._palette_edit.textChanged.connect(self._mark_dirty)
        self._lighting_edit.textChanged.connect(self._mark_dirty)
        self._outline_edit.textChanged.connect(self._mark_dirty)
        self._texture_edit.textChanged.connect(self._mark_dirty)
        self._consistency_edit.textChanged.connect(self._mark_dirty)

    def _on_style_changed(self) -> None:
        is_custom = str(self._style_combo.currentData()) == "custom"
        self._custom_style_edit.setEnabled(is_custom)
        self._mark_dirty()

    def _on_perspective_changed(self) -> None:
        is_custom = str(self._perspective_combo.currentData()) == "custom"
        self._custom_perspective_edit.setEnabled(is_custom)
        self._mark_dirty()

    def _mark_dirty(self) -> None:
        if self._loading or self._profile is None:
            return
        if not self._is_dirty:
            self._is_dirty = True
            self._update_buttons()
            self.dirty_changed.emit(True)

    def _update_buttons(self) -> None:
        self._save_btn.setEnabled(self._is_dirty)
        self._reset_btn.setEnabled(self._is_dirty)

    def has_unsaved_changes(self) -> bool:
        """Return True if the Art Bible form has unsaved edits."""
        return self._is_dirty and self._profile is not None

    def confirm_leave(self) -> bool:
        """Prompt before discarding unsaved Art Bible edits."""
        if not self.has_unsaved_changes():
            return True
        if confirm_discard_changes(self, "Art Bible"):
            self.reset_from_profile()
            return True
        return False

    def set_profile(
        self, profile: ArtBibleProfile | None, project_root: str = ""
    ) -> None:
        """Bind an ArtBibleProfile to the editor or show the empty state."""
        self._profile = profile
        self._project_root_str = project_root
        has_profile = profile is not None
        self._empty_state.setVisible(not has_profile)
        self._scroll.setVisible(has_profile)
        self._action_bar.setVisible(has_profile)
        self._banner.clear()

        if profile is None:
            self._is_dirty = False
            self._update_buttons()
            return
        self.reset_from_profile()

    def reset_from_profile(self) -> None:
        """Reload editor widgets from the bound ArtBibleProfile."""
        if self._profile is None:
            return
        self._loading = True
        try:
            p = self._profile
            style_idx = self._style_combo.findData(p.art_style)
            self._style_combo.setCurrentIndex(style_idx if style_idx >= 0 else 0)
            self._custom_style_edit.setText(p.custom_art_style)
            self._custom_style_edit.setEnabled(p.art_style == "custom")

            persp_idx = self._perspective_combo.findData(p.perspective)
            self._perspective_combo.setCurrentIndex(persp_idx if persp_idx >= 0 else 0)
            self._custom_perspective_edit.setText(p.custom_perspective)
            self._custom_perspective_edit.setEnabled(p.perspective == "custom")

            self._visual_direction_edit.setPlainText(p.visual_direction)
            self._palette_edit.setPlainText(p.palette_notes)
            self._lighting_edit.setPlainText(p.lighting_notes)
            self._outline_edit.setPlainText(p.outline_notes)
            self._texture_edit.setPlainText(p.texture_notes)
            self._consistency_edit.setPlainText(p.character_consistency_notes)

            self._refs_list.clear()
            missing_refs: list[str] = []
            for ref in p.reference_paths:
                if self._add_reference_item(ref):
                    missing_refs.append(ref)
        finally:
            self._loading = False

        self._is_dirty = False
        self._update_buttons()
        self.dirty_changed.emit(False)
        if missing_refs:
            self._banner.show_message(
                f"{len(missing_refs)} reference file(s) are missing or inaccessible on disk. "
                "Stored paths were preserved.",
                variant="warning",
            )

    @staticmethod
    def _is_reference_accessible(raw_path: str) -> bool:
        try:
            candidate = Path(raw_path)
            if not candidate.is_file():
                return False
            with candidate.open("rb"):
                return True
        except OSError:
            return False

    def _add_reference_item(self, raw_path: str) -> bool:
        """Add a reference item to the list, returning True if missing/inaccessible."""
        accessible = self._is_reference_accessible(raw_path)
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, raw_path)
        if accessible:
            item.setText(raw_path)
            item.setToolTip(raw_path)
            self._refs_list.addItem(item)
            return False

        item.setText(f"[Missing / Inaccessible] {raw_path}")
        item.setToolTip(f"Reference file is missing or inaccessible: {raw_path}")
        self._refs_list.addItem(item)
        return True

    def build_profile(self) -> ArtBibleProfile:
        """Construct and validate an ArtBibleProfile from the form state."""
        if self._profile is None:
            raise ValidationError("No active project for Art Bible.")
        refs = tuple(
            str(
                self._refs_list.item(i).data(Qt.ItemDataRole.UserRole)
                or self._refs_list.item(i).text()
            )
            for i in range(self._refs_list.count())
        )
        return ArtBibleProfile(
            project_id=self._profile.project_id,
            visual_direction=self._visual_direction_edit.toPlainText().strip(),
            art_style=str(self._style_combo.currentData()),
            custom_art_style=self._custom_style_edit.text().strip(),
            perspective=str(self._perspective_combo.currentData()),
            custom_perspective=self._custom_perspective_edit.text().strip(),
            palette_notes=self._palette_edit.toPlainText().strip(),
            lighting_notes=self._lighting_edit.toPlainText().strip(),
            outline_notes=self._outline_edit.toPlainText().strip(),
            texture_notes=self._texture_edit.toPlainText().strip(),
            character_consistency_notes=self._consistency_edit.toPlainText().strip(),
            reference_paths=refs,
        )

    def _on_add_reference(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Reference Image",
            self._project_root_str,
            "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All Files (*)",
        )
        if path:
            if self._add_reference_item(path):
                self._banner.show_message(
                    f"Selected reference '{path}' is missing or inaccessible.",
                    variant="warning",
                )
            self._mark_dirty()

    def _on_remove_reference(self) -> None:
        row = self._refs_list.currentRow()
        if row >= 0:
            self._refs_list.takeItem(row)
            self._mark_dirty()

    def _on_save_clicked(self) -> None:
        try:
            profile = self.build_profile()
        except ValidationError as exc:
            self._banner.show_message(str(exc), variant="error")
            return
        self._banner.clear()
        self.save_requested.emit(profile)

    def mark_saved(self, profile: ArtBibleProfile) -> None:
        """Update editor state after successful save."""
        self._profile = profile
        self._is_dirty = False
        self._update_buttons()
        self.dirty_changed.emit(False)
        self._banner.show_message("Art Bible saved.", variant="success")

    def show_error(self, message: str) -> None:
        """Show a persistence error without losing form edits."""
        self._banner.show_message(message, variant="error")
