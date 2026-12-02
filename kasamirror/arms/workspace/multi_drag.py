# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The look of moving a phone in the multi view: a see-through veil over the phone being moved and short smooth slides when phones change places (the picture that follows
the pointer is the common drag preview, drag_preview.py). Small helpers, no state of their own: multi_view.py decides what happens."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

SLIDE_MS = 170                 # a phone sliding to its new place


class Veil(QWidget):
    """A see-through shade over the phone that is being moved (it shows where the card came from)."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(parent.rect())

    def paintEvent(self, _event):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 110))


def slide(widget: QWidget, end: QPoint, on_done=None, ms: int = SLIDE_MS):
    """Move `widget` to `end` smoothly (a short ease-out). The animation is kept on the widget so it is not collected while it runs."""
    anim = QPropertyAnimation(widget, b"pos", widget)
    anim.setDuration(ms)
    anim.setStartValue(widget.pos())
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    if on_done is not None:
        anim.finished.connect(on_done)
    widget._slide = anim
    anim.start()
    return anim
