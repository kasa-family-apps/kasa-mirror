# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The picture that follows the pointer while a phone is dragged (common to every drag of a phone: a tab out of the window, a card header out of the multi view or onto another
card, a window of its own back onto the main window): a small copy of the phone's screen, in the phone's own shape.

The picture is the one the phone's canvas ALREADY has (`canvas.thumbnail`): no second mirroring session is started and nothing is asked of the phone. It is refreshed a few times a
second while the drag lasts, so it is live; if taking it ever costs more than a small budget (it would slow the real picture), the feed stops and the last picture is kept, so the drag
never makes the mirroring worse. With no picture yet (a phone that has not drawn a frame) a plain card with the phone's name is shown. The preview is a window of its own (it must
leave the main window), see-through to the mouse, never takes focus; it goes away when the drag ends or is cancelled."""
from __future__ import annotations

import time

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QFontMetrics, QGuiApplication, QImage, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QWidget

from ...ports import looks
from .scale import px

SIDE = 168                      # the longer side of the preview, logical pixels at 100 %
FPS = 12                        # how often the live picture is refreshed
BUDGET_MS = 9.0                 # the live picture is dropped for the last frame when taking it costs more than this on average
RADIUS = 10
OPACITY = 0.94                  # how solid the picture is (a drag that starts from a card of the device list is more see-through)


class PreviewFeed:
    """Takes the pictures. `source(side)` returns a QImage (or None) of the phone as it is now."""

    def __init__(self, source, side: int):
        self._source, self._side = source, side
        self.image: QImage | None = None
        self.live = True
        self._costs: list[float] = []
        self.grabs = 0

    def take(self) -> QImage | None:
        if not self.live and self.image is not None:
            return self.image                                   # costing too much: the last picture stays
        t0 = time.perf_counter()
        try:
            img = self._source(self._side)
        except Exception:
            img = None
        cost = (time.perf_counter() - t0) * 1000
        self.grabs += 1
        if img is not None and not img.isNull():
            self.image = img
        self._costs = (self._costs + [cost])[-6:]
        if len(self._costs) >= 3 and sum(self._costs) / len(self._costs) > BUDGET_MS:
            self.live = False
        return self.image


class DragPreview(QWidget):
    """The preview window. `valid` says the drop would do something (the border is then in the accent colour); otherwise it is plain."""

    def __init__(self, source, title: str, side: int = SIDE, opacity: float | None = None):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._title = title
        self._opacity = OPACITY if opacity is None else opacity
        self._valid = False
        self._side = px(side)
        self.feed = PreviewFeed(source, self._side)
        self._image: QImage | None = None
        self._pos = QPoint()
        self._timer = QTimer(self)
        self._timer.setInterval(round(1000 / FPS))
        self._timer.timeout.connect(self._refresh)
        self._apply(self.feed.take())

    # ---- the picture

    def _apply(self, img: QImage | None):
        self._image = img
        if img is not None and not img.isNull():
            self.resize(self._fit(img.size()))
        else:
            self.resize(QSize(round(self._side * 0.62), self._side))      # a phone-shaped card until a picture exists

    def _fit(self, size: QSize) -> QSize:
        """The phone's own shape, the longer side `side`."""
        dpr = self._image.devicePixelRatio() if self._image is not None else 1.0
        w, h = size.width() / dpr, size.height() / dpr
        k = self._side / max(w, h, 1)
        return QSize(max(24, round(w * k)), max(24, round(h * k)))

    def _refresh(self):
        img = self.feed.take()
        if img is not None and img is not self._image:
            self._apply(img)
            self._place()
        self.update()

    def thumbnail_live(self) -> bool:
        return self.feed.live

    # ---- following the pointer

    def move_to(self, global_pos: QPoint, valid: bool):
        self._pos = global_pos
        if valid != self._valid:
            self._valid = valid
            self.update()
        self._place()
        if not self.isVisible():
            self.show()
            self._timer.start()
        self.raise_()

    def _place(self):
        size = self.size()
        where = self._pos - QPoint(size.width() // 2, size.height() // 3)           # the pointer holds the picture near its top middle
        screen = QGuiApplication.screenAt(self._pos) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        where.setX(max(area.left(), min(where.x(), area.right() - size.width())))
        where.setY(max(area.top(), min(where.y(), area.bottom() - size.height())))
        self.move(where)

    def end(self):
        """The drag is over (dropped or cancelled): the preview is gone."""
        self._timer.stop()
        self.hide()
        self.deleteLater()

    # ---- drawing

    def paintEvent(self, _event):                                   # noqa: N802 (Qt name)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        pal = self.palette()
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        clip = QPainterPath()
        clip.addRoundedRect(r, looks.radius(RADIUS), looks.radius(RADIUS))
        p.setOpacity(self._opacity)
        if self._image is not None and not self._image.isNull():
            p.setClipPath(clip)
            p.drawImage(self.rect(), self._image)
            p.setClipping(False)
        else:
            p.fillPath(clip, pal.color(QPalette.ColorRole.Window))
            p.setPen(pal.color(QPalette.ColorRole.WindowText))
            fm = QFontMetrics(self.font())
            p.drawText(self.rect().adjusted(8, 0, -8, 0), int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                       fm.elidedText(self._title, Qt.TextElideMode.ElideRight, self.width() * 2))
        p.setOpacity(1.0)
        edge = pal.color(QPalette.ColorRole.Highlight if self._valid else QPalette.ColorRole.Mid)
        p.setPen(QPen(edge, 3.0 if self._valid else 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(clip)
