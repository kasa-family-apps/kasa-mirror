# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Region snipping of a device screenshot, cut from the full-resolution picture. It is not a window of its own: it covers
the device's picture inside the application window (the frozen screenshot, fitted to that area) and goes away when done."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ...ports import tr

BACKGROUND = QColor(10, 10, 13)
MARGIN = (12, 30, 12, 12)            # left, top, right, bottom in logical pixels (top = at least this; it grows with a long hint)


class SnipOverlay(QWidget):
    """Shows the screenshot fitted to the area it covers. The picture on screen is only for aiming: the
    cut-out comes from the original image, so it keeps every pixel the device has."""

    finished = Signal(object)            # QImage, or None when cancelled

    def __init__(self, image: QImage, anchor: QWidget):
        super().__init__(anchor)                          # a child of the device's picture: no extra window
        self._anchor = anchor
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        anchor.installEventFilter(self)                   # follow the picture when the window is resized
        self.setGeometry(anchor.rect())
        self._image = image
        self._start: QPointF | None = None
        self._now: QPointF | None = None
        self._closed = False
        self._fitted = None
        self._target = QRectF()
        self.region = QRect()                             # what was cut, in the coordinates of the picture area (set before `finished`): where the flash goes

    # --- layout -----------------------------------------------------------------------------

    def _hint_height(self) -> int:
        """Height of the hint at the current width and language: it wraps instead of being cut with an ellipsis."""
        rect = QFontMetrics(self.font()).boundingRect(QRect(0, 0, max(self.width() - 16, 40), 10000), int(Qt.TextFlag.TextWordWrap), tr("capture.hint"))
        return max(MARGIN[1], rect.height() + 14)

    def _layout(self):
        dpr = self.devicePixelRatioF()
        top = self._hint_height()
        area = QRectF(MARGIN[0], top, self.width() - MARGIN[0] - MARGIN[2], self.height() - top - MARGIN[3])
        iw, ih = self._image.width(), self._image.height()
        k = min(area.width() / iw, area.height() / ih, 1.0 / dpr)       # never enlarge past real pixels
        w, h = iw * k, ih * k
        self._target = QRectF(area.x() + (area.width() - w) / 2, area.y() + (area.height() - h) / 2, w, h)
        self._fitted = self._image.scaled(round(w * dpr), round(h * dpr), Qt.AspectRatioMode.IgnoreAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation)
        self._fitted.setDevicePixelRatio(dpr)

    def eventFilter(self, watched, event):
        if watched is self._anchor and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._anchor.rect())
        return False

    def resizeEvent(self, event):
        self._layout()
        super().resizeEvent(event)

    def _selection(self) -> QRectF | None:
        if self._start is None or self._now is None:
            return None
        rect = QRectF(self._start, self._now).normalized().intersected(self._target)
        return rect if rect.width() >= 1 and rect.height() >= 1 else None

    def _to_image(self, rect: QRectF) -> QRect:
        k = self._image.width() / self._target.width()
        x = round((rect.x() - self._target.x()) * k)
        y = round((rect.y() - self._target.y()) * k)
        w = round(rect.width() * k)
        h = round(rect.height() * k)
        return QRect(x, y, w, h).intersected(self._image.rect())

    # --- painting ---------------------------------------------------------------------------

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), BACKGROUND)
        p.setPen(QColor(200, 200, 208))
        p.drawText(QRectF(8, 0, self.width() - 16, self._hint_height()),
                   int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), tr("capture.hint"))
        p.drawImage(self._target.topLeft(), self._fitted)
        sel = self._selection()
        if sel is not None:
            p.fillRect(self._target, QColor(0, 0, 0, 150))
            p.drawImage(sel.topLeft(), self._fitted, QRectF((sel.topLeft() - self._target.topLeft()) *
                                                            self.devicePixelRatioF(), sel.size() * self.devicePixelRatioF()))
            p.setPen(QPen(QColor(40, 220, 220), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(sel)
            crop = self._to_image(sel)
            p.setPen(QColor(255, 255, 255))
            p.drawText(QPointF(sel.x(), max(sel.y() - 6, 14)), f"{crop.width()} × {crop.height()}")

    # --- input ------------------------------------------------------------------------------

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._start = self._now = e.position()
            self.update()
        elif e.button() == Qt.MouseButton.RightButton:
            self._finish(None)

    def mouseMoveEvent(self, e):
        if self._start is not None:
            self._now = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self._start is None:
            return
        sel = self._selection()
        self._start = self._now = None
        if sel is None or sel.width() < 4 or sel.height() < 4:
            self.update()                     # a stray click, let the user try again
            return
        self.region = sel.toAlignedRect()
        self._finish(self._image.copy(self._to_image(sel)))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._finish(None)
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.region = self._target.toAlignedRect()
            self._finish(self._image)

    def _finish(self, image):
        if self._closed:
            return
        self._closed = True
        self._anchor.removeEventFilter(self)
        self.finished.emit(image)
        self.close()
        self._anchor.setFocus()                           # keyboard back to the device's picture

    def start(self):
        self.setGeometry(self._anchor.rect())
        self._layout()
        self.show()
        self.raise_()
        self.setFocus()
