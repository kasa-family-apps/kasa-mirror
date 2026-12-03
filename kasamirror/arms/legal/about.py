# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Hakkında: the About window and the licence notices window. Only facts that are verified are shown:

  name and version   from the program itself (kasamirror.__version__, the same number the installer carries)
  publisher          KASA Family Apps (the publisher the installer registers)
  support            the public contact address of the privacy policy (assets/privacy)
  open source        free and open source, its licence (GPL-3.0-or-later, the owner's decision) and the three promises (no accounts, no ads, no tracking), in the same words as the Settings page
  licences           where the licences of the third-party components are

The notices file ships next to the program (installed) or at the top of the source folder (development). Everything is local."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from ... import APP_NAME, LICENSE_ID, __version__
from ...ports import texts, textsize, tr

PUBLISHER = "KASA Family Apps"
SUPPORT_EMAIL = "kasafamilyapps@gmail.com"           # the contact address written in the privacy policy (11. İletişim / Contact)
NOTICES_NAME = "THIRD_PARTY_NOTICES.md"


def notices_file() -> Path | None:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[3]
    path = base / NOTICES_NAME
    return path if path.is_file() else None


class NoticesDialog(QDialog):
    """The third-party licence notices, read from the file that ships with the program."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModal(False)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        path = notices_file()
        self.view.setMarkdown(path.read_text(encoding="utf-8", errors="replace") if path else tr("about.no_licences"))
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.view, 1)
        layout.addLayout(buttons)
        height = self.fontMetrics().height()
        self.resize(height * 46, height * 40)
        texts.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.setWindowTitle(tr("menu.licences"))
        self.close_button.setText(tr("privacy.close"))


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModal(False)
        self.name = QLabel(APP_NAME)
        textsize.sized(self.name, 1.6, 0, QFont.Weight.Bold)
        self.version = QLabel()
        self.publisher = QLabel()
        self.support = QLabel()
        self.support.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.oss = QLabel()                                   # free and open source (bold), the licence and the three promises under it
        self.oss.setObjectName("heading")
        textsize.sized(self.oss, 1.0, 1, QFont.Weight.DemiBold)
        self.oss_sub = QLabel()
        self.oss_sub.setWordWrap(True)
        self.licences = QLabel()
        self.licences.setWordWrap(True)
        self.open_button = QPushButton()
        self.open_button.clicked.connect(self._open_notices)
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.open_button)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        for w in (self.name, self.version, self.publisher, self.support):
            layout.addWidget(w)
        layout.addSpacing(8)
        layout.addWidget(self.oss)
        layout.addWidget(self.oss_sub)
        layout.addSpacing(8)
        layout.addWidget(self.licences)
        layout.addSpacing(8)
        layout.addLayout(buttons)
        self.setFixedWidth(self.fontMetrics().height() * 30)
        self._notices: NoticesDialog | None = None
        texts.changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.setWindowTitle(tr("about.title"))
        self.version.setText(tr("about.version", version=__version__))
        self.publisher.setText(tr("about.publisher"))
        self.support.setText(tr("about.support", email=SUPPORT_EMAIL))
        self.oss.setText(tr("settings.about_oss"))
        self.oss_sub.setText(f"{tr('settings.about_lic')}: {LICENSE_ID}" + chr(10) + tr("settings.about_oss_sub"))
        found = notices_file() is not None
        self.licences.setText(tr("about.licences_text") if found else tr("about.no_licences"))
        self.open_button.setText(tr("about.open_licences"))
        self.open_button.setVisible(found)
        self.close_button.setText(tr("privacy.close"))
        self.adjustSize()

    def _open_notices(self):
        if self._notices is None:
            self._notices = NoticesDialog(self)
            self._notices.finished.connect(lambda _r: setattr(self, "_notices", None))
        self._notices.show()
        self._notices.raise_()
        self._notices.activateWindow()
