# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The one-line zoom control inside the Görünüm menu:   Yakınlaştırma   [−]  100%  [+]  [Sıfırla]
It shows the zoom the picture really has and follows it while the menu is open (the menu stays open when a button is pressed, so the
steps can be pressed one after another). Each step is 25 %, from 25 % to 200 %, a share of the phone's real size on this monitor
(window_fit.py). A button that cannot do more says why in its balloon (largest the screen allows, 200 %, 25 %)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QToolButton, QWidget

from ...ports import balloons, tr


class ZoomRow(QWidget):
    def __init__(self, tab, parent=None):
        super().__init__(parent)
        self._fit = tab.fit
        self.label = QLabel()
        self.minus = self._button("−", lambda: self._fit.zoom_out())
        self.value = QLabel()
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value.setLayoutDirection(Qt.LayoutDirection.LeftToRight)        # "100%" reads the same in every language
        self.plus = self._button("+", lambda: self._fit.zoom_in())
        self.reset = self._button("", lambda: self._fit.zoom_reset())
        self.reset.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 3, 12, 3)
        row.setSpacing(6)
        row.addWidget(self.label)
        row.addSpacing(10)
        row.addWidget(self.minus)
        row.addWidget(self.value)
        row.addWidget(self.plus)
        row.addSpacing(4)
        row.addWidget(self.reset)
        for w in (self.label, self.minus, self.plus, self.reset):
            w.setFont(QApplication.font("QMenu"))
        font = QApplication.font("QMenu")
        font.setBold(True)
        self.value.setFont(font)
        self.value.setMinimumWidth(self.value.fontMetrics().horizontalAdvance("200%") + 14)
        self._fit.signals.changed.connect(self.refresh)
        self.refresh()

    def _button(self, text: str, on_click) -> QToolButton:
        b = QToolButton()
        b.setText(text)
        b.setAutoRaise(True)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setMinimumSize(34, 28)
        b.clicked.connect(lambda _c=False: on_click())
        return b

    def refresh(self):
        """Words and state: the real zoom, which buttons can still act, and why not."""
        fit = self._fit
        self.label.setText(tr("zoom.label"))
        self.value.setText(f"{round(fit.percent())}%")
        balloons.say(self.minus, tr("zoom.out"))
        balloons.say(self.plus, tr("zoom.in"))
        self.reset.setText(tr("zoom.reset"))
        ready = fit.reference() is not None
        self.minus.setEnabled(ready and fit.can_out())
        self.plus.setEnabled(ready and fit.can_in())
        self.reset.setEnabled(ready)
        if ready and not fit.can_out():
            balloons.say(self.minus, tr("zoom.limit_min"))
        if ready and not fit.can_in():
            balloons.say(self.plus, tr(fit.why_not_in()))
