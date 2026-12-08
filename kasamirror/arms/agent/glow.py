# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The neon border: while an agent works in the program, every window it has used wears a glowing border in the theme's accent colour, so the person always sees which
windows an agent is using. The border is a separate frameless window that lets every click through, never takes the focus and is never drawn while the window is minimized.
It stays for the whole of the agent's work, the waits between two commands included, and fades when that work ends: the agent says so (agent.done), or its lasting connection
closes. No length of silence ends it.
Around an ordinary window the border lies outside it, directly behind. A maximized or full-screen window has no outside on the screen: there the same border lies along the inner
edge, directly in front."""
from __future__ import annotations

import ctypes
import math
import time

import shiboken6
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QWidget

from ...ports import icons

_SetWindowPos = ctypes.windll.user32.SetWindowPos
_SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
_GetWindow = ctypes.windll.user32.GetWindow
_GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_GetWindow.restype = ctypes.c_void_p
ABOVE = 3                                       # GW_HWNDPREV: the window directly above
_GetWindowLong = ctypes.windll.user32.GetWindowLongW
_GetWindowLong.argtypes = [ctypes.c_void_p, ctypes.c_int]
NO_MOVE_SIZE_ACTIVATE = 0x0002 | 0x0001 | 0x0010
MARGIN = 26


def _topmost(hwnd) -> bool:
    return bool(_GetWindowLong(hwnd, -20) & 0x00000008)       # WS_EX_TOPMOST
FADE = 0.6


def ground() -> QColor:
    return QApplication.palette().color(QPalette.ColorRole.Window)


def light_ground() -> bool:
    """True when the program's windows are light: light on light does not show, so the border is deeper there."""
    return ground().lightness() > 150


def _lum(c: QColor) -> float:
    def f(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c.redF()) + 0.7152 * f(c.greenF()) + 0.0722 * f(c.blueF())


def _contrast(a: QColor, b: QColor) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def neon(accent: QColor) -> QColor:
    """The accent as light: same hue, strongly coloured, bright on a dark ground. On a light ground it is made deeper step by step until it clearly stands out from that ground
    (a brass or light window would swallow a pale tube)."""
    h, s, v, _ = accent.getHsvF()
    h = max(h, 0.0)
    if not light_ground():
        return QColor.fromHsvF(h, min(1.0, max(s, 0.55) + 0.1), 1.0)
    g = ground()
    value = 0.82
    while value > 0.2:
        c = QColor.fromHsvF(h, 1.0, value)
        if _contrast(c, g) >= 3.2:
            return c
        value -= 0.04
    return QColor.fromHsvF(h, 1.0, 0.2)


class Border(QWidget):
    def __init__(self, target: QWidget):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setProperty("kasa_agent_overlay", True)
        self.target = target
        self.owners: set = set()                              # the agents that have used this window
        self.alpha = 0.0
        self.inside = False                                   # drawn along the inner edge (a window that fills its screen)
        self._cache: tuple | None = None

    def paint_image(self, size, color: QColor) -> QImage:
        key = (size.width(), size.height(), color.rgb(), light_ground(), self.inside)
        if self._cache and self._cache[0] == key:
            return self._cache[1]
        img = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        light = light_ground()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver if light else QPainter.CompositionMode.CompositionMode_Plus)
        pad, out = (0, -1) if self.inside else (MARGIN, 1)       # where the window's edge is in the picture, and which way the light falls from it
        box = QRectF(pad, pad, size.width() - 2 * pad, size.height() - 2 * pad)
        for i in range(MARGIN, 0, -1):                      # the halo: each ring a little further out and fainter (exponential falloff)
            falloff = 2.71828 ** (-(MARGIN - i) / 6.5)
            c = QColor(color)
            c.setAlphaF(min(1.0, (0.6 if light else 0.16) * falloff))
            p.setPen(QPen(c, 2.0))
            d = out * (MARGIN - i)
            p.drawRoundedRect(box.adjusted(-d, -d, d, d), 4 + (MARGIN - i), 4 + (MARGIN - i))
        core = QColor(color)
        core.setAlphaF(0.95)
        edge = box.adjusted(-1.4 * out, -1.4 * out, 1.4 * out, 1.4 * out)      # the bright line lies just outside the window (just inside it on one that fills its screen)
        p.setPen(QPen(core, 2.4))
        p.drawRoundedRect(edge, 4, 4)
        if not light:                                                          # the near-white heart of a neon tube (only where it can be seen)
            p.setPen(QPen(QColor(255, 255, 255, 215), 1.0))
            p.drawRoundedRect(edge, 4, 4)
        p.end()
        self._cache = (key, img)
        return img

    def paintEvent(self, _e):                                # noqa: N802
        p = QPainter(self)
        p.setOpacity(self.alpha)
        p.drawImage(0, 0, self.paint_image(self.size(), neon(icons.tone_color("accent"))))


class Glow:
    """The borders of every window the agents at work have used. Each agent (`owner`) has one end of its work; a border lasts as long as one of its agents does."""
    def __init__(self):
        self._borders: dict[int, Border] = {}
        self._ends: dict[object, float] = {}                  # agent -> when its work is over unless another command comes
        self._timer = QTimer()
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

    def alive(self, owner) -> None:
        """A command of this agent: it is at work, in every window it has used."""
        self._ends[owner] = math.inf

    def done(self, owner) -> None:
        """This agent's work is over: what only it used fades now."""
        if owner in self._ends:
            self._ends[owner] = time.monotonic() + FADE

    def lit(self, owner) -> bool:
        return any(owner in b.owners for b in self._borders.values())

    def touch(self, window: QWidget, owner) -> None:
        b = self._borders.get(id(window))
        if b is None:
            b = self._borders[id(window)] = Border(window)
        b.owners.add(owner)
        self.alive(owner)
        if not self._timer.isActive():
            self._timer.start()
        self._place(b)

    def _place(self, b: Border) -> None:
        t = b.target
        shown = t.isVisible() and not t.isMinimized()
        if not shown:
            b.hide()
            return
        full = t.isFullScreen()
        inside = full or t.isMaximized()
        if inside != b.inside:
            b.inside = inside
            b.update()
        if inside:            # the area the window fills: the screen, or its work area (Qt's frame of such a window is a few pixels off, so it is not used)
            b.setGeometry(t.screen().geometry() if full else t.screen().availableGeometry())
        else:
            g = t.frameGeometry()
            b.setGeometry(g.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN))
        if not b.isVisible():
            b.alpha = b.alpha or 1.0
            b.show()
        mine, its = int(b.winId()), int(t.winId())
        if inside:                                            # directly IN FRONT of its own window, still behind whatever is in front of that window
            above = _GetWindow(its, ABOVE)
            if above != mine:
                after = above if above and (_topmost(its) or not _topmost(above)) else 0       # 0: the top of the window's own band
                _SetWindowPos(mine, after, 0, 0, 0, 0, NO_MOVE_SIZE_ACTIVATE)
        elif _GetWindow(mine, ABOVE) != its:
            _SetWindowPos(mine, its, 0, 0, 0, 0, NO_MOVE_SIZE_ACTIVATE)      # directly BEHIND its own window: every window in front of that window covers the border too

    def _tick(self) -> None:
        now = time.monotonic()
        for key, b in list(self._borders.items()):
            left = max((self._ends.get(o, 0.0) for o in b.owners), default=0.0) - now
            if left <= 0 or not shiboken6.isValid(b.target):      # the work is over, or the window itself is gone
                b.hide()
                del self._borders[key]                        # (the border belongs to Python: dropping it deletes it; a queued deleteLater on top would delete it twice)
                continue
            alpha = 1.0 if left > FADE else left / FADE
            changed, b.alpha = alpha != b.alpha, alpha
            self._place(b)
            if changed:
                b.update()
        if not self._borders:
            self._ends = {o: t for o, t in self._ends.items() if t > now}
            self._timer.stop()

    def clear(self) -> None:
        """At once (the program ends)."""
        for b in self._borders.values():
            b.hide()
        self._borders.clear()
        self._ends.clear()
        self._timer.stop()

    def info(self) -> list[dict]:
        """For tests: what is shown now."""
        return [{"visible": b.isVisible(), "rect": [b.x(), b.y(), b.width(), b.height()], "target": [b.target.frameGeometry().x(), b.target.frameGeometry().y(), b.target.frameGeometry().width(), b.target.frameGeometry().height()],
                 "alpha": round(b.alpha, 2), "inside": b.inside, "accent": neon(icons.tone_color("accent")).name()} for b in self._borders.values()]
