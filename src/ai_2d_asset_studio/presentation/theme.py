"""Centralized design tokens and dark theme stylesheet for AI 2D Asset Studio."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ThemeTokens:
    """Design system tokens for colors, spacing, typography, and radii."""

    bg_canvas: str = "#15171c"
    bg_sidebar: str = "#1a1d24"
    bg_surface: str = "#1f232c"
    bg_input: str = "#13161b"
    bg_hover: str = "#2a303d"
    border_subtle: str = "#2b313e"
    border_strong: str = "#3a4254"
    accent: str = "#3a6df0"
    accent_hover: str = "#4c7cf5"
    text_primary: str = "#e9ecf2"
    text_secondary: str = "#9aa3b5"
    text_muted: str = "#6d7587"
    success_bg: str = "#173326"
    success_fg: str = "#6ee7b7"
    warning_bg: str = "#362b16"
    warning_fg: str = "#fcd34d"
    error_bg: str = "#381c21"
    error_fg: str = "#fca5a5"
    info_bg: str = "#1a2a47"
    info_fg: str = "#93c5fd"
    radius_sm: int = 6
    radius_md: int = 10
    spacing_sm: int = 8
    spacing_md: int = 16
    spacing_lg: int = 24


TOKENS = ThemeTokens()

DARK_STYLESHEET = f"""
QMainWindow, QDialog {{
    background-color: {TOKENS.bg_canvas};
    color: {TOKENS.text_primary};
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QMenuBar {{
    background-color: {TOKENS.bg_sidebar};
    color: {TOKENS.text_primary};
    border-bottom: 1px solid {TOKENS.border_subtle};
    padding: 2px 6px;
}}

QMenuBar::item:selected {{
    background-color: {TOKENS.bg_hover};
    border-radius: 4px;
}}

QMenu {{
    background-color: {TOKENS.bg_surface};
    color: {TOKENS.text_primary};
    border: 1px solid {TOKENS.border_strong};
}}

QMenu::item:selected {{
    background-color: {TOKENS.accent};
}}

QFrame#Sidebar {{
    background-color: {TOKENS.bg_sidebar};
    border-right: 1px solid {TOKENS.border_subtle};
}}

QFrame#TopBar {{
    background-color: {TOKENS.bg_sidebar};
    border-bottom: 1px solid {TOKENS.border_subtle};
}}

QLabel#SidebarTitle {{
    color: {TOKENS.text_primary};
    font-size: 15px;
    font-weight: 600;
}}

QLabel#SectionHeader {{
    color: {TOKENS.text_muted};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.6px;
    padding-top: 8px;
}}

QLabel#TitleLabel {{
    font-size: 21px;
    font-weight: 600;
    color: {TOKENS.text_primary};
}}

QLabel#CardTitleLabel {{
    font-size: 15px;
    font-weight: 600;
    color: {TOKENS.text_primary};
}}

QLabel#SubtitleLabel {{
    font-size: 13px;
    color: {TOKENS.text_secondary};
}}

QLabel#MutedLabel {{
    font-size: 12px;
    color: {TOKENS.text_muted};
}}

QPushButton#NavButton {{
    text-align: left;
    padding: 8px 12px;
    border-radius: {TOKENS.radius_sm}px;
    border: 1px solid transparent;
    background-color: transparent;
    color: {TOKENS.text_primary};
}}

QPushButton#NavButton:hover:!disabled {{
    background-color: {TOKENS.bg_hover};
}}

QPushButton#NavButton[active="true"] {{
    background-color: #252c3b;
    border: 1px solid {TOKENS.accent};
    color: #ffffff;
    font-weight: 600;
}}

QPushButton#NavButton:disabled {{
    color: {TOKENS.text_muted};
    background-color: transparent;
}}

QFrame#Card {{
    background-color: {TOKENS.bg_surface};
    border: 1px solid {TOKENS.border_subtle};
    border-radius: {TOKENS.radius_md}px;
}}

QFrame#EmptyState {{
    background-color: {TOKENS.bg_surface};
    border: 1px dashed {TOKENS.border_strong};
    border-radius: {TOKENS.radius_md}px;
}}

QFrame#InlineBanner {{
    border-radius: {TOKENS.radius_sm}px;
    padding: 4px 8px;
}}

QFrame#InlineBanner[variant="error"] {{
    background-color: {TOKENS.error_bg};
    border: 1px solid {TOKENS.error_fg};
}}

QFrame#InlineBanner[variant="warning"] {{
    background-color: {TOKENS.warning_bg};
    border: 1px solid {TOKENS.warning_fg};
}}

QFrame#InlineBanner[variant="success"] {{
    background-color: {TOKENS.success_bg};
    border: 1px solid {TOKENS.success_fg};
}}

QFrame#InlineBanner[variant="info"] {{
    background-color: {TOKENS.info_bg};
    border: 1px solid {TOKENS.info_fg};
}}

QLabel#StatusBadge {{
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QLabel#StatusBadge[variant="neutral"] {{
    background-color: {TOKENS.bg_hover};
    color: {TOKENS.text_secondary};
}}

QLabel#StatusBadge[variant="info"] {{
    background-color: {TOKENS.info_bg};
    color: {TOKENS.info_fg};
}}

QLabel#StatusBadge[variant="success"] {{
    background-color: {TOKENS.success_bg};
    color: {TOKENS.success_fg};
}}

QLabel#StatusBadge[variant="warning"] {{
    background-color: {TOKENS.warning_bg};
    color: {TOKENS.warning_fg};
}}

QLabel#StatusBadge[variant="error"] {{
    background-color: {TOKENS.error_bg};
    color: {TOKENS.error_fg};
}}

QPushButton {{
    background-color: {TOKENS.bg_hover};
    color: {TOKENS.text_primary};
    border: 1px solid {TOKENS.border_strong};
    border-radius: {TOKENS.radius_sm}px;
    padding: 7px 14px;
    font-weight: 500;
}}

QPushButton:hover:!disabled {{
    background-color: #343b4b;
}}

QPushButton:focus {{
    border: 1px solid {TOKENS.accent_hover};
}}

QPushButton:disabled {{
    color: {TOKENS.text_muted};
    background-color: {TOKENS.bg_surface};
    border-color: {TOKENS.border_subtle};
}}

QPushButton#PrimaryButton {{
    background-color: {TOKENS.accent};
    border: 1px solid {TOKENS.accent_hover};
    color: #ffffff;
    font-weight: 600;
}}

QPushButton#PrimaryButton:hover:!disabled {{
    background-color: {TOKENS.accent_hover};
}}

QPushButton#PrimaryButton:disabled {{
    background-color: #253457;
    border-color: #2d406b;
    color: #8494b8;
}}

QPushButton#TertiaryButton {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {TOKENS.text_secondary};
    padding: 5px 10px;
}}

QPushButton#TertiaryButton:hover:!disabled {{
    background-color: {TOKENS.bg_hover};
    color: {TOKENS.text_primary};
}}

QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{
    background-color: {TOKENS.bg_input};
    color: {TOKENS.text_primary};
    border: 1px solid {TOKENS.border_strong};
    border-radius: {TOKENS.radius_sm}px;
    padding: 6px 10px;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{
    border: 1px solid {TOKENS.accent_hover};
}}

QLineEdit:read-only {{
    color: {TOKENS.text_secondary};
    background-color: #171a21;
}}

QListWidget {{
    background-color: {TOKENS.bg_input};
    color: {TOKENS.text_primary};
    border: 1px solid {TOKENS.border_subtle};
    border-radius: {TOKENS.radius_sm}px;
    padding: 4px;
}}

QListWidget::item {{
    padding: 8px 10px;
    border-radius: 4px;
}}

QListWidget::item:selected {{
    background-color: #28334d;
    color: #ffffff;
}}

QProgressBar {{
    background-color: {TOKENS.bg_input};
    border: 1px solid {TOKENS.border_subtle};
    border-radius: 4px;
    text-align: center;
    color: {TOKENS.text_primary};
    min-height: 16px;
}}

QProgressBar::chunk {{
    background-color: {TOKENS.accent};
    border-radius: 3px;
}}

QStatusBar {{
    background-color: {TOKENS.bg_sidebar};
    color: {TOKENS.text_secondary};
    border-top: 1px solid {TOKENS.border_subtle};
}}
"""
