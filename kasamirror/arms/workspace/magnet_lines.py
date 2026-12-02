# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The turquoise lines of linked windows (MANYETIK-PENCERE-DUZELTME-01): along every edge two windows are linked on, ONLY along the part they really share, a line of 2 logical
pixels in KASA turquoise. It sits centred on the seam (one pixel on each window's own edge), so there is no gap between the windows, the phone's picture is not narrowed and nothing is
moved; the line is a window of its own that is transparent for the mouse, so the picture, the touch area, the window controls and the resize edges stay exactly as they are.
Horizontal, vertical and mixed links look the same; windows of different sizes get a line exactly as long as the shared piece. The line follows every change of the manager and is
gone the moment its link is. Where the pair is two windows on screen is magnet_geometry.contact (the same rule that linked them)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QRect, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from . import magnet_geometry as geo

THICKNESS = 2                                   # logical pixels
TURQUOISE_DARK = QColor(38, 205, 214)           # on the dark titanium look: bright
TURQUOISE_LIGHT = QColor(0, 148, 163)           # on the light look: deeper, so it stays clear against the light window colour


def line_color(dark: bool) -> QColor:
    return TURQUOISE_DARK if dark else TURQUOISE_LIGHT


def line_rect(side: str, ra: tuple, rb: tuple, scale: float):
    """The physical rectangle (left, top, width, height) of the line of a pair, or None when the two windows do not share an edge now."""
    c = geo.contact(ra, rb, scale)
    if c is None:
        return None
    side, start, end = c
    t = max(2, round(THICKNESS * scale))
    if side in ("right", "left"):
        x = ra[2] if side == "right" else ra[0]
        return (x - t // 2, start, t, end - start)
    y = ra[3] if side == "bottom" else ra[1]
    return (start, y - t // 2, end - start, t)


class LinkLine(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.color = TURQUOISE_DARK

    def paintEvent(self, _event):                                    # noqa: N802 (Qt name)
        p = QPainter(self)
        p.fillRect(self.rect(), self.color)
        p.end()


class MagnetLines(QObject):
    """One line per link. They are shown while the program is the active one (like the windows' own frames they belong to), and follow every change of the manager."""

    def __init__(self, manager):
        super().__init__(manager)
        self._manager = manager
        self._lines: dict = {}                                       # frozenset of the two keys -> LinkLine
        manager.changed.connect(self.refresh)
        QApplication.instance().applicationStateChanged.connect(lambda _s: self.refresh())

    def lines(self) -> list:
        return list(self._lines.values())

    @staticmethod
    def _dark() -> bool:
        return QApplication.palette().color(QApplication.palette().ColorRole.Window).lightness() < 128

    def refresh(self) -> None:
        active = QApplication.applicationState() == Qt.ApplicationState.ApplicationActive
        wanted = {}
        if active:
            for a, b, side, ra, rb, scale in self._manager.pairs():
                r = line_rect(side, ra, rb, scale)
                if r is not None:
                    wanted[frozenset((self._manager.key(a), self._manager.key(b)))] = (a, r)
        for k in [k for k in self._lines if k not in wanted]:
            self._lines.pop(k).close()
        for k, (a, r) in wanted.items():
            ln = self._lines.get(k) or self._lines.setdefault(k, LinkLine())
            ln.color = line_color(self._dark())
            dpr = a.devicePixelRatioF()
            ln.setGeometry(QRect(round(r[0] / dpr), round(r[1] / dpr), max(1, round(r[2] / dpr)), max(1, round(r[3] / dpr))))
            if not ln.isVisible():
                ln.show()
            ln.update()
