# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA's own walnut, made by the program itself (no picture file, no library): a dark ground with flowing growth bands that bulge into flame figure here and there, finer veins,
broken hair grain, thousands of short pores, and a quiet satin reflection from a lamp at the upper left. The sheet repeats without a seam in both directions and is the same every
time (a fixed seed). It is drawn once and kept, also for the next start (host/picture_cache.py): raise RECIPE whenever the drawing changes."""
from __future__ import annotations

import math
import random
from functools import lru_cache

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QGradient, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from ...host import picture_cache

WIDTH, HEIGHT = 1100, 820
RECIPE = 1                                          # the version of the drawing below
STEP = 14                                           # horizontal distance between the points of a grain line
TAU = 2.0 * math.pi
DARK, BLACK, WARM, AMBER = (24, 11, 4), (10, 4, 1), (112, 68, 36), (156, 103, 56)
_FIGURES = ((260.0, 190.0, 120.0, 82.0, 74.0), (820.0, 540.0, 160.0, 108.0, -88.0), (630.0, 80.0, 80.0, 46.0, 40.0), (130.0, 660.0, 95.0, 58.0, -46.0))      # (x, y, reach along, reach across, push): the flame figure


def _wrapped(d: float, size: float) -> float:
    return (d + size / 2.0) % size - size / 2.0


def _flow(x: float, y0: float) -> float:
    """How far the grain line that starts at height `y0` has wandered at `x`. Neighbouring lines wander alike (so the grain flows); whole waves per sheet, so it joins itself."""
    u, v = x / WIDTH, y0 / HEIGHT
    off = (19.0 * math.sin(TAU * (u + 0.31 * math.sin(TAU * v))) + 8.5 * math.sin(TAU * (2 * u + v + 0.17 * math.sin(TAU * 3 * v)))
           + 3.2 * math.sin(TAU * (5 * u - 2 * v)) + 1.1 * math.sin(TAU * (13 * u + 7 * v)))
    for fx, fy, along, across, push in _FIGURES:
        dy = _wrapped(y0 - fy, HEIGHT)
        if abs(dy) < across * 2.4:
            dx = _wrapped(x - fx, WIDTH)
            off += push * math.exp(-(dx / along) ** 2 - (dy / across) ** 2) * (1.0 if dy < 0 else 0.55)
    return off


def _line(p: QPainter, y0: float, color: tuple, alpha: int, width: float, start: float = 0.0, length: float = WIDTH):
    path = QPainterPath()
    x, end = start, start + length
    path.moveTo(x, y0 + _flow(x, y0))
    while x < end:
        x = min(end, x + STEP)
        path.lineTo(x, y0 + _flow(x, y0))
    pen = QPen(QColor(*color, alpha), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    top, bottom = y0 - 110, y0 + 110
    shifts_y = [0] + ([HEIGHT] if top < 0 else []) + ([-HEIGHT] if bottom > HEIGHT else [])
    shifts_x = [0] + ([-WIDTH] if end > WIDTH else [])
    for dx in shifts_x:
        for dy in shifts_y:
            p.drawPath(path.translated(dx, dy))


@lru_cache(maxsize=1)
def grain() -> QImage:
    """The wood without the light on it."""
    return picture_cache.kept("walnut-grain", RECIPE, WIDTH, HEIGHT, _draw_grain)


def _draw_grain() -> QImage:
    rnd = random.Random(1998)
    img = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
    img.fill(QColor(54, 31, 18))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for _ in range(46):                                        # colour clouds drawn out along the grain: the uneven depth that sets real walnut apart from a striped paper
        cx, cy = rnd.uniform(0, WIDTH), rnd.uniform(0, HEIGHT)
        rx, ry = rnd.uniform(110, 340), rnd.uniform(18, 70)
        colour = BLACK if rnd.random() < 0.55 else (WARM if rnd.random() < 0.7 else AMBER)
        strength = rnd.randint(34, 78)
        for dx in (-WIDTH, 0, WIDTH):
            for dy in (-HEIGHT, 0, HEIGHT):
                if not (-rx < cx + dx < WIDTH + rx and -ry < cy + dy < HEIGHT + ry):          # a copy that does not reach the sheet is not painted
                    continue
                p.save()
                p.translate(cx + dx, cy + dy)
                p.scale(rx, ry)
                g = QRadialGradient(QPointF(0, 0), 1.0)
                g.setColorAt(0.0, QColor(*colour, strength))
                g.setColorAt(0.55, QColor(*colour, strength // 2))
                g.setColorAt(1.0, QColor(*colour, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
                p.restore()
    y = 0.0
    while y < HEIGHT:                                           # growth bands: soft, broad, dark and warm by turns, each built of two strokes so that its edge fades
        gap = rnd.choice((rnd.uniform(7.0, 16.0), rnd.uniform(18.0, 30.0), rnd.uniform(34.0, 56.0)))            # rings are never evenly spaced
        dark = rnd.random() < 0.62
        colour = DARK if dark else WARM
        wide = rnd.uniform(7.0, 22.0)
        _line(p, y, colour, rnd.randint(30, 66), wide)
        _line(p, y + rnd.uniform(-2, 2), colour, rnd.randint(36, 84), wide * 0.34)
        if dark and rnd.random() < 0.55:                        # the sharp late-wood edge of a ring, with a warm lip beside it
            _line(p, y + wide * 0.34, BLACK, rnd.randint(80, 150), rnd.uniform(0.8, 1.9))
            _line(p, y + wide * 0.34 + 2.4, AMBER, rnd.randint(26, 52), rnd.uniform(0.9, 2.2))
        y += gap
    for _ in range(430):                                        # broken hair grain
        _line(p, rnd.uniform(0, HEIGHT), DARK if rnd.random() < 0.7 else AMBER, rnd.randint(18, 58), rnd.uniform(0.5, 1.1), rnd.uniform(0, WIDTH), rnd.uniform(50, 420))
    for _ in range(5200):                                       # pores: short dark flecks lying along the grain
        x, y0 = rnd.uniform(0, WIDTH - 12), rnd.uniform(0, HEIGHT)
        length = rnd.uniform(1.5, 8.0)
        a, b = y0 + _flow(x, y0), y0 + _flow(x + length, y0)
        shift = HEIGHT if a < 0 else (-HEIGHT if a >= HEIGHT else 0)
        p.setPen(QPen(QColor(*BLACK, rnd.randint(55, 125)), rnd.uniform(0.6, 1.2)))
        p.drawLine(QPointF(x, a + shift), QPointF(x + length, b + shift))
    p.end()
    return img


@lru_cache(maxsize=4)
def sheet(lift: int = 0) -> QImage:
    """The satin-finished wood. `lift` > 0 a board raised towards the light (a card), < 0 one that lies deeper (a tab at rest)."""
    img = grain().copy()
    p = QPainter(img)
    if lift:
        p.fillRect(img.rect(), QColor(255, 196, 128, lift) if lift > 0 else QColor(8, 3, 0, -lift))
    nx, ny = 1.0 / WIDTH, 1.0 / HEIGHT
    end = QPointF(nx / (nx * nx + ny * ny), ny / (nx * nx + ny * ny))            # one period of the reflection = one sheet across and one down
    g = QLinearGradient(QPointF(0, 0), end)
    g.setSpread(QGradient.Spread.RepeatSpread)
    for at, colour, alpha in ((0.00, (255, 214, 160), 6), (0.13, (255, 214, 160), 30), (0.20, (255, 214, 160), 12), (0.27, (255, 224, 180), 21), (0.42, (255, 214, 160), 0),
                              (0.66, (6, 2, 0), 54), (0.82, (6, 2, 0), 22), (0.92, (6, 2, 0), 40), (1.00, (255, 214, 160), 8)):
        g.setColorAt(at, QColor(*colour, alpha))
    p.fillRect(img.rect(), QBrush(g))
    p.end()
    return img


def face(color: str, lift: int = 0) -> QBrush:
    """A brush of the wood that keeps `color` as its colour (for code that asks a palette what colour the window is)."""
    brush = QBrush(QColor(color))
    brush.setTextureImage(sheet(lift))
    return brush
