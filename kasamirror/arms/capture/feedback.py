# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The look of a finished screenshot: a short, soft flash over the part of the picture that was captured, and a small notice that fades away. Both are
see-through widgets laid over the device's picture: they never take the mouse or the keyboard (every click goes through to the picture), they remove
themselves, and they are not part of the screenshot (the screenshot is cut from the phone's own full-resolution picture, never from the screen). No sound."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ...ports import looks, icons, tr
from .notice_size import NoticePlan, plan

FLASH_MS = 220                 # the flash: up fast, down softly
FLASH_PEAK = 80                # the strongest it gets (of 255): visible, never blinding
NOTICE_MS = 3400               # how long the notice stays: fully clear for about 3 seconds, then it fades out softly (about a third of a second)
NOTICE_KEYS = [(0.0, 0.0), (0.05, 1.0), (0.91, 1.0), (1.0, 0.0)]


class _Overlay(QWidget):
    """A see-through layer over part of the picture that ignores the mouse and the keyboard."""

    def __init__(self, anchor: QWidget, rect: QRect):
        super().__init__(anchor)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(rect)
        self.alpha = 0.0                                   # 0..1 : how much of the effect is visible now
        self._anim = QVariantAnimation(self)

    def play(self, duration: int, keyframes: list[tuple[float, float]], easing=QEasingCurve.Type.OutCubic):
        self._anim.setDuration(duration)
        for at, value in keyframes:
            self._anim.setKeyValueAt(at, value)
        self._anim.setEasingCurve(easing)
        self._anim.valueChanged.connect(self._tick)
        self._anim.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self._anim.start()

    def _tick(self, value):
        self.alpha = float(value)
        self.update()


class Flash(_Overlay):
    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(255, 255, 255, round(FLASH_PEAK * self.alpha)))


class Notice(_Overlay):
    """The small confirmation: a dark rounded plate with a green check mark and the words. Its size follows the visible picture (notice_size.py): the same rule in the single
    view and in every cell of the multi view. When `on_click` is given (always, when a file was saved) the plate is a button: a click shows the saved file in Windows Explorer,
    and while the mouse is on it the notice stays."""

    def __init__(self, anchor: QWidget, picture: QRect, full: str, short: str, on_click: Callable[[], None] | None = None):
        self._on_click = on_click
        self._plan = plan(picture.size(), anchor.font(), full, short, with_symbol=on_click is not None)
        pl = self._plan
        font = QFont(anchor.font())
        font.setPointSizeF(pl.point_size)
        font.setWeight(QFont.Weight.DemiBold)
        self._font = font
        super().__init__(anchor, QRect(picture.x() + (picture.width() - pl.width) // 2, picture.bottom() - pl.height - pl.margin, pl.width, pl.height))
        self._text_rect = QRect(pl.pad_x + pl.check + pl.gap, pl.pad_y, self.width() - 2 * pl.pad_x - pl.check - pl.gap - pl.extra_right, self.height() - 2 * pl.pad_y)
        if on_click is not None:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip(tr("capture.reveal_tip"))

    @property
    def plan(self) -> NoticePlan:
        return self._plan

    def enterEvent(self, event):
        if self._on_click is not None and self._anim.state() == QVariantAnimation.State.Running:
            self._anim.pause()                                 # the mouse is on it: it stays until the mouse leaves
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._anim.state() == QVariantAnimation.State.Paused:
            self._anim.resume()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._on_click is not None and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self._on_click()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event):
        pl = self._plan
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(self.alpha)
        body = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(QColor(22, 24, 30, 248))
        radius = min(14.0, body.height() / 2)
        if looks.mechanical:                                                 # a square plate of the theme's darkest metal over the picture
            p.fillRect(self.rect(), QColor(icons.metal()["sh"]))
            icons.bevel(p, self.rect(), outline=True, depth=2)
        else:
            p.drawRoundedRect(body, radius, radius)
        cy = self.height() / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(icons.tone_color("success"))
        circle = QRectF(pl.pad_x, cy - pl.check / 2, pl.check, pl.check)
        p.drawEllipse(circle)
        tick = round(pl.check * 0.72)                                       # the tick is the KEIS check symbol (icon arm), on the green disc
        p.drawPixmap(round(circle.center().x() - tick / 2), round(circle.center().y() - tick / 2), icons.glyph_pixmap("check", tick, "on_plate", self.devicePixelRatioF()))
        p.setFont(self._font)
        p.setPen(QColor(250, 250, 252))
        p.drawText(self._text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), pl.text)
        if self._on_click is not None:                                   # a small folder: the plate opens the file's folder
            fw, fh = pl.check * 0.95, pl.check * 0.72
            fx, fy = self.width() - pl.pad_x - fw, cy - fh / 2
            side = round(max(fw, fh * 1.3))                                    # the small folder is the KEIS folder symbol (icon arm)
            p.drawPixmap(round(fx + fw / 2 - side / 2), round(cy - side / 2), icons.glyph_pixmap("folder", side, "on_plate", self.devicePixelRatioF()))


def show_feedback(anchor: QWidget, region: QRect, full_text: str, short_text: str, picture: QRect, on_click: Callable[[], None] | None = None):
    """The flash over `region` (widget coordinates of `anchor`), then the notice near the bottom of `picture` (the visible picture). `on_click`: the notice shows the saved file when
    it is clicked. Everything removes itself."""
    flash = None
    if not region.isEmpty():                                                       # (an empty region: only the notice, as for a saved video)
        flash = Flash(anchor, region.intersected(anchor.rect()))
        flash.play(FLASH_MS, [(0.0, 0.0), (0.22, 1.0), (1.0, 0.0)])
    notice = Notice(anchor, picture.intersected(anchor.rect()), full_text, short_text, on_click)
    notice.play(NOTICE_MS, NOTICE_KEYS, QEasingCurve.Type.Linear)
    return flash, notice
