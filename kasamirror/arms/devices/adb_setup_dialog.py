# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The small "connection preparation" window: shown only when no compatible, trusted adb is on the computer and the user did not already take it in Setup.
One text, the terms in one sentence with the link, one button that accepts and downloads, one that waits. The download is the one in adb_download (Google only,
size, SHA-1, Google LLC signature, safe unpacking, a way back); nothing is contacted before the button is pressed."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from ...ports import tr
from . import adb_download as adbfetch


class _Work(QObject):
    info = Signal(object)
    progress = Signal(int, int)
    done = Signal()
    failed = Signal(str)


class AdbSetupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("adb.prep_title"))
        self.setMinimumWidth(460)
        self._work = _Work()
        self._work.info.connect(lambda info: self.status.setText(tr("adb.info", rev=info.revision, mb=info.size / 1e6)))
        self._work.progress.connect(self._on_progress)
        self._work.done.connect(self.accept)
        self._work.failed.connect(self._on_failed)

        self.text = QLabel(tr("adb.prep_body"))
        self.text.setWordWrap(True)
        self.terms = QLabel(tr("adb.prep_terms"))
        self.terms.setWordWrap(True)
        self.terms.setTextFormat(Qt.TextFormat.RichText)
        self.terms.setOpenExternalLinks(False)                                      # the link is only a name; the click opens Google's page (a bidi isolate must never sit inside a URL)
        self.terms.linkActivated.connect(lambda _name: QDesktopServices.openUrl(QUrl(adbfetch.LICENSE_PAGE)))
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setVisible(False)
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        self.accept_button = QPushButton(tr("adb.accept"))
        self.accept_button.setDefault(True)
        self.accept_button.clicked.connect(self._download)
        self.later_button = QPushButton(tr("adb.later"))
        self.later_button.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.later_button)
        buttons.addWidget(self.accept_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.text)
        layout.addWidget(self.terms)
        layout.addWidget(self.status)
        layout.addWidget(self.bar)
        layout.addLayout(buttons)

    def _download(self):
        self.accept_button.setEnabled(False)
        self.later_button.setEnabled(False)
        self.status.setText(tr("adb.downloading"))
        self.status.setVisible(True)
        self.bar.setRange(0, 0)                                     # waiting for the catalogue; the real size comes with the first progress report
        self.bar.setVisible(True)

        def run():
            try:
                info = adbfetch.fetch_catalogue()
                self._work.info.emit(info)
                adbfetch.install(info, progress=self._work.progress.emit)
                self._work.done.emit()
            except adbfetch.FetchError as e:
                self._work.failed.emit(str(e))

        threading.Thread(target=run, daemon=True).start()

    def _on_progress(self, done, total):
        self.bar.setMaximum(max(total, 1))
        self.bar.setValue(done)

    def _on_failed(self, message):
        self.status.setText(tr("adb.prep_failed", reason=message))
        self.status.setVisible(True)
        self.bar.setVisible(False)
        self.accept_button.setText(tr("adb.prep_retry"))
        self.accept_button.setEnabled(True)
        self.later_button.setEnabled(True)
