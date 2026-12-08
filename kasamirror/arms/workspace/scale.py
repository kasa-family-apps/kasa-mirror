# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The text size of the program (YAZI-BOYUTU-01), in ONE place. The reference is the Windows default message font, 9 pt. The size every word and every control follows is
    Windows' own Text size (Settings > Accessibility > Text size, read by `host.windows`)  x  the user's choice in Ayarlar > Genel (100, 105, 110, 115 or 120 %, saved).
Everything the workspace sizes in pixels for text (icon size, button height, the picker's width) is multiplied by `ui_scale()`; a heading is the application font times a factor (`sized`);
the screen scale (100/125/150/200 %) is already handled by Qt and is not applied twice. The phone's picture is not text: it is never touched.

When the choice changes (`choose`) the application font and the fonts Windows keeps for menus, buttons and tool tips are set again from the fonts Windows gave at the start, and
`notifier.changed` is sent once: every piece of the program that fixed a size in pixels (a key, an icon, a header) listens to it and sets that size again, and every heading font made with
`sized` follows by itself. No window is closed or rebuilt, no phone connection is touched."""
from __future__ import annotations

import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ...host import windows
from ...ports import textsize
from .menu_size import FONT_PT as MENU_PT
from .window_memory import load_text_size, save_text_size
from .window_place import watch_windows as screen_keeper

CHOICES = (100, 105, 110, 115, 120)             # the user's choices (percent of the size Windows asks for)
DEFAULT = 100                                   # until the owner decides the final default

_CLASS_FONTS = ("QMenu", "QMenuBar", "QTipLabel", "QStatusBar", "QMessageBox", "QHeaderView", "QAbstractItemView", "QPushButton",
                "QToolButton", "QCheckBox", "QRadioButton", "QComboBox", "QTabBar", "QLabel")
_originals: dict = {}                           # the fonts Windows gave at the start: "" is the application font, the others the class fonts
_user: int | None = None
_applied = False
_last: int | None = None                          # the size (percent) the program was last set to


notifier = textsize                       # `changed` is sent once when the choice changes (ports.TextSizeHub: the arms listen to the same one)


def user_percent() -> int:
    """The user's choice (100 until it was changed)."""
    global _user
    if _user is None:
        _user = load_text_size()
    return _user


def effective_percent() -> int:
    """What the program follows: Windows' Text size times the user's choice (Windows' own setting is kept, the choice comes on top of it)."""
    return round(windows.text_scale_percent() * user_percent() / 100)


def _scaled(font: QFont, percent: int) -> QFont:
    out = QFont(font)
    out.setPointSizeF(font.pointSizeF() * percent / 100)
    return out


def apply_system_text_scale(app: QApplication) -> int:
    """Set the application font and the class fonts to the size to follow, from the fonts Windows gave (safe to call again: it never compounds). At the start nothing is changed when the
    size is 100 %. Returns the percentage applied."""
    global _applied
    if not _originals:
        _originals[""] = QFont(app.font())
        _originals.update({cls: QFont(QApplication.font(cls)) for cls in _CLASS_FONTS})
    global _last
    percent = _last = effective_percent()
    if percent != 100 or _applied:
        app.setFont(_scaled(_originals[""], percent))
        _applied = True
    _scale_class_fonts(app, percent)                  # (always: the menus have a size of their own)
    return percent


def _scale_class_fonts(app: QApplication, percent: int) -> None:
    """Windows keeps a font of its own for menus, buttons, tool tips ... A global setFont does not reach them, and app.setStyle() resets them, so they are set from the fonts Windows gave
    at the start, scaled."""
    for cls in _CLASS_FONTS:
        if cls in _originals:
            font = QFont(_originals[cls])
            if cls in ("QMenu", "QMenuBar"):
                font.setPointSizeF(MENU_PT)
            app.setFont(_scaled(font, percent), cls)


def reapply_class_fonts(app: QApplication) -> None:
    """After the style was set (Qt resets the class fonts then): scale them again."""
    if _originals:
        _scale_class_fonts(app, effective_percent())


def choose(percent: int) -> bool:
    """The user picked a text size: saved, applied to the whole program at once, and announced. False when it is not one of the choices or nothing changed."""
    global _user
    if percent not in CHOICES or percent == user_percent():
        return False
    _user = percent
    save_text_size(percent)
    apply_system_text_scale(QApplication.instance())
    notifier.changed.emit()
    _refit()
    return True


def _refit() -> None:
    """The windows took the room the new size needs: every window of the program is made to fit its screen again (window_place: the same rule as for another screen or another scale; a phone's
    window keeps the phone's shape)."""
    screen_keeper()._screens()


def follow_windows() -> bool:
    """Windows' own Text size may have changed (it is read again): the program follows at once, without a restart. The user's own choice is not touched: it is saved and comes on top of
    whatever Windows says. Nothing happens when the size to follow is the one already applied."""
    if _last is None or effective_percent() == _last:
        return False
    apply_system_text_scale(QApplication.instance())
    notifier.changed.emit()
    _refit()
    return True


WM_SETTINGCHANGE = 0x001A


class _SystemSettings(QAbstractNativeEventFilter):
    """Windows tells every window when one of its settings changed (Settings > Accessibility > Text size among them); the message is only a reason to read the setting again."""

    def __init__(self):
        super().__init__()
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)                           # (Windows sends several messages for one change: act once, when they stopped)
        self._timer.timeout.connect(follow_windows)

    def nativeEventFilter(self, event_type, message):          # noqa: N802 (Qt name)
        if event_type == b"windows_generic_MSG":
            if wintypes.MSG.from_address(int(message)).message == WM_SETTINGCHANGE:
                self._timer.start()
        return False, 0


_filter: _SystemSettings | None = None


def watch_windows(app: QApplication) -> None:
    """The program follows Windows' Text size while it runs (there is no Qt signal for it). Only Windows sends this message."""
    global _filter
    if sys.platform == "win32" and _filter is None:
        _filter = _SystemSettings()
        app.installNativeEventFilter(_filter)


def stop_watching(app: QApplication) -> None:
    """The program ends: Windows' messages are no longer watched."""
    global _filter
    if _filter is not None:
        app.removeNativeEventFilter(_filter)
        _filter._timer.stop()
        _filter = None


ui_scale = textsize.scale                    # application font size relative to the 9 pt Windows default (never below 1)
px = textsize.px
sized = textsize.sized
