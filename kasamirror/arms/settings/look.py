# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How the Settings window looks: KASA Mirror's own design (a calm teal accent, rounded cards, a slim indicator bar on the chosen category), made from the application's
palette so the light, the dark and the Windows theme all fit and a change of theme is followed. The category icons are drawn here (no image files, sharp at any scale)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from ...ports import icons

ICON = 24
_cache: dict = {}


def _mix(a: QColor, b: QColor, share: float) -> QColor:
    return QColor(round(a.red() + (b.red() - a.red()) * share), round(a.green() + (b.green() - a.green()) * share), round(a.blue() + (b.blue() - a.blue()) * share))


def is_dark() -> bool:
    return QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


CATEGORY_SYMBOL = {"general": "sliders", "appearance": "contrast", "capture": "camera", "video": "record", "files": "folder", "connection": "wifi", "updates": "refresh", "agents": "plug",
                   "about": "info"}                                   # which KEIS symbol each page of the window has


def category_icon(kind: str) -> QIcon:
    """The icon of a page of the Settings window: its KEIS symbol, from the icon arm (the arm keeps the picture for the theme and scale it is asked in)."""
    screen = QApplication.primaryScreen()
    dpr = max(1.0, screen.devicePixelRatio() if screen else 1.0)
    return icons.glyph_icon(CATEGORY_SYMBOL.get(kind, "info"), ICON, "text", dpr)


def sheet() -> str:
    pal = QApplication.palette()
    window, base, text = pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.Base), pal.color(QPalette.ColorRole.WindowText)
    accent, on_accent = pal.color(QPalette.ColorRole.Highlight), pal.color(QPalette.ColorRole.HighlightedText)
    muted = _mix(base, text, 0.84)
    line = _mix(base, text, 0.14)
    hover = _mix(window, text, 0.07)
    selected = _mix(window, accent, 0.22 if is_dark() else 0.14)
    warn = QColor(240, 150, 120) if is_dark() else QColor(176, 56, 24)
    css = lambda c: f"rgb({c.red()},{c.green()},{c.blue()})"      # noqa: E731
    return f"""
#settingswin {{ background: {css(window)}; }}
#settingswin QListWidget#nav {{ background: transparent; border: none; outline: 0; padding: 8px 6px; }}
#settingswin QListWidget#nav::item {{ min-height: 44px; border-radius: 8px; padding-left: 8px; margin: 2px 0; border-left: 3px solid transparent; }}
#settingswin QListWidget#nav::item:hover {{ background: {css(hover)}; }}
#settingswin QListWidget#nav::item:selected {{ background: {css(selected)}; color: {css(text)}; border-left: 3px solid {css(accent)}; }}
#settingswin QScrollArea {{ background: transparent; border: none; }}
#settingswin QWidget#pagebody {{ background: transparent; }}
#settingswin QLabel#pagetitle {{ padding-bottom: 4px; }}
#settingswin QLabel#grouptitle {{ color: {css(text)}; padding: 14px 2px 2px 2px; }}
#settingswin QFrame#card {{ background: {css(base)}; border: 1px solid {css(line)}; border-radius: 10px; }}
#settingswin QFrame#card[notes="true"] {{ background: {css(_mix(base, text, 0.07))}; }}
#settingswin QFrame#sep {{ background: {css(line)}; max-height: 1px; min-height: 1px; border: none; }}
#settingswin QLabel#rowtitle {{ font-weight: 600; }}
#settingswin QLabel#rowdesc {{ color: {css(muted)}; }}
#settingswin QComboBox::drop-down {{ border: none; background: transparent; width: 28px; }}
#settingswin QComboBox::down-arrow {{ image: none; width: 0; height: 0; }}
#settingswin QLineEdit {{ background: {css(window)}; border: 1px solid {css(line)}; border-radius: 6px; padding: 6px 10px; min-height: 24px; }}
#settingswin QLineEdit:focus {{ border-color: {css(accent)}; }}
#settingswin QLineEdit:disabled {{ color: {css(muted)}; }}
#settingswin QListWidget#netlist {{ background: {css(window)}; border: 1px solid {css(line)}; border-radius: 8px; padding: 3px; outline: 0; }}
#settingswin QListWidget#netlist::item {{ border-radius: 6px; border-left: 3px solid transparent; }}
#settingswin QListWidget#netlist::item:hover {{ background: {css(hover)}; }}
#settingswin QListWidget#netlist::item:selected {{ background: {css(selected)}; border-left: 3px solid {css(accent)}; }}
#settingswin QLabel#warn {{ color: {css(warn)}; }}
#settingswin QComboBox {{ background: {css(window)}; border: 1px solid {css(line)}; border-radius: 6px; padding: 6px 12px; min-height: 24px; }}
#settingswin QComboBox QAbstractItemView {{ background: {css(base)}; color: {css(text)}; selection-background-color: {css(accent)}; selection-color: {css(on_accent)}; outline: 0; }}
#settingswin QComboBox QAbstractItemView::item:hover, #settingswin QComboBox QAbstractItemView::item:selected {{ background: {css(accent)}; color: {css(on_accent)}; }}
#settingswin QComboBox {{ combobox-popup: 0; }}
#settingswin QComboBox:hover {{ border-color: {css(muted)}; }}
#settingswin QPushButton {{ background: {css(window)}; border: 1px solid {css(line)}; border-radius: 6px; padding: 6px 16px; min-height: 24px; }}
#settingswin QPushButton:hover:!disabled {{ border-color: {css(muted)}; }}
#settingswin QPushButton:disabled {{ color: {css(muted)}; }}
#settingswin QPushButton:focus {{ outline: none; border: 2px solid {css(accent)}; padding: 5px 15px; }}
#settingswin QPushButton#primary {{ background: {css(accent)}; color: {css(on_accent)}; border: none; font-weight: 600; }}
#settingswin QPushButton#primary:focus {{ border: 2px solid {css(text)}; padding: 4px 14px; }}
"""
