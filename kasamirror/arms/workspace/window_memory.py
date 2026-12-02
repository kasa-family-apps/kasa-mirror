# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the window remembers between runs: where the main window stands, how big the device list is, and for each phone
how big its picture WINDOW was (one size for the upright shape, one for the sideways shape). The zoom is never remembered: every session starts at 100 %.

Full screen is never remembered and never mixes with these sizes: a window in full screen or maximized is skipped when saving, so
leaving full screen brings back the normal size. A maximized main window is remembered only as a yes/no next to its normal rect."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QSettings, QSize
from PySide6.QtGui import QGuiApplication

from ...host import device_prefs, userdata


def _settings() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def _ints(text: str, count: int) -> list[int] | None:
    try:
        values = [int(v) for v in str(text).split(",")]
    except ValueError:
        return None
    return values if len(values) == count else None


def _float(text) -> float | None:
    try:
        v = float(str(text).replace(",", "."))
    except ValueError:
        return None
    return v if 1.0 <= v <= 120.0 else None


class WindowMemory:
    # --- the main window ------------------------------------------------------------------------

    @staticmethod
    def load_main() -> dict:
        """{'pos': QPoint|None, 'screen': str, 'size': QSize|None (the device list's size), 'maximized': bool}."""
        s = _settings()
        pos = _ints(s.value("window/pos", ""), 2)
        size = _ints(s.value("window/list_size", ""), 2)
        return {"pos": QPoint(*pos) if pos else None, "screen": str(s.value("window/screen", "")),
                "size": QSize(*size) if size and size[0] > 100 and size[1] > 100 else None,
                "maximized": str(s.value("window/maximized", "false")).lower() == "true"}

    @staticmethod
    def save_main(frame_pos: QPoint, screen_name: str, list_size: QSize | None, maximized: bool):
        s = _settings()
        s.setValue("window/maximized", "true" if maximized else "false")
        if not maximized:                                   # a maximized window has no position of its own: the normal one stays as it was
            s.setValue("window/pos", f"{frame_pos.x()},{frame_pos.y()}")
            s.setValue("window/screen", screen_name)
        if list_size is not None and not maximized:
            s.setValue("window/list_size", f"{list_size.width()},{list_size.height()}")
        s.sync()

    # --- one phone's picture --------------------------------------------------------------------

    @staticmethod
    def load_view(serial: str, portrait: bool) -> QSize | None:
        v = _ints(device_prefs.get(serial, "view_portrait" if portrait else "view_landscape"), 2)
        return QSize(*v) if v and v[0] >= 100 and v[1] >= 100 else None

    @staticmethod
    def save_view(serial: str, portrait: bool, size: QSize):
        device_prefs.put(serial, "view_portrait" if portrait else "view_landscape", f"{size.width()},{size.height()}")

    # --- the sizes the user typed in when the real ones cannot be known --------------------------------

    @staticmethod
    def load_monitor_diag(screen_name: str) -> float | None:
        """The monitor's diagonal in inches the user typed in for the monitor with this name (None = use what the monitor reports)."""
        return _float(_settings().value(f"screens/{screen_name}/diagonal_in", ""))

    @staticmethod
    def save_monitor_diag(screen_name: str, inches: float | None):
        s = _settings()
        s.setValue(f"screens/{screen_name}/diagonal_in", "" if inches is None else f"{inches:g}")
        s.sync()

    @staticmethod
    def load_phone_diag(serial: str) -> float | None:
        return _float(device_prefs.get(serial, "diagonal_in"))

    @staticmethod
    def forget_diagonals():
        s = _settings()
        s.beginGroup("screens")
        for screen in s.childGroups():
            s.remove(f"{screen}/diagonal_in")
        s.endGroup()
        s.sync()
        device_prefs.forget_all("diagonal_in")

    @staticmethod
    def save_phone_diag(serial: str, inches: float | None):
        device_prefs.put(serial, "diagonal_in", "" if inches is None else f"{inches:g}")


def load_aspect_lock() -> bool:
    """The aspect lock (the window keeps the phone's shape while it is resized) is on unless the user switched it off."""
    return str(_settings().value("window/aspect_lock", "true")).lower() != "false"


def save_aspect_lock(on: bool):
    s = _settings()
    s.setValue("window/aspect_lock", "true" if on else "false")
    s.sync()


def load_scroll_hint() -> bool:
    """The scrolling helper (Görünüm > Kaydırma yardımını göster) is on unless the user switched it off; one choice for every phone."""
    return str(_settings().value("view/scroll_hint", "true")).lower() != "false"


def save_scroll_hint(on: bool):
    s = _settings()
    s.setValue("view/scroll_hint", "true" if on else "false")
    s.sync()


def load_magnet_hint() -> bool:
    """The one-time note "hold Shift to separate" (after the first magnetic join) was shown already. (A new key since MANYETIK-PENCERE-BILGI-01: the first note sat in the status row and went unseen.)"""
    return str(_settings().value("window/magnet_note_seen", "false")).lower() == "true"


def save_magnet_hint():
    s = _settings()
    s.setValue("window/magnet_note_seen", "true")
    s.sync()


def screen_named(name: str):
    return next((s for s in QGuiApplication.screens() if s.name() == name), None) if name else None
