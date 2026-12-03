# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A small, see-through helper that shows how to move a picture that is bigger than the window: the Space key being pressed, a mouse and its
wheel turning up and down, and one line of words. It sits at the bottom middle of the picture, ABOVE where the phone's own navigation buttons
are, and lets the mouse and the keyboard through to the picture and the phone (only its little X takes a click).

While the picture does not fit it stays: the animation plays for two rounds (3.5 s), then the helper stands still and a little more
see-through, and it never disappears by itself. The X closes only the current showing; it comes back at the next enlargement step, or when the
picture stops fitting again after it had fitted. One switch in the Görünüm menu (saved in settings.ini, the same for every phone) turns the helper
and its short status-line note off and on; switching it on again shows it at once when the picture does not fit."""
from __future__ import annotations

from PySide6.QtCore import QRect, QElapsedTimer, QEvent, QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ...ports import looks, icons, Action, texts, tr
from .scale import notifier as text_size, px
from .window_memory import load_scroll_hint, save_scroll_hint

ANIMATE_MS = 3500       # the animation plays this long (two rounds), then the helper stands still
PERIOD_MS = 1750        # one round: the key goes down and up, the wheel turns down and up
FADE_IN_MS = 300
SETTLE_MS = 450         # from the moving look to the still, more see-through look
REST_OPACITY = 0.55     # how visible the still helper is
FRAME_MS = 33           # while it moves
IDLE_MS = 250           # while it stands still: only watching whether the picture still does not fit
BOTTOM_GAP = 14         # distance from the bottom edge of the picture area, on top of the navigation-bar room
NAV_SHARE = 0.065       # the phone's navigation bar is about this share of the picture's height (48 dp of a tall phone): the helper stays above it
SIDE_GAP = 12
MAX_WIDTH = 340
MIN_CANVAS = 230        # a picture area narrower than this has no room for it
PAD = 10
CLOSE = 20              # size of the X

PANEL = QColor(20, 20, 24, 175)
LINE = QColor(255, 255, 255, 215)
FILL = QColor(255, 255, 255, 40)
FILL_DOWN = QColor(255, 255, 255, 120)


class _Setting(QObject):
    """The one switch "Kaydırma yardımını göster", shared by every phone tab and window (saved in settings.ini)."""
    changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self._value: bool | None = None

    @property
    def enabled(self) -> bool:
        if self._value is None:
            self._value = load_scroll_hint()
        return self._value

    def set(self, on: bool):
        on = bool(on)
        if on == self.enabled:
            return
        self._value = on
        save_scroll_hint(on)
        self.changed.emit(on)

    def reload(self):
        self._value = None


setting = _Setting()


class _CloseButton(QWidget):
    """The little X. A sibling of the helper (not its child), so the helper itself can stay completely transparent for the mouse."""

    def __init__(self, canvas: QWidget, on_click):
        super().__init__(canvas)
        self._on_click = on_click
        self._opacity = 0.0
        self._hover = False
        self.setFixedSize(px(CLOSE), px(CLOSE))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)                # clicking it never takes the keyboard from the picture
        self.setMouseTracking(True)
        self.setAccessibleName(tr("scrollhint.close"))
        self.setToolTip(tr("scrollhint.close"))
        self.hide()
        text_size.changed.connect(self._rescale)

    def _rescale(self):
        self.setFixedSize(px(CLOSE), px(CLOSE))

    def retranslate(self):
        self.setAccessibleName(tr("scrollhint.close"))
        self.setToolTip(tr("scrollhint.close"))

    def set_opacity(self, value: float):
        self._opacity = value
        self.update()

    def enterEvent(self, _e):
        self._hover = True
        self.update()

    def leaveEvent(self, _e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._on_click()
            e.accept()
        else:
            e.ignore()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(max(self._opacity, 0.0) + (0.25 if self._hover else 0.0))
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 90 if self._hover else 40))
        p.drawEllipse(r)
        side = round(r.width() * 0.5)
        c = r.center()
        p.drawPixmap(round(c.x() - side / 2), round(c.y() - side / 2), icons.glyph_pixmap("close", side, "on_plate", self.devicePixelRatioF()))       # the KEIS close symbol (icon arm)


class ScrollHint(QWidget):
    def __init__(self, canvas: QWidget):
        super().__init__(canvas)
        self._canvas = canvas
        self._on = False                     # the helper is being shown
        self._dismissed = False              # the user closed the current showing with the X
        self._last_area = 0.0                # the size the picture had at the last look: a bigger one is an enlargement step
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)       # the mouse goes straight through to the picture
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)                              # the keyboard stays with the picture
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.close_button = _CloseButton(canvas, self._dismiss)
        self._clock = QElapsedTimer()
        self._clock.start()
        self._opacity = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(IDLE_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()                  # a light look every 250 ms: whether the picture fits, so the helper comes and goes with it
        self.hide()
        canvas.installEventFilter(self)
        texts.changed.connect(self._retranslate)
        setting.changed.connect(self._setting_changed)
        text_size.changed.connect(self._relayout)            # the words and the helper's size follow the text size

    # --- the menu entry -----------------------------------------------------------------------

    def actions(self) -> list[Action]:
        return [Action("scrollhint.menu", "", order=37, where="menu", group="view", checkable=True, checked=setting.enabled, on_toggle=setting.set)]

    # --- when it is shown ---------------------------------------------------------------------

    @property
    def active(self) -> bool:
        return self._on

    def sync(self):
        """Look at the picture now: show, keep or hide the helper (also asked by the zoom code right after a size change)."""
        if not self._canvas.isVisible():
            self._hide()                      # another tab is in front: nothing to show, but a closed helper stays closed
            return
        can = getattr(self._canvas, "can_scroll", None)
        fits = can is None or not can()
        if not setting.enabled or fits or self._canvas.width() < MIN_CANVAS:
            self._dismissed = False if (fits or not setting.enabled) else self._dismissed
            self._last_area = 0.0
            self._hide()
            return
        w, h = self._canvas.picture_size()
        area = w * h
        bigger = area > self._last_area + 1.0
        self._last_area = area
        if self._dismissed:
            if not bigger:
                self._hide()
                return
            self._dismissed = False           # an enlargement step: it is shown again
        if not self._on:
            self._start()
        elif bigger:
            self._clock.restart()             # shown already: the animation plays again for the bigger picture
            self._timer.setInterval(FRAME_MS)
        self._relayout()

    def _start(self):
        self._on = True
        self._clock.restart()
        self._opacity = 0.0
        self._timer.setInterval(FRAME_MS)
        self._relayout()
        self.raise_()
        self.close_button.raise_()
        self.show()
        self.close_button.show()

    def _hide(self):
        self._on = False
        self.hide()
        self.close_button.hide()

    def _dismiss(self):
        """The X: closes this showing only."""
        self._dismissed = True
        self._hide()
        self._canvas.setFocus()               # the keyboard stays with the picture

    def _setting_changed(self, on: bool):
        self._dismissed = False
        self._last_area = 0.0
        if on:
            self.sync()
        else:
            self._hide()

    def _retranslate(self):
        self.close_button.retranslate()
        if self._on:
            self._relayout()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self._canvas and event.type() == QEvent.Type.Resize and self._on:
            self._relayout()
        return False

    # --- the animation -----------------------------------------------------------------------

    def _tick(self):
        self.sync()
        if not self._on:
            return
        t = self._clock.elapsed()
        fade_in = min(1.0, t / FADE_IN_MS)
        rest = 1.0 if t < ANIMATE_MS else 1.0 - (1.0 - REST_OPACITY) * min(1.0, (t - ANIMATE_MS) / SETTLE_MS)
        new = fade_in * rest
        if t >= ANIMATE_MS + SETTLE_MS and self._timer.interval() != IDLE_MS:
            self._timer.setInterval(IDLE_MS)  # standing still: no more frames, only the watching
        if new != self._opacity or t < ANIMATE_MS + SETTLE_MS:
            self._opacity = new
            self.close_button.set_opacity(new)
            self.update()

    def _font(self) -> QFont:
        f = QFont(self.font())
        f.setPointSizeF(max(8.0, f.pointSizeF() * 0.9) if f.pointSizeF() > 0 else 9.0)
        return f

    def _text_height(self, width: int) -> float:
        fm = QFontMetrics(self._font())
        return float(fm.boundingRect(0, 0, width, 1000, int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignHCenter), tr("scrollhint.text")).height())

    def nav_room(self) -> int:
        """How far above the bottom edge it stays: the phone's navigation bar (about 6.5 % of the picture's height) plus a small gap."""
        _w, h = self._canvas.picture_size()
        return round(px(BOTTOM_GAP) + max(px(20), min(px(110), NAV_SHARE * h)))

    def _relayout(self):
        """Size and place it at the bottom middle of the picture area, above the navigation buttons (the words may be long: they wrap)."""
        cw, ch = self._canvas.width(), self._canvas.height()
        width = max(px(190), min(px(MAX_WIDTH), cw - 2 * px(SIDE_GAP)))
        height = int(px(PAD) * 2 + px(34) + px(6) + self._text_height(width - 2 * px(PAD)))
        self.setFixedSize(width, height)
        x, y = max(0, (cw - width) // 2), max(0, ch - height - self.nav_room())
        self.move(x, y)
        self.close_button.move(x + width - self.close_button.width() - px(6), y + px(6))
        self.update()

    # --- painting ----------------------------------------------------------------------------

    def paintEvent(self, _event):
        if self._opacity <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(self._opacity)
        w, h = float(self.width()), float(self.height())
        p.setPen(Qt.PenStyle.NoPen)
        if looks.mechanical:                              # a square plate of the theme's darkest metal over the picture, lit from the top left
            plate = QColor(icons.metal()["sh"])
            plate.setAlpha(225)
            p.fillRect(QRect(0, 0, int(w), int(h)), plate)
            icons.bevel(p, QRect(0, 0, int(w), int(h)), outline=True, depth=1)
        else:
            p.setBrush(PANEL)
            p.drawRoundedRect(QRectF(0, 0, w, h), px(12), px(12))

        t = self._clock.elapsed()
        moving = t < ANIMATE_MS
        phase = (t % PERIOD_MS) / PERIOD_MS if moving else 0.0            # 0..1 round; still after two rounds
        down = moving and 0.12 <= phase <= 0.62                           # the key is held down for this part of the round
        wheel = (phase * 2 if phase < 0.5 else (1 - phase) * 2) if moving else 0.0
        going_down = (phase < 0.5) if moving else None

        icons_h = px(34)
        top = px(PAD)
        cy = top + icons_h / 2
        key_w, key_h, plus_w, mouse_w, arrow_w = px(66), px(26), px(16), px(22), px(12)
        total = key_w + px(8) + plus_w + px(8) + mouse_w + px(8) + arrow_w
        x = (w - total) / 2
        self._paint_key(p, QRectF(x, cy - key_h / 2, key_w, key_h), down)
        x += key_w + px(8)
        self._paint_plus(p, QRectF(x, cy - px(8), plus_w, px(16)))
        x += plus_w + px(8)
        self._paint_mouse(p, QRectF(x, cy - px(16), mouse_w, px(32)), wheel)
        x += mouse_w + px(8)
        self._paint_arrows(p, QRectF(x, cy - px(14), arrow_w, px(28)), going_down)

        p.setPen(LINE)
        p.setFont(self._font())
        text_top = top + icons_h + px(6)
        p.drawText(QRectF(px(PAD), text_top, w - 2 * px(PAD), h - text_top - px(PAD)),
                   int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop), tr("scrollhint.text"))

    def _paint_key(self, p: QPainter, r: QRectF, down: bool):
        """The Space bar: a long key cap that goes down a little when it is pressed."""
        if down:
            r = r.translated(0, px(2))
        p.setPen(QPen(LINE, 1.4))
        p.setBrush(FILL_DOWN if down else FILL)
        p.drawRoundedRect(r, looks.radius(px(6)), looks.radius(px(6)))
        p.setPen(LINE)
        f = self._font()
        f.setBold(True)
        p.setFont(f)
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), tr("scrollhint.key"))

    def _paint_plus(self, p: QPainter, r: QRectF):
        c = r.center()
        side = px(12)
        p.drawPixmap(round(c.x() - side / 2), round(c.y() - side / 2), icons.glyph_pixmap("plus", side, "on_plate", self.devicePixelRatioF()))        # the KEIS plus symbol (icon arm)

    def _paint_mouse(self, p: QPainter, r: QRectF, wheel: float):
        """A mouse seen from above; the wheel in the middle has a notch that runs up and down."""
        p.setPen(QPen(LINE, 1.4))
        p.setBrush(FILL)
        p.drawRoundedRect(r, r.width() / 2, r.width() / 2)
        p.drawLine(QPointF(r.left() + 1, r.top() + r.height() * 0.42), QPointF(r.right() - 1, r.top() + r.height() * 0.42))
        p.drawLine(QPointF(r.center().x(), r.top() + 1), QPointF(r.center().x(), r.top() + r.height() * 0.2))
        slot = QRectF(r.center().x() - px(3), r.top() + r.height() * 0.1, px(6), r.height() * 0.28)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(slot, px(3), px(3))
        notch_h = px(5)
        y = slot.top() + (slot.height() - notch_h) * wheel
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(LINE)
        p.drawRoundedRect(QRectF(slot.left() + 1, y, slot.width() - 2, notch_h), px(2), px(2))

    def _paint_arrows(self, p: QPainter, r: QRectF, going_down: bool | None):
        """Up and down arrows beside the mouse; the one the wheel is moving towards is the bright one (both quiet when it stands still)."""
        side = px(12)
        for up in (True, False):
            lit = going_down is not None and (not up) == going_down
            c = r.center().x()
            y = r.top() + px(5) if up else r.bottom() - px(5)
            p.setOpacity(1.0 if lit else 0.35)                                   # the one the wheel moves towards is the bright one
            p.drawPixmap(round(c - side / 2), round(y - side / 2), icons.glyph_pixmap("chevron_up" if up else "chevron_down", side, "on_plate", self.devicePixelRatioF()))
        p.setOpacity(1.0)
