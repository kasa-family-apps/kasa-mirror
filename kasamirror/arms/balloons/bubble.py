# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The bubble itself: KASA's own explanation balloon: a small, plain speech bubble with a tail, in the colours of the theme. One for the whole program, in place of Windows' tooltip.

It is shown for what cannot be read otherwise: a button that is only a symbol, and words that are cut short (their whole text). A control that already says its name gets no
balloon. Long text wraps onto more lines; the bubble stays inside the screen (above the control, or under it when there is no room above); it never takes the mouse or
the keyboard."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFontMetrics, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QAbstractButton, QApplication, QLabel, QTabBar, QToolButton, QWidget


def px(value: int) -> int:
    """Logical pixels at the text size Windows has (never below 1), as everywhere in the program."""
    return round(value * max(1.0, QApplication.font().pointSizeF() / 9.0))


WIDEST = 260             # logical px at 100 %: longer words wrap
TAIL = 7
PAD_X, PAD_Y = 10, 6
SHOWN_MS = 6000


def wanted(widget: QWidget) -> bool:
    """Only for what has no words of its own on screen: a symbol button, or a cut-short text; and whatever was asked for by name (ports.balloons, always=True)."""
    if widget.property("balloon_always"):
        return True
    if isinstance(widget, QAbstractButton):
        if isinstance(widget, QToolButton) and widget.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly:
            return True
        return not widget.text().replace("&", "").strip()
    if isinstance(widget, QLabel):
        full = widget.toolTip().strip()
        return bool(full) and widget.text().strip() != full
    return isinstance(widget, QTabBar)                  # a tab's shortened name


class Balloon(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.text = ""
        self.below = False
        self._tail_at = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_for(self, text: str, over: QRect, screen: QRect) -> None:
        """`over`: the control (global coordinates); `screen`: the free area the balloon must stay in."""
        self.text = text
        fm = QFontMetrics(self.font())
        flags = int(Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextWrapAnywhere if " " not in text else Qt.TextFlag.TextWordWrap)
        box = fm.boundingRect(QRect(0, 0, px(WIDEST), 4000), flags, text)
        w, h = box.width() + 2 * px(PAD_X) + 4, box.height() + 2 * px(PAD_Y) + px(TAIL) + 2      # (a little over: the words are drawn inside a slightly narrower body than they were measured in)
        x = over.center().x() - w // 2
        x = max(screen.left() + 2, min(x, screen.right() - w - 2))
        y = over.top() - h - 2
        self.below = y < screen.top()
        if self.below:
            y = min(over.bottom() + 2, screen.bottom() - h - 2)
        self._tail_at = max(px(14), min(over.center().x() - x, w - px(14)))
        self.setGeometry(x, y, w, h)
        self.show()
        self.raise_()
        self.update()
        self._timer.start(SHOWN_MS)

    def paintEvent(self, _event):                               # noqa: N802 (Qt name)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        tail, at = px(TAIL), self._tail_at
        body = QRectF(0.75, (tail if self.below else 0) + 0.75, self.width() - 1.5, self.height() - tail - 1.5)
        path = QPainterPath()
        path.addRoundedRect(body, px(9), px(9))
        point = QPainterPath()
        edge, tip = (body.top() + 1, 0.75) if self.below else (body.bottom() - 1, self.height() - 0.75)
        point.moveTo(at - tail, edge)
        point.lineTo(at - 2, tip)
        point.lineTo(at + tail, edge)
        point.closeSubpath()
        path = path.united(point)
        face = QColor(pal.color(QPalette.ColorRole.ToolTipBase))
        face.setAlpha(255)
        p.fillPath(path, face)
        p.setPen(QPen(pal.color(QPalette.ColorRole.Highlight), 1.4))
        p.drawPath(path)
        p.setPen(pal.color(QPalette.ColorRole.ToolTipText))
        p.drawText(body.toRect().adjusted(px(PAD_X), px(PAD_Y), -px(PAD_X), -px(PAD_Y)), int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), self.text)
        p.end()
