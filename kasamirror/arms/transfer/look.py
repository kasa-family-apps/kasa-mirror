# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How the file window looks, in the manner of Windows 11 File Explorer and the colours of the rest of KASA Mirror: icons that come from the icon arm (KEIS symbols and file-type pictures, sharp at any
scale, right on both themes) and one style sheet made from the application's own palette, so the light, the dark and the Windows theme all fit and a change of theme is
followed. Only looks: nothing here knows how files are copied."""
from __future__ import annotations

import posixpath

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap, QTransform
from PySide6.QtWidgets import QApplication

from ...ports import icons, looks, textsize

ICON = 20                                    # logical pixels of a row's icon

CATEGORIES = {                               # extension -> what the icon shows
    "image": {"jpg", "jpeg", "png", "gif", "webp", "bmp", "heic", "heif", "avif", "tif", "tiff", "dng", "svg"},
    "video": {"mp4", "mkv", "mov", "avi", "webm", "3gp", "m4v", "ts", "wmv", "flv"},
    "audio": {"mp3", "m4a", "aac", "wav", "flac", "ogg", "opus", "amr", "wma", "mid"},
    "doc": {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "rtf", "odt", "ods", "csv", "md", "json", "xml", "html"},
    "archive": {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso"},
    "apk": {"apk", "xapk", "apks", "aab", "exe", "msi"},
}


def category(name: str, is_dir: bool) -> str:
    if is_dir:
        return "dir"
    ext = posixpath.splitext(name.lower())[1].lstrip(".")
    for kind, extensions in CATEGORIES.items():
        if ext in extensions:
            return kind
    return "file"


def is_dark() -> bool:
    return QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


TOOL_SYMBOL = {"up": "arrow_up", "refresh": "refresh", "pc": "monitor", "phone": "phone", "view": "grid", "arrow": "arrow_right", "check": "check", "chevron": "chevron_right"}


def _dpr() -> float:
    screen = QApplication.primaryScreen()
    return max(1.0, screen.devicePixelRatio() if screen else 1.0)


def _icon(pixmap: QPixmap) -> QIcon:
    """A picture of a file's own content (a thumbnail) as an icon: the same in every state (a selected row must not tint it)."""
    icon = QIcon()
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Selected, QIcon.Mode.Active):
        icon.addPixmap(pixmap, mode)
    return icon


def folder_icon(size: int = ICON) -> QIcon:
    return icons.folder_icon(size)


def file_icon(kind: str, size: int = ICON) -> QIcon:
    return icons.file_icon(kind, size)


def row_icon(kind: str, size: int = ICON) -> QIcon:
    """The picture of a kind at `size` logical pixels (from the icon arm; the big views draw the same pictures larger: sharp at any size)."""
    return folder_icon(size) if kind == "dir" else file_icon(kind, size)


def faded(icon: QIcon, size: int) -> QIcon:
    """The same picture, half transparent: what File Explorer does to an item that was cut and waits to be pasted."""
    dpr = _dpr()
    source = icon.pixmap(QSize(size, size), dpr)
    out = QPixmap(source.size())
    out.setDevicePixelRatio(source.devicePixelRatio())
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setOpacity(0.45)
    painter.drawPixmap(0, 0, source)
    painter.end()
    return QIcon(out)


def tool_icon(kind: str) -> QIcon:
    return icons.glyph_icon(TOOL_SYMBOL[kind], ICON, "button" if kind == "view" and looks.mechanical else "text", _dpr())          # "view" sits on a key


def direction_icon(size: int, flip: bool) -> QIcon:
    """The arrow of a transfer button: light on the accent when the button can be used, muted when it cannot (`flip` points it to the left)."""
    tone = looks.accent_tone
    return icons.glyph_icon("arrow_left" if flip else "arrow_right", size, tone, _dpr(), "muted" if tone == "on_accent" else None)


def ready_icon(size: int = 18) -> QIcon:
    """The small tick that says the window is ready to copy."""
    return icons.glyph_icon("check", size, "success_light", _dpr())


def _mix(a: QColor, b: QColor, share: float) -> QColor:
    """`share` of b over a."""
    return QColor(round(a.red() + (b.red() - a.red()) * share), round(a.green() + (b.green() - a.green()) * share), round(a.blue() + (b.blue() - a.blue()) * share))


def sheet() -> str:
    """The style sheet of the file window, from the colours the application has now."""
    pal = QApplication.palette()
    window, base, text = pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.Base), pal.color(QPalette.ColorRole.WindowText)
    accent, on_accent = pal.color(QPalette.ColorRole.Highlight), pal.color(QPalette.ColorRole.HighlightedText)
    muted = _mix(base, text, 0.74)
    line = _mix(base, text, 0.16)
    hover = _mix(base, text, 0.07)
    selected = _mix(base, accent, 0.30 if is_dark() else 0.18)
    selected_idle = _mix(base, text, 0.12)
    css = lambda c: f"rgb({c.red()},{c.green()},{c.blue()})"      # noqa: E731
    return f"""
QWidget#pane {{ background: {css(base)}; border: 1px solid {css(line)}; border-radius: 8px; }}
#pane QTreeWidget {{ background: {css(base)}; border: 2px solid transparent; border-radius: 6px; outline: 0; padding: 1px; }}
#pane QTreeWidget[dropping="true"] {{ border: 2px solid {css(accent)}; }}
#pane QTreeWidget::item {{ min-height: 30px; border-radius: 0px; padding-right: 6px; }}
#pane QTreeWidget::item:hover {{ background: {css(hover)}; }}
#pane QTreeWidget::item:selected {{ background: {css(selected)}; color: {css(text)}; }}
#pane QTreeWidget::item:selected:!active {{ background: {css(selected_idle)}; color: {css(text)}; }}
#pane QListWidget {{ background: {css(base)}; border: 2px solid transparent; border-radius: 6px; outline: 0; padding: 1px; }}
#pane QListWidget[dropping="true"] {{ border: 2px solid {css(accent)}; }}
#pane QListWidget::item {{ border-radius: 5px; padding: 1px; margin: 0px; }}
#pane QListWidget::item:hover {{ background: {css(hover)}; }}
#pane QListWidget::item:selected {{ background: {css(selected)}; color: {css(text)}; }}
#pane QListWidget::item:selected:!active {{ background: {css(selected_idle)}; color: {css(text)}; }}
#pane QToolButton#viewbtn {{ border: 1px solid {css(line)}; border-radius: 6px; padding: 4px 8px; background: transparent; color: {css(text)}; }}
#pane QToolButton#viewbtn:hover {{ background: {css(hover)}; }}
#pane QToolButton#viewbtn::menu-indicator {{ image: none; width: 0px; }}
#pane QHeaderView::section {{ background: transparent; color: {css(muted)}; border: none; border-right: 1px solid {css(line)}; padding: 5px 8px; }}
#pane QHeaderView::section:last {{ border-right: none; }}
#pane QHeaderView::section:hover {{ background: {css(hover)}; color: {css(text)}; }}
#pane QFrame#address {{ background: {css(base)}; border: 1px solid {css(line)}; border-radius: 6px; }}
#pane QFrame#address QToolButton {{ border: none; border-radius: 4px; padding: 3px 6px; background: transparent; }}
#pane QFrame#address QToolButton:hover {{ background: {css(hover)}; }}
#pane QToolButton#nav {{ border: none; border-radius: 5px; padding: 4px; background: transparent; }}
#pane QToolButton#nav:hover {{ background: {css(hover)}; }}
#pane QComboBox {{ background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 4px 8px; font-weight: 600; font-size: {textsize.px(15)}px; min-height: 22px; }}
#pane QComboBox:hover {{ border-color: {css(line)}; background: {css(hover)}; }}
#pane QComboBox::drop-down {{ border: none; width: 0px; }}
#pane QComboBox[pick="true"] {{ padding-right: 24px; }}
#pane QPushButton#flat {{ background: {css(_mix(base, text, 0.07))}; border: 1px solid {css(line)}; border-radius: 5px; padding: 4px 10px; color: {css(text)}; }}
#pane QPushButton#flat:hover:!disabled {{ background: {css(hover)}; }}
#pane QPushButton#flat:disabled {{ color: {css(muted)}; }}
#pane QLabel#status {{ color: {css(muted)}; padding: 0 2px; }}
#pane QLabel#count {{ color: {css(muted)}; padding: 0 2px; }}
#xferwin QToolButton#dir {{ background: {css(accent)}; color: {css(on_accent)}; border: none; border-radius: 8px; font-size: {textsize.px(12)}px; font-weight: 600; }}
#xferwin QToolButton#dir:hover:!disabled {{ background: {css(_mix(accent, on_accent, 0.14))}; }}
#xferwin QToolButton#dir:disabled {{ background: {css(_mix(window, text, 0.07))}; border: 1px solid {css(line)}; color: {css(muted)}; font-weight: 400; font-size: {textsize.px(11)}px; }}
#xferwin QLabel#hint {{ color: {css(muted)}; }}
#xferwin QLabel#note {{ color: {css(muted)}; }}
#xferwin QFrame#rule {{ background: {css(line)}; max-height: 1px; min-height: 1px; border: none; }}
#xferwin QWidget#progress {{ background: {css(base)}; border: 1px solid {css(line)}; border-radius: 8px; }}
#xferwin QProgressBar {{ background: {css(_mix(base, text, 0.10))}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }}
#xferwin QProgressBar::chunk {{ background: {css(accent)}; border-radius: 4px; }}
#xferwin QLabel#result {{ color: {css(muted)}; }}
"""
