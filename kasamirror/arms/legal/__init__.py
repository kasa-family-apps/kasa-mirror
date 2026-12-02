# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Legal arm: the privacy policy inside the application. Its control centre is LegalArm; the files are its suckers:

  policy   the policy texts shipped in assets/privacy (English primary, other languages when present) and their lookup
  dialog   the window that shows it, offline
  about    the About window and the licence notices window (Hakkında menu)
"""
from __future__ import annotations

from ...ports import LanguagePort
from .about import AboutDialog, NoticesDialog, notices_file
from .dialog import PrivacyDialog


class LegalArm:
    def __init__(self, language: LanguagePort):
        self._language = language
        self._dialog: PrivacyDialog | None = None
        self._about: AboutDialog | None = None
        self._notices: NoticesDialog | None = None

    def show_privacy(self, parent=None) -> None:
        """Open the policy (one window; asking again brings it forward)."""
        if self._dialog is None:
            self._dialog = PrivacyDialog(self._language, parent)
            self._dialog.finished.connect(lambda _r: setattr(self, "_dialog", None))
        self._dialog.show()
        self._dialog.raise_()
        self._dialog.activateWindow()

    def show_about(self, parent=None) -> None:
        """Open the About window (name, version, publisher, support, where the licences are). One window; asking again brings it forward."""
        if self._about is None:
            self._about = AboutDialog(parent)
            self._about.finished.connect(lambda _r: setattr(self, "_about", None))
        self._about.show()
        self._about.raise_()
        self._about.activateWindow()

    def has_licences(self) -> bool:
        return notices_file() is not None

    def open_licences(self, parent=None) -> bool:
        """Open the third-party licence notices window; False (nothing opens) when the file is not in this installation."""
        if not self.has_licences():
            return False
        if self._notices is None:
            self._notices = NoticesDialog(parent)
            self._notices.finished.connect(lambda _r: setattr(self, "_notices", None))
        self._notices.show()
        self._notices.raise_()
        self._notices.activateWindow()
        return True


__all__ = ["LegalArm"]
