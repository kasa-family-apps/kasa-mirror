# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Language arm: the central language manager. Every other module asks it for texts by translation KEY (through
ports.tr) and shows them again when it announces a change; none of them holds a language of its own.

  catalog   the 15 JSON catalogues in locales/ (English base and fallback), lookup and missing-key report
  detect    the language Windows displays its own screens in -> one of the 15, else English
  store     the user's explicit choice, saved so Windows' language never replaces it
  names     the 15 language names in each of the 15 UI languages (names.json)
  numbers   whole and decimal numbers in the selected language's format
  bidi      invisible isolates that keep Latin/number pieces readable inside right-to-left (Arabic) texts
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication

from ...ports import texts
from . import catalog, detect, names, numbers
from .store import LanguageStore


class LanguageArm(QObject):
    changed = Signal(str)                    # the new language code, after every module may show its texts again

    def __init__(self, settings=None, system_languages: list[str] | None = None):
        """`settings` and `system_languages` exist for tests (a temporary settings file, a made-up Windows language list)."""
        super().__init__()
        self._store = LanguageStore(settings)
        self._code = self._store.explicit() or self._store.setup() or detect.detect(system_languages)
        texts.install(self.tr)
        self._apply_direction()

    def tr(self, key: str, **values) -> str:
        return catalog.translate(self._code, key, **numbers.localize(self._code, values))      # numbers in the language's own format

    def current(self) -> str:
        return self._code

    def languages(self) -> list[tuple[str, str]]:
        """(code, name) of the 15 languages, the names written in the current language."""
        return names.listing(self._code)

    def is_rtl(self) -> bool:
        return self._code in catalog.RTL

    def choose(self, code: str) -> None:
        """The user picked a language: remember it, switch, and let every open window show its texts again."""
        if code not in catalog.CODES:
            return
        self._store.save(code)
        if code == self._code:
            return
        self._code = code
        self._apply_direction()
        texts.changed.emit()
        self.changed.emit(code)

    def use_system(self) -> None:
        """The user's choice is forgotten: the language Windows shows its own screens in (or English) is used, now and at every start."""
        self._store.forget()
        code = detect.detect(None)
        if code != self._code:
            self._code = code
            self._apply_direction()
            texts.changed.emit()
            self.changed.emit(code)

    def _apply_direction(self):
        """Arabic reads right to left: menus, tabs, cards and tool bars mirror. (The device's picture is not text
        and never mirrors: the viewer keeps its own left-to-right painting.)"""
        app = QGuiApplication.instance()
        if app is not None:
            app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self.is_rtl() else Qt.LayoutDirection.LeftToRight)
