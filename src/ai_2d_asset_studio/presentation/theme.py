"""Centralized dark theme styling for AI 2D Asset Studio."""

DARK_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #16181d;
    color: #e6e8ee;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}

QMenuBar {
    background-color: #1c1f26;
    color: #e6e8ee;
    border-bottom: 1px solid #2b303b;
    padding: 2px 6px;
}

QMenuBar::item:selected {
    background-color: #2b303b;
    border-radius: 4px;
}

QMenu {
    background-color: #1f232b;
    color: #e6e8ee;
    border: 1px solid #323846;
}

QMenu::item:selected {
    background-color: #3a6df0;
}

QFrame#Sidebar {
    background-color: #1b1e25;
    border-right: 1px solid #2b303b;
}

QLabel#SidebarTitle {
    color: #f3f4f6;
    font-size: 15px;
    font-weight: 600;
    padding: 4px 2px;
}

QLabel#SectionHeader {
    color: #8b93a7;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.6px;
    padding-top: 8px;
}

QPushButton#NavButton {
    text-align: left;
    padding: 8px 12px;
    border-radius: 6px;
    border: 1px solid transparent;
    background-color: transparent;
    color: #d6dae4;
}

QPushButton#NavButton[active="true"] {
    background-color: #252b38;
    border: 1px solid #3a6df0;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#NavButton:disabled {
    color: #666d7e;
    background-color: transparent;
}

QFrame#Card {
    background-color: #1e222a;
    border: 1px solid #2d3340;
    border-radius: 10px;
}

QLabel#TitleLabel {
    font-size: 22px;
    font-weight: 600;
    color: #f9fafb;
}

QLabel#SubtitleLabel {
    font-size: 13px;
    color: #9aa3b5;
}

QLabel#EmptyStateLabel {
    color: #8b93a7;
    padding: 16px;
}

QPushButton {
    background-color: #2a303c;
    color: #e6e8ee;
    border: 1px solid #3a4152;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #343b4a;
}

QPushButton:pressed {
    background-color: #232833;
}

QPushButton#PrimaryButton {
    background-color: #3a6df0;
    border: 1px solid #4c7cf5;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #4a7af5;
}

QLineEdit, QComboBox, QSpinBox {
    background-color: #13161b;
    color: #e6e8ee;
    border: 1px solid #323846;
    border-radius: 6px;
    padding: 6px 10px;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #3a6df0;
}

QListWidget {
    background-color: #15181e;
    color: #e6e8ee;
    border: 1px solid #2b303b;
    border-radius: 6px;
    padding: 4px;
}

QListWidget::item {
    padding: 8px 10px;
    border-radius: 4px;
}

QListWidget::item:selected {
    background-color: #28334d;
    color: #ffffff;
}

QStatusBar {
    background-color: #1b1e25;
    color: #9aa3b5;
    border-top: 1px solid #2b303b;
}
"""
