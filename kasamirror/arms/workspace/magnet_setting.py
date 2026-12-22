# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What a dragged window is pulled to (MANYETIK-GENISLETME-01): three switches, each on its own, shared by the menus and the Settings window.
  kasa    KASA Mirror's own windows (the only ones that are ever joined into a group)
  screen  the edges of each monitor's free area
  other   the visible edges of other programs' windows (they are only looked at: never moved, sized, activated or joined)
All three are on unless the user switched one off."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Signal

from ...host import userdata

NAMES = ("kasa", "screen", "other")


class _SnapSetting(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._kept: dict = {}                    # asked at every drag step: read once, kept (set() is the only writer)

    @staticmethod
    def _store() -> QSettings:
        return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)

    def get(self, name: str) -> bool:
        if name not in self._kept:
            self._kept[name] = str(self._store().value(f"window/snap_{name}", "true")).lower() != "false"
        return self._kept[name]

    def set(self, name: str, on: bool) -> None:
        on = bool(on)
        if name not in NAMES or on == self.get(name):
            return
        s = self._store()
        s.setValue(f"window/snap_{name}", "true" if on else "false")
        s.sync()
        self._kept[name] = on
        self.changed.emit()

    def reset(self) -> None:
        for name in NAMES:
            self.set(name, True)


setting = _SnapSetting()
