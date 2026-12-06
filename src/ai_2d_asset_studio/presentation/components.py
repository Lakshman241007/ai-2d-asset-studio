"""Reusable Phase 1 design-system UI components."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class CardFrame(QFrame):
    """Standard surface card container."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")


class SectionHeader(QWidget):
    """Consistent view/section header with optional subtitle."""

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self._title_label = QLabel(title)
        self._title_label.setObjectName("TitleLabel")
        layout.addWidget(self._title_label)

        self._subtitle_label = QLabel(subtitle)
        self._subtitle_label.setObjectName("SubtitleLabel")
        self._subtitle_label.setWordWrap(True)
        self._subtitle_label.setVisible(bool(subtitle))
        layout.addWidget(self._subtitle_label)

    def set_title(self, title: str) -> None:
        """Update header title."""
        self._title_label.setText(title)

    def set_subtitle(self, subtitle: str) -> None:
        """Update header subtitle."""
        self._subtitle_label.setText(subtitle)
        self._subtitle_label.setVisible(bool(subtitle))


class StatusBadge(QLabel):
    """Accessible pill badge pairing a text label with semantic variant styling."""

    def __init__(
        self,
        text: str = "",
        variant: str = "neutral",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("StatusBadge")
        self.set_variant(variant)

    def set_variant(self, variant: str) -> None:
        """Set semantic variant ('neutral', 'info', 'success', 'warning', 'error')."""
        self.setProperty("variant", variant)
        self.style().unpolish(self)
        self.style().polish(self)


class InlineBanner(QFrame):
    """Non-intrusive inline validation, error, or success message banner."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("InlineBanner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        self._label = QLabel()
        self._label.setWordWrap(True)
        layout.addWidget(self._label, stretch=1)

        dismiss_btn = QPushButton("Dismiss")
        dismiss_btn.setObjectName("TertiaryButton")
        dismiss_btn.clicked.connect(self.clear)
        layout.addWidget(dismiss_btn)

        self.setVisible(False)

    def show_message(self, message: str, variant: str = "info") -> None:
        """Display an inline banner message."""
        self._label.setText(message)
        self.setProperty("variant", variant)
        self.style().unpolish(self)
        self.style().polish(self)
        self.setVisible(True)

    def clear(self) -> None:
        """Hide and clear the banner."""
        self._label.clear()
        self.setVisible(False)


class EmptyStateWidget(QFrame):
    """Reusable empty-state card with optional primary action."""

    action_clicked = Signal()

    def __init__(
        self,
        title: str,
        description: str,
        action_text: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("EmptyState")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("CardTitleLabel")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("SubtitleLabel")
        desc_lbl.setWordWrap(True)
        desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc_lbl)

        if action_text:
            btn = QPushButton(action_text)
            btn.setObjectName("PrimaryButton")
            btn.clicked.connect(self.action_clicked.emit)
            layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter)


def confirm_discard_changes(parent: QWidget, context: str) -> bool:
    """Prompt the user before discarding unsaved edits; return True if discard is confirmed."""
    reply = QMessageBox.warning(
        parent,
        "Unsaved Changes",
        f"You have unsaved changes in {context}. Discard your changes?",
        QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        QMessageBox.StandardButton.Cancel,
    )
    return reply == QMessageBox.StandardButton.Discard
