# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the multi view says while no phone is in it (COKLU-GORUNUM-BOS-01, the design the owner approved): a KEIS symbol, the name of the view, and one line that follows the state of the program,
and, when phones are mirrored in windows of their own, a second line that says they can be brought here. It speaks of nothing else (no cable, no code, no way of connecting). The state is told by the
window (`set_windowed`, how many phones have a window of their own); the multi view shows this only while it holds no phone, so it goes away by itself when the first phone joins."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ...ports import icons, looks, textsize, tr

ICON = 56                      # logical pixels at 100 %
MAX_WIDTH = 480


class EmptyState(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("multiempty")
        self._windowed = 0
        self.icon = QLabel()
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        textsize.sized(self.title, 1.0, 4, QFont.Weight.DemiBold)
        self.state = QLabel()
        self.sub = QLabel()
        looks.sheet(self.title, "color: palette(text);")
        looks.sheet(self.state, "color: palette(text);")
        looks.sheet(self.sub, "color: palette(placeholder-text);")
        inner = QWidget()                                            # the words take the room they have, up to a comfortable width, and sit in the middle
        inner.setMaximumWidth(MAX_WIDTH)
        inner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(10)
        for label in (self.icon, self.title, self.state, self.sub):
            label.setWordWrap(label is not self.icon)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            column.addWidget(label)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        row.addWidget(inner, 100)
        row.addStretch(1)
        box = QVBoxLayout(self)
        box.setContentsMargins(24, 24, 24, 24)
        box.addStretch(1)
        box.addLayout(row)
        box.addStretch(1)
        self.retranslate()

    def set_windowed(self, count: int) -> None:
        """How many phones are mirrored in windows of their own right now."""
        if count != self._windowed:
            self._windowed = count
            self.retranslate()

    def retranslate(self) -> None:
        self.title.setText(tr("multi.menu"))
        n = self._windowed
        self.state.setText(tr("multi.state_none") if n == 0 else tr("multi.state_one") if n == 1 else tr("multi.state_many", count=n))
        self.sub.setText(tr("multi.move_hint"))
        self.sub.setVisible(n > 0)
        self.refresh_icon()

    def refresh_icon(self) -> None:
        dpr = self.devicePixelRatioF()
        self.icon.setPixmap(icons.glyph_pixmap("grid", ICON, "text", dpr))
