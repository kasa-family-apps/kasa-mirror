# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The layout the user chose for the multi view (COKLU-YERLESIM-01): one of five (multi_layout.MODES; automatic is the default and the old behaviour) and, for the custom layout,
the number of columns. One value for the whole program, remembered in settings.ini; the multi view, the Görünüm menu and Settings all read and set this one object, so they
can never disagree. The order of the phones is remembered separately (multi_view.py)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Signal

from ...host import userdata
from .multi_layout import DEFAULT_COLUMNS, MAX_COLUMNS, MODES


def _settings() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


class _Setting(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._mode: str | None = None
        self._columns: int | None = None
        self._center: bool | None = None

    @property
    def center(self) -> bool:
        """KASA Control Center shows itself in the empty multi view while every phone has a window of its own (KONTROL-MERKEZI-01); the user may turn that off (default: on)."""
        if self._center is None:
            self._center = str(_settings().value("multiview/control_center", "true")).lower() != "false"
        return self._center

    def set_center(self, on: bool) -> None:
        on = bool(on)
        if on == self.center:
            return
        self._center = on
        s = _settings()
        s.setValue("multiview/control_center", "true" if on else "false")
        s.sync()
        self.changed.emit()

    @property
    def mode(self) -> str:
        if self._mode is None:
            value = str(_settings().value("multiview/layout", "auto"))
            self._mode = value if value in MODES else "auto"
        return self._mode

    @property
    def columns(self) -> int:
        if self._columns is None:
            try:
                value = int(_settings().value("multiview/columns", DEFAULT_COLUMNS))
            except (TypeError, ValueError):
                value = DEFAULT_COLUMNS
            self._columns = value if 1 <= value <= MAX_COLUMNS else DEFAULT_COLUMNS
        return self._columns

    def set_mode(self, mode: str) -> None:
        if mode not in MODES or mode == self.mode:
            return
        self._mode = mode
        s = _settings()
        s.setValue("multiview/layout", mode)
        s.sync()
        self.changed.emit()

    def set_columns(self, columns: int) -> None:
        columns = int(columns)
        if not 1 <= columns <= MAX_COLUMNS or columns == self.columns:
            return
        self._columns = columns
        s = _settings()
        s.setValue("multiview/columns", columns)
        s.sync()
        self.changed.emit()

    def reset(self) -> None:
        """Back to the defaults (the automatic layout; the number of columns for the custom one)."""
        self.set_mode("auto")
        self.set_columns(DEFAULT_COLUMNS)
        self.set_center(True)

    def forget(self) -> None:
        """(tests) read the file again."""
        self._mode = self._columns = self._center = None


setting = _Setting()
