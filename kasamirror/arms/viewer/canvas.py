# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The widget that paints the phone: the latest picture, fitted and optionally rotated. Mouse and keyboard
events are handed to the PointerInput and KeyboardInput suckers; the geometry is in geometry.py."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QTransform
from PySide6.QtWidgets import QWidget

from ...ports import looks, looks, Frame, PhoneLinkPort, texts, tr
from . import geometry, glpicture
from .keyboard import KeyboardInput
from .pointer import PointerInput

BACKGROUND = QColor(12, 12, 14)
TEXT = QColor(170, 170, 178)
TEXT_ON_LIGHT = QColor(28, 31, 38)


def picture_ground() -> QColor:
    """The colour around the picture: the look's own when it names one, else the viewer's dark ground. Only the surround: the picture itself is drawn as it comes."""
    return QColor(looks.picture_ground) if looks.picture_ground else BACKGROUND


def ground_text() -> QColor:
    """The words written straight on that ground: light on a dark ground, near-black on a light one."""
    return TEXT_ON_LIGHT if picture_ground().lightness() >= 128 else TEXT
MESSAGE_FLAGS = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap      # long reasons wrap, they are never cut at the edge


class Canvas(QWidget):
    native_changed = Signal()            # first frame, or the phone changed its resolution/rotation

    def __init__(self, link: PhoneLinkPort, parent=None):
        super().__init__(parent)
        self._link = link
        self._frame: Frame | None = None
        self._thumb: QImage | None = None                  # the last small copy given by thumbnail()
        self._view_rotation = 0          # degrees clockwise, multiples of 90
        self._zoom: tuple[float, float] | None = None      # the size the picture should be drawn at (device-independent), None = fill the area
        self._scroll: tuple[float, float] | None = None    # how far a picture bigger than the area has been moved (device pixels), None = the top
        self._space = False                                # Space is held: the mouse moves a picture that is bigger than the window
        self._drag_from: QPointF | None = None             # where a picture-moving drag started (widget position)
        self._drag_scroll: tuple[float, float] = (0.0, 0.0)
        self._moved = False                                # the picture was moved while Space was held (so the Space is not typed into the phone)
        self._message = lambda: tr("status.connecting")      # text, or a function asked again at every repaint (follows the language)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)          # the device picture never mirrors, even when the interface is right-to-left
        texts.changed.connect(self.update)
        self._gl: glpicture.GlPicture | None = None        # the graphics card draws the picture when it can; the processor path below is the fallback
        if glpicture.available():
            self._gl = glpicture.GlPicture(self)
            self._gl.failed.connect(self._gl_failed)
            self._gl.setGeometry(self.rect())
            self._gl.show()
            link.set_gpu_output(True)
        self._pointer = PointerInput(self, link)
        self._keyboard = KeyboardInput(link)
        self.setMinimumSize(160, 160)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        link.frame_ready.connect(self._on_frame)

    # --- state ------------------------------------------------------------------------------

    @property
    def view_rotation(self) -> int:
        return self._view_rotation

    def rotate_view(self, delta_degrees: int):
        self._view_rotation = (self._view_rotation + delta_degrees) % 360
        self._push_target()
        self.update()
        self.native_changed.emit()

    def set_message(self, text):
        self._message = text
        self.update()

    def thumbnail(self, side: int, *, cached: bool = True) -> QImage | None:
        """The picture as it is now, shrunk to at most `side` pixels on its longer side, for the preview that follows the pointer while a phone is dragged. It is the frame this canvas
        already has (the processor's picture, or what the graphics card has drawn): nothing is asked of the phone and no second session is started. None before the first picture
        (or while the picture cannot be read); the last small copy is then given again."""
        f = self._frame
        img = None
        if f is not None and f.image is not None:
            img = f.image
            delta = (self._view_rotation - f.view_rotation) % 360
            if delta:
                img = img.transformed(QTransform().rotate(delta))
        elif f is not None and self._gl is not None and self._gl.ready and self._gl.isVisible():
            img = self._gl.grabFramebuffer()
        if img is None or img.isNull():
            return self._thumb if cached else None
        out = img.scaled(QSize(side, side), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if max(img.width(), img.height()) > side else img.copy()
        out.setDevicePixelRatio(1.0)
        self._thumb = out
        return out

    def group_picture(self, height: int) -> QImage | None:
        """The phone's picture as the person sees it (rotation included), at most `height` pixels high, made from the frame this canvas already has: for the video of all
        phones. None before the first picture."""
        f = self._frame
        if f is None:
            return None
        if f.yuv is not None:                                   # the card draws it: the picture is made from the decoded planes, at the size wanted
            w, h = f.native_w, f.native_h
            turned = self._view_rotation % 180 == 90
            scale = min(1.0, height / (w if turned else h))
            img = self._link.picture_of(f.yuv.keep, max(2, round(w * scale)), max(2, round(h * scale)))
            delta = self._view_rotation
        else:
            img, delta = f.image, (self._view_rotation - f.view_rotation) % 360
        if img is None or img.isNull():
            return None
        if delta:
            img = img.transformed(QTransform().rotate(delta))
        return img if img.height() <= height else img.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)

    def _message_text(self) -> str:
        return self._message() if callable(self._message) else self._message

    @property
    def gpu_active(self) -> bool:
        """True while the graphics card draws the picture."""
        return self._gl is not None

    def gl_placement(self):
        return self._placement()

    def _gl_failed(self, why: str):
        """The graphics-card path could not draw: from now on the processor path does (the phone sends scaled pictures again)."""
        self._gl_error = why
        QTimer.singleShot(0, self._drop_gl)

    def _drop_gl(self):
        gl, self._gl = self._gl, None
        self._link.set_gpu_output(False)
        if gl is not None:
            gl.hide()
            gl.dispose()
            gl.deleteLater()
        self._frame = None if (self._frame is not None and self._frame.image is None) else self._frame
        super().update()

    def dispose(self):
        """The phone's picture is going away: the graphics-card objects are freed in their own context first (see GlPicture.dispose)."""
        if self._gl is not None:
            self._gl.dispose()

    def changeEvent(self, event):                                 # noqa: N802 (Qt name)
        if event.type() == QEvent.Type.PaletteChange:
            self.update()                                          # another theme: the surround is painted again (the graphics card path too)
        super().changeEvent(event)

    def update(self, *args):
        super().update(*args)
        if self._gl is not None:
            self._gl.update()

    def native_size(self) -> tuple[int, int]:
        return (self._frame.native_w, self._frame.native_h) if self._frame else (0, 0)

    def rotated_native_size(self) -> tuple[int, int]:
        return geometry.rotated_size(*self.native_size(), self._view_rotation)

    # --- geometry ---------------------------------------------------------------------------

    def set_zoom_size(self, size):
        """The picture is drawn at exactly `size` (a QSize in device-independent pixels, the phone's shape) in the middle of the area, even when
        the area is bigger because the window cannot get that small; None = the picture fills the area. Never bigger than the area."""
        wanted = (size.width(), size.height()) if size is not None else None
        if wanted != self._zoom:
            self._zoom = wanted
            self._scroll = None                                   # a new size starts at the top again
            self._push_target()
            self.update()

    def picture_size(self) -> tuple[float, float]:
        """The size the picture is really drawn at, in device-independent pixels ((0, 0) before the first picture)."""
        placement, dpr = self._placement()
        return (placement.width / dpr, placement.height / dpr) if placement is not None else (0.0, 0.0)

    def picture_rect(self) -> QRect:
        """Where the picture is drawn inside this widget (device-independent pixels), kept inside the widget; the whole widget before the first picture."""
        placement, dpr = self._placement()
        if placement is None:
            return self.rect()
        return QRect(round(placement.x / dpr), round(placement.y / dpr), round(placement.width / dpr), round(placement.height / dpr)).intersected(self.rect())

    def _placement(self):
        dpr = self.devicePixelRatioF()
        wanted = (self._zoom[0] * dpr, self._zoom[1] * dpr) if self._zoom is not None else None
        return geometry.place(self.width() * dpr, self.height() * dpr, *self.rotated_native_size(), wanted=wanted, scroll=self._scroll), dpr

    # --- a picture bigger than the window: moved with Space + drag (the phone never sees these moves) -----

    def can_scroll(self) -> bool:
        """True when the picture is bigger than the window, so part of it is out of sight."""
        placement, dpr = self._placement()
        return placement is not None and any(geometry.scroll_range(self.width() * dpr, self.height() * dpr, placement))

    def scroll_picture(self, dx: float, dy: float):
        """Move the visible part of the picture by (dx, dy) device-independent pixels (positive = further right / down)."""
        placement, dpr = self._placement()
        if placement is None:
            return
        most = geometry.scroll_range(self.width() * dpr, self.height() * dpr, placement)
        cur = (-placement.x, -placement.y)
        new = (min(max(cur[0] + dx * dpr, 0), most[0]), min(max(cur[1] + dy * dpr, 0), most[1]))
        if new != cur:
            self._scroll = new
            self.update()

    def _set_space(self, held: bool):
        self._space = held
        self._drag_from = None
        self._update_cursor()

    def _update_cursor(self):
        if self._space and self.can_scroll():
            self.setCursor(Qt.CursorShape.ClosedHandCursor if self._drag_from is not None else Qt.CursorShape.OpenHandCursor)
        else:
            self.unsetCursor()

    def _push_target(self):
        placement, _dpr = self._placement()
        if placement is not None:
            self._link.set_target(*geometry.decoder_target(placement, self._view_rotation), self._view_rotation)

    def native_point(self, pos, clamp: bool = False):
        """Widget position to (x, y, frame_w, frame_h) in phone pixels, or None on the black bars."""
        placement, dpr = self._placement()
        if self._frame is None or placement is None:
            return None
        point = geometry.to_native(pos.x() * dpr, pos.y() * dpr, placement, self._frame.native_w,
                                   self._frame.native_h, self._view_rotation, clamp)
        return None if point is None else (*point, self._frame.native_w, self._frame.native_h)

    def resizeEvent(self, event):
        self._push_target()
        if self._gl is not None:
            self._gl.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)

    # --- input: handed to the suckers -------------------------------------------------------

    def focusNextPrevChild(self, next_child):
        return False        # let Tab reach the phone instead of moving focus between widgets

    def mousePressEvent(self, e):
        if self._space and self.can_scroll() and e.button() == Qt.MouseButton.LeftButton:
            self._begin_drag(e.position())
            return
        self._pointer.press(e)

    def mouseMoveEvent(self, e):
        if self._drag_from is not None:
            self._drag_to(e.position())
            return
        self._pointer.move(e)

    def mouseReleaseEvent(self, e):
        if self._drag_from is not None and e.button() == Qt.MouseButton.LeftButton:
            self._drag_from = None
            self._update_cursor()
            return
        self._pointer.release(e)

    def wheelEvent(self, e):
        if self._space and self.can_scroll():
            d = e.angleDelta()
            dx, dy = (d.y(), 0) if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else (d.x(), d.y())
            self.scroll_picture(-dx / 120.0 * 60, -dy / 120.0 * 60)
            self._moved = True
            return
        self._pointer.wheel(e)

    def _begin_drag(self, pos: QPointF):
        placement, dpr = self._placement()
        self._drag_from = pos
        self._drag_scroll = (-placement.x, -placement.y) if placement is not None else (0.0, 0.0)
        self._update_cursor()

    def _drag_to(self, pos: QPointF):
        self._scroll = self._drag_scroll                  # the drag is measured from where it started
        self.scroll_picture(self._drag_from.x() - pos.x(), self._drag_from.y() - pos.y())
        self._moved = True

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Space and not e.modifiers() and self.can_scroll():
            if not e.isAutoRepeat() and not self._space:
                self._moved = False
                self._set_space(True)
            e.accept()                                   # held Space moves the picture: it is not typed into the phone while it is held
            return
        if not self._keyboard.handle(e):
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key.Key_Space and self._space and not e.isAutoRepeat():
            moved = self._moved
            self._set_space(False)
            if not moved:                                 # a plain tap of Space is still a space for the phone
                self._link.send_text(" ")
            e.accept()
            return
        super().keyReleaseEvent(e)

    def focusOutEvent(self, e):
        if self._space:
            self._set_space(False)
        super().focusOutEvent(e)

    # --- painting ---------------------------------------------------------------------------

    def _on_frame(self):
        frame = self._link.take_frame()
        if frame is None:
            return
        first_or_resized = self._frame is None or (frame.native_w, frame.native_h) != (
            self._frame.native_w, self._frame.native_h)
        self._frame = frame
        if self._gl is not None and frame.yuv is not None:
            self._gl.show_frame(frame.yuv)
        if first_or_resized:
            self._push_target()
            self.native_changed.emit()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), picture_ground())
        f = self._frame
        placement, dpr = self._placement()
        if f is None or placement is None or f.image is None:
            if f is None or placement is None:
                p.setPen(ground_text())
                p.drawText(self.rect().adjusted(16, 16, -16, -16), MESSAGE_FLAGS, self._message_text())
            return
        w, h, x0, y0 = placement.width, placement.height, placement.x, placement.y
        image = f.image
        if f.view_rotation == self._view_rotation and (image.width(), image.height()) == (w, h):
            # the normal case: the picture is already the right size and orientation, so put its
            # pixels on the screen's pixels without any resampling (that is what keeps it sharp)
            image.setDevicePixelRatio(dpr)
            p.drawImage(QPointF(x0 / dpr, y0 / dpr), image)
        else:
            # transitional frame, produced for an older window size or rotation: scale it for now
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            dest = QRectF(x0 / dpr, y0 / dpr, w / dpr, h / dpr)
            delta = (self._view_rotation - f.view_rotation) % 360
            if delta == 0:
                p.drawImage(dest, image)
            else:
                pre_w, pre_h = (dest.height(), dest.width()) if delta in (90, 270) else (dest.width(), dest.height())
                p.translate(dest.center())
                p.rotate(delta)
                p.drawImage(QRectF(-pre_w / 2, -pre_h / 2, pre_w, pre_h), image)
        self.paint_overlays(p, placement, dpr, drawn=True)

    def paint_overlays(self, p: QPainter, placement, dpr: float, drawn: bool):
        """What goes over the picture, whoever drew it: the scroll bars, and the veil with the words while the link is down. `drawn` = a picture is there."""
        if drawn and placement is not None:
            self._paint_scroll_cue(p, placement, dpr)
        if (self._message and not self._link.is_running) or not drawn:
            p.resetTransform()
            if drawn:
                p.fillRect(self.rect(), QColor(0, 0, 0, 150))
                p.setPen(QColor(255, 255, 255))
            else:
                p.setPen(ground_text())
            p.drawText(self.rect().adjusted(16, 16, -16, -16), MESSAGE_FLAGS, self._message_text())

    def _paint_scroll_cue(self, p: QPainter, placement, dpr: float):
        """Two thin bars along the edges show that the picture is bigger than the window and which part is in view."""
        ww, wh = self.width() * dpr, self.height() * dpr
        most_x, most_y = geometry.scroll_range(ww, wh, placement)
        if not (most_x or most_y):
            return
        p.resetTransform()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 120) if picture_ground().lightness() >= 128 else QColor(255, 255, 255, 110))
        thick = 4.0
        if most_y:
            track = self.height() - 8
            size = max(24.0, track * wh / placement.height)
            top = 4 + (track - size) * (-placement.y / most_y)
            p.drawRoundedRect(QRectF(self.width() - thick - 3, top, thick, size), looks.radius(2), looks.radius(2))
        if most_x:
            track = self.width() - 8
            size = max(24.0, track * ww / placement.width)
            left = 4 + (track - size) * (-placement.x / most_x)
            p.drawRoundedRect(QRectF(left, self.height() - thick - 3, size, thick), looks.radius(2), looks.radius(2))
