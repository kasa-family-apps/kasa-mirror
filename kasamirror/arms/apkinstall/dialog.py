# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The window of one APK installation (APK-KURULUM-01): first the question (which phone, which app, what is on the phone already), then the progress, then the result with "open the app" when
it worked. It only shows and asks; the arm (__init__.py) does the work and tells it what happened. Every word is a translation key; the look is the program's own."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from ...ports import tr


def size_text(n: int) -> str:
    for unit, k in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= k:
            return f"{n / k:.1f} {unit}"
    return f"{n} B"


class ApkDialog(QDialog):
    install_clicked = Signal()
    copy_clicked = Signal()
    open_clicked = Signal()

    def __init__(self, phone: str, info, installed: str | None):
        super().__init__(None)
        self.setObjectName("apkdialog")
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(420)
        self._phone, self._info, self._installed = phone, info, installed
        self.heading = QLabel()
        self.heading.setWordWrap(True)
        self.heading.setObjectName("heading")
        self.form = QFormLayout()
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self._values: dict[str, QLabel] = {}
        for key in ("target", "app", "package", "version", "size", "file"):
            value = QLabel()
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._values[key] = value
            self.form.addRow(QLabel(), value)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setObjectName("muted")
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)                                   # adb gives no percentage: a moving bar says "working"
        self.bar.setTextVisible(False)
        self.bar.hide()
        self.result = QLabel()
        self.result.setWordWrap(True)
        self.result.hide()
        self.install = QPushButton()
        self.install.setObjectName("primary")
        self.install.setDefault(True)
        self.copy = QPushButton()
        self.cancel = QPushButton()
        self.open = QPushButton()
        self.open.hide()
        self.install.clicked.connect(self.install_clicked)
        self.copy.clicked.connect(self.copy_clicked)
        self.open.clicked.connect(self.open_clicked)
        self.cancel.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        for b in (self.open, self.copy, self.install, self.cancel):
            buttons.addWidget(b)
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 18, 20, 16)
        column.setSpacing(10)
        for w in (self.heading, ):
            column.addWidget(w)
        column.addLayout(self.form)
        for w in (self.note, self.bar, self.result):
            column.addWidget(w)
        column.addLayout(buttons)
        self.retranslate()

    # ---- the words (also again when the language changes while it is open)

    def retranslate(self) -> None:
        info = self._info
        self.setWindowTitle(tr("apk.title"))
        self.heading.setText(tr("apk.ask", phone=self._phone))
        labels = {"target": "apk.target", "app": "apk.app", "package": "apk.package", "version": "apk.version", "size": "apk.size", "file": "apk.file"}
        for row, key in enumerate(labels):
            self.form.itemAt(row, QFormLayout.ItemRole.LabelRole).widget().setText(tr(labels[key]))
        name = info.label or info.package
        self._values["target"].setText(self._phone)
        self._values["app"].setText(name)
        self._values["package"].setText(info.package)
        self._values["version"].setText(info.version_name or tr("apk.unknown"))
        self._values["size"].setText(size_text(info.size))
        self._values["file"].setText(info.path)
        if self._installed is None:
            self.note.setText(tr("apk.new") + "\n" + tr("apk.android_asks"))
        else:
            self.note.setText(tr("apk.update", version=self._installed or tr("apk.unknown")) + "\n" + tr("apk.android_asks"))
        self.install.setText(tr("apk.install"))
        self.copy.setText(tr("apk.copy"))
        self.cancel.setText(tr("apk.cancel"))
        self.open.setText(tr("apk.open"))

    # ---- the three states

    def working(self) -> None:
        for b in (self.install, self.copy):
            b.setEnabled(False)
            b.hide()
        self.cancel.setEnabled(False)                              # (adb cannot be stopped half way without leaving the phone in an unknown state)
        self.bar.show()
        self.note.setText(tr("apk.installing", app=self._info.label or self._info.package))

    def show_result(self, ok: bool, text: str) -> None:
        self.bar.hide()
        self.result.show()
        self.result.setText(text)
        self.note.hide()
        self.cancel.setEnabled(True)
        self.cancel.setText(tr("apk.close"))
        self.open.setVisible(ok)
        if ok:
            self.open.setDefault(True)

    def opened(self, ok: bool) -> None:
        if ok:
            self.accept()
        else:
            self.result.setText(self.result.text() + "\n" + tr("apk.open_failed"))
