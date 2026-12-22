# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A one-line control inside a menu:   Words   [−]  value  [+]    The menu stays open, so the steps can be pressed one after another. It knows nothing about what it steps: the
text size, the phone's volume keys (no value: the phone does not tell this program its volume) or the time of the update check."""
from __future__ import annotations

from ...ports import balloons

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QToolButton, QWidget


class StepRow(QWidget):
    def __init__(self, words: str, down, up, value=None, can=None, tips=("", ""), parent=None):
        """`down()` / `up()` do the step; `value()` is the text between them (None = none); `can()` -> (may go down, may go up)."""
        super().__init__(parent)
        self._value_of, self._can = value, can
        font = QApplication.font("QMenu")
        self.label = QLabel(words)
        self.label.setFont(font)
        self.value = QLabel()
        self.value.setFont(font)
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.minus = self._button("−", down, tips[0], font)
        self.plus = self._button("+", up, tips[1], font)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 1, 12, 1)
        row.setSpacing(6)
        row.addWidget(self.label)
        row.addStretch(1)
        row.addWidget(self.minus)
        if value is not None:
            row.addWidget(self.value)
        row.addWidget(self.plus)
        if value is not None:
            self.value.setMinimumWidth(self.value.fontMetrics().horizontalAdvance("120 %") + 10)
        self.refresh()

    def _button(self, words: str, on_click, tip: str, font) -> QToolButton:
        b = QToolButton()
        b.setText(words)
        b.setFont(font)
        b.setAutoRaise(True)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setMinimumSize(34, 28)
        balloons.say(b, tip)
        b.setAccessibleName(tip or words)
        b.clicked.connect(lambda _c=False: (on_click(), self.refresh()))
        return b

    def refresh(self):
        if self._value_of is not None:
            self.value.setText(str(self._value_of()))
        if self._can is not None:
            down, up = self._can()
            self.minus.setEnabled(down)
            self.plus.setEnabled(up)
