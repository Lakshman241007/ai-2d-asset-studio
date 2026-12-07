"""Dialogs for creating a new AI 2D Asset Studio project."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ai_2d_asset_studio.application.media_import_service import ImportSummary
from ai_2d_asset_studio.domain.art_bible import ART_STYLE_PRESETS, PERSPECTIVE_PRESETS
from ai_2d_asset_studio.domain.asset import AssetCategory
from ai_2d_asset_studio.domain.project import ProjectDefaults
from ai_2d_asset_studio.shared.errors import ValidationError


class CreateProjectDialog(QDialog):
    """Modal dialog collecting name, parent location, and initial project defaults."""

    def __init__(self, default_location: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Create New Project")
        self.setMinimumWidth(500)

        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("e.g., PixelKnightRPG")

        self._location_input = QLineEdit(str(default_location))
        browse_button = QPushButton("Browse...")
        browse_button.clicked.connect(self._choose_location)

        location_row = QHBoxLayout()
        location_row.addWidget(self._location_input)
        location_row.addWidget(browse_button)

        self._art_style_combo = QComboBox()
        self._art_style_combo.addItem("Unspecified", "unspecified")
        for key, label in ART_STYLE_PRESETS.items():
            if key != "custom":
                self._art_style_combo.addItem(label, key)

        self._perspective_combo = QComboBox()
        self._perspective_combo.addItem("Unspecified", "unspecified")
        for key, label in PERSPECTIVE_PRESETS.items():
            if key != "custom":
                self._perspective_combo.addItem(label, key)

        self._engine_combo = QComboBox()
        self._engine_combo.addItems(["generic", "roblox", "godot", "unity"])

        self._fps_spin = QSpinBox()
        self._fps_spin.setRange(1, 240)
        self._fps_spin.setValue(12)

        form = QFormLayout()
        form.addRow("Project Name:", self._name_input)
        form.addRow("Location:", location_row)
        form.addRow("Default Art Style:", self._art_style_combo)
        form.addRow("Default Perspective:", self._perspective_combo)
        form.addRow("Target Engine:", self._engine_combo)
        form.addRow("Default FPS:", self._fps_spin)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setObjectName("PrimaryButton")
            ok_button.setText("Create Project")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addSpacing(12)
        layout.addWidget(buttons)

    def _choose_location(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Select Parent Directory for Project",
            self._location_input.text().strip() or str(Path.home()),
        )
        if chosen:
            self._location_input.setText(chosen)

    def accept(self) -> None:
        """Validate required fields before closing the dialog."""
        if not self._name_input.text().strip():
            QMessageBox.warning(self, "Invalid Project Name", "Project name cannot be empty.")
            self._name_input.setFocus()
            return
        if not self._location_input.text().strip():
            QMessageBox.warning(
                self, "Invalid Project Location", "Project location cannot be empty."
            )
            self._location_input.setFocus()
            return
        super().accept()

    def project_name(self) -> str:
        """Return the entered project name."""
        return self._name_input.text()

    def project_location(self) -> Path:
        """Return the entered parent directory path, rejecting blank input."""
        raw = self._location_input.text().strip()
        if not raw:
            raise ValidationError("Project location cannot be empty.")
        return Path(raw)

    def project_defaults(self) -> ProjectDefaults:
        """Return the selected ProjectDefaults."""
        return ProjectDefaults(
            art_style=str(self._art_style_combo.currentData()),
            perspective=str(self._perspective_combo.currentData()),
            target_engine=self._engine_combo.currentText(),
            fps=self._fps_spin.value(),
        )


class ImportSummaryDialog(QDialog):
    """Pre-import validation summary dialog before copying files into the project."""

    def __init__(self, summary: ImportSummary, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Import Media Summary")
        self.setMinimumSize(620, 440)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        counts = QLabel(
            f"Accepted: {summary.accepted_count}   •   "
            f"Warnings: {summary.warning_count}   •   "
            f"Duplicates: {summary.duplicate_count}   •   "
            f"Rejected: {summary.rejected_count}"
        )
        counts.setObjectName("CardTitleLabel")
        layout.addWidget(counts)

        cat_row = QHBoxLayout()
        cat_row.addWidget(QLabel("Assign Category:"))
        self._category_combo = QComboBox()
        for cat in AssetCategory:
            self._category_combo.addItem(cat.value.title(), cat)
        default_idx = self._category_combo.findData(AssetCategory.ITEM)
        if default_idx >= 0:
            self._category_combo.setCurrentIndex(default_idx)
        cat_row.addWidget(self._category_combo)
        cat_row.addStretch(1)
        layout.addLayout(cat_row)

        list_widget = QListWidget()
        for c in summary.candidates:
            dims = (
                f" ({c.metadata.width}x{c.metadata.height})"
                if c.metadata.width and c.metadata.height
                else ""
            )
            item = QListWidgetItem(
                f"[{c.decision.value.upper()}] {c.original_filename}{dims}\n    {c.reason}"
            )
            list_widget.addItem(item)
        layout.addWidget(list_widget, stretch=1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok_btn = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn is not None:
            ok_btn.setObjectName("PrimaryButton")
            importable = len(summary.importable_candidates)
            ok_btn.setText(f"Import ({importable})")
            ok_btn.setEnabled(importable > 0)

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_category(self) -> AssetCategory:
        """Return the chosen AssetCategory for imported items."""
        data = self._category_combo.currentData()
        return data if isinstance(data, AssetCategory) else AssetCategory.ITEM
