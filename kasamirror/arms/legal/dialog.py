# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The window that shows the privacy policy: the text of the user's language when it exists (English otherwise, with a note),
a button to switch to the primary English text and back. Everything is local, no Internet is needed."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from ...ports import LanguagePort, texts, tr
from . import policy


class PrivacyDialog(QDialog):
    def __init__(self, language: LanguagePort, parent=None):
        super().__init__(parent)
        self._language = language
        self._english = False                                  # the user asked for the primary English text
        self.shown_language = policy.PRIMARY                    # the language the text on screen is really written in
        self.setModal(False)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)       # the texts shipped are Latin-script, left to right
        self.switch = QPushButton()
        self.switch.clicked.connect(self._toggle)
        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.switch)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.note)
        layout.addWidget(self.view, 1)
        layout.addLayout(buttons)
        height = self.fontMetrics().height()
        self.resize(height * 42, height * 44)
        texts.changed.connect(self.refresh)
        self.refresh()

    def _toggle(self):
        self._english = not self._english
        self.refresh()

    def refresh(self):
        """Language or choice changed: title, buttons, note and the text itself are written again."""
        mine = self._language.current()
        wanted = policy.PRIMARY if self._english else mine
        text, used = policy.load(wanted)
        self.view.setMarkdown(text)
        self.shown_language = used
        self.setWindowTitle(tr("privacy.title"))
        self.close_button.setText(tr("privacy.close"))
        has_own = mine in policy.available() and mine != policy.PRIMARY
        self.switch.setVisible(has_own)
        self.switch.setText(tr("privacy.show_mine") if self._english else tr("privacy.show_english"))
        fallback = used != mine and not self._english
        self.note.setText(tr("privacy.fallback_note") if fallback else "")
        self.note.setVisible(fallback)
