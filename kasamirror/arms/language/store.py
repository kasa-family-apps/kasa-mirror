# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The user's language choice, kept in the app's own settings file. Only an explicit choice is saved: until the user
picks a language, the app follows Windows every time it starts; once they pick one it is never replaced by Windows."""
from __future__ import annotations

from PySide6.QtCore import QSettings

from ...host import userdata
from .catalog import CODES


class LanguageStore:
    def __init__(self, settings: QSettings | None = None):
        self._s = settings or QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)

    def explicit(self) -> str | None:
        """The language the user chose, or None when they never did (or the saved code is not one of the 15)."""
        code = str(self._s.value("language/code", ""))
        chosen = str(self._s.value("language/explicit", "false")).lower() in ("true", "1")
        return code if chosen and code in CODES else None

    def setup(self) -> str | None:
        """The language chosen in Setup (noted by the installer in this file), used until the user picks one inside the program; None when there is none."""
        code = str(self._s.value("language/setup", ""))
        return code if code in CODES else None

    def save(self, code: str) -> None:
        self._s.setValue("language/code", code)
        self._s.setValue("language/explicit", True)
        self._s.sync()

    def forget(self) -> None:
        """Back to following Windows' language at every start."""
        self._s.setValue("language/explicit", False)
        self._s.remove("language/setup")                 # Setup's note is forgotten too: Windows' language again
        self._s.sync()
