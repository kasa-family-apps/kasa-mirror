# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The small layout pieces of the wireless sections: a row that stacks when it is too narrow, and one line of the network list (a phone icon, the remembered name over the pairing
state, the network address at the right). Names and addresses are shown as plain text (they can come from the network)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ...ports import balloons, icons


class Flex(QWidget):
    """Parts side by side; under each other when the row is narrower than `stack_below`. A group of buttons stays at the right."""

    def __init__(self, stack_below: int):
        super().__init__()
        self._below = stack_below
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(10)
        self._groups: list[QBoxLayout] = []

    def add(self, widget: QWidget, stretch: int = 0):
        self._box.addWidget(widget, stretch)

    def add_group(self, buttons: list):
        group = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        group.setSpacing(8)
        group.addStretch(1)
        for button in buttons:
            group.addWidget(button)
        self._box.addLayout(group)
        self._groups.append(group)

    def stacked(self) -> bool:
        return self._box.direction() == QBoxLayout.Direction.TopToBottom

    def resizeEvent(self, event):
        narrow = event.size().width() < self._below
        want = QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        if self._box.direction() != want:
            self._box.setDirection(want)
        super().resizeEvent(event)

    def minimumSizeHint(self) -> QSize:
        return QSize(120, super().minimumSizeHint().height())


class PhoneGlyph(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(22, 28)

    def paintEvent(self, _event):
        p = QPainter(self)
        pm = icons.glyph_pixmap("phone", 22, "text", self.devicePixelRatioF())
        p.drawPixmap((self.width() - 22) // 2, (self.height() - 22) // 2, pm)


class NetRow(QWidget):
    def __init__(self, name: str, state: str, address: str):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)       # a click selects the row of the list
        self.name = QLabel(name)
        self.state = QLabel(state)
        self.address = QLabel(address)
        font = self.name.font()
        font.setWeight(font.Weight.DemiBold)
        self.name.setFont(font)
        self.state.setObjectName("rowdesc")
        self.address.setObjectName("rowdesc")
        for label in (self.name, self.state, self.address):
            label.setTextFormat(Qt.TextFormat.PlainText)
        for label in (self.name, self.state):
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            balloons.say(label, label.text())
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addWidget(self.name)
        words.addWidget(self.state)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 6, 10, 6)
        row.setSpacing(10)
        row.addWidget(PhoneGlyph())
        row.addLayout(words, 1)
        row.addWidget(self.address)

    def minimumSizeHint(self) -> QSize:
        return QSize(120, super().minimumSizeHint().height())
