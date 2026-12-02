# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Choosing a folder on a connected phone (Settings > Dosyalar ve kayıtlar): one side of the file window, showing only that phone, with "choose this folder". Nothing is copied or changed
on the phone; it is only listed over the connection that already exists."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout

from ...ports import looks, Device, tr
from . import look
from .panel import FilePane


class PhoneFolderDialog(QDialog):
    def __init__(self, serial: str, title: str, start: str, parent=None):
        super().__init__(parent)
        self.setObjectName("xferwin")
        self.setWindowTitle(tr("xfer.choose_folder_title"))
        self.pane = FilePane()
        self.pane.set_devices([Device(serial, "device", name=title)])
        for widget in (self.pane.combo, self.pane.default_btn):
            widget.hide()
        self.pane.forbid_drag()
        self.pane.choose(serial, start)
        choose = QPushButton(tr("xfer.choose_this"))
        choose.setDefault(True)
        choose.clicked.connect(self.accept)
        cancel = QPushButton(tr("xfer.cancel"))
        cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(choose)
        row.addWidget(cancel)
        lay = QVBoxLayout(self)
        lay.addWidget(self.pane, 1)
        lay.addLayout(row)
        looks.sheet(self, look.sheet)
        self.resize(560, 480)

    def folder(self) -> str:
        return self.pane.folder
