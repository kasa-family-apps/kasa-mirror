# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The KEIS surface for everything that is not a key (Retro Titanium 98): the raised and the sunken bevel and the brushed face, made from the same metal as the keys (tones.py).
Used by the themes that draw everything themselves (Retro Titanium 98). One light for all of it: it comes from the top left. Raised = lit top and left edge, shadowed bottom and right edge; sunken = the other way round. Corners are square.
Screens reach these through ports.icons (metal, bevel, brushed); none of them writes a metal colour of its own."""
from __future__ import annotations

import random
from functools import lru_cache

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QBrush, QColor, QGradient, QImage, QLinearGradient, QPainter, QPen

from ...host import picture_cache
from .tones import KEY_PALETTE, theme_of_app

TILE = 192                     # the side of the brushed tile
LIGHT = (255, 246, 214)        # the lamp: warm white
SHADE = (46, 30, 4)            # its shadow: deep brown, never grey
SHEET_W, SHEET_H = 1100, 760   # the sheet a window is cut from
GRAIN_STRENGTH = 4             # how far a stroke is from the face (0..255): a texture to see, never one that costs the letters their contrast
RECIPE = 1                     # the version of the two drawings below (_grain, _sheet_image): raise it whenever one changes, the kept pictures are then drawn anew


def metal(theme: str | None = None) -> dict:
    """A copy of the metal of a look ("light" / "dark"; the look in force when none is named)."""
    return dict(KEY_PALETTE[theme or theme_of_app()])


def bevel(painter: QPainter, rect: QRect, sunken: bool = False, face=None, outline: bool = False, depth: int = 2, theme: str | None = None) -> QRect:
    """Draws a square bevel into `rect` (logical pixels) and gives back the rectangle inside it. `face`: a colour or brush that fills the inside; `outline`: the dark one pixel
    line around a key-like thing; `depth`: 2 = lit/shadow edge and inner edge, 1 = the lit/shadow edge alone (panels, fields in a list)."""
    c = KEY_PALETTE[theme or theme_of_app()]
    r = QRect(rect)
    if outline:
        _frame(painter, r, c["out"], c["out"])
        r.adjust(1, 1, -1, -1)
    edges = [(c["hi"], c["sh"]), (c["hi2"], c["sh2"])][:depth]
    for lit, shade in edges:
        top_left, bottom_right = (shade, lit) if sunken else (lit, shade)
        _frame(painter, r, top_left, bottom_right)
        r.adjust(1, 1, -1, -1)
    if face is not None:
        painter.fillRect(r, QColor(face) if isinstance(face, str) else face)
        shine(painter, r, sunken)
    return r


BIG = 24000                    # a face larger than this many square pixels takes the light more quietly


def shine(painter: QPainter, r: QRect, sunken: bool = False, strength: float = 1.0) -> None:
    """The light on a face, always from the top left and always still. Raised: a bright upper left that falls through a soft reflection into shade at the lower right, with a fine glint
    under the top edge. Sunken: the shadow the rim throws along the top and the left, and a little light caught at the bottom. Matt on purpose: no gloss band, no glass."""
    if r.width() < 4 or r.height() < 4:
        return
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    if sunken:
        deep_y, deep_x = min(6, r.height() // 2), min(5, r.width() // 2)
        for band, start, end, alpha in ((QRect(r.left(), r.top(), r.width(), deep_y), QPointF(0, r.top()), QPointF(0, r.top() + deep_y), 78),
                                        (QRect(r.left(), r.top(), deep_x, r.height()), QPointF(r.left(), 0), QPointF(r.left() + deep_x, 0), 52)):
            g = QLinearGradient(start, end)
            g.setColorAt(0.0, QColor(*SHADE, alpha))
            g.setColorAt(1.0, QColor(*SHADE, 0))
            painter.fillRect(band, QBrush(g))
        painter.fillRect(r.left() + 1, r.bottom(), r.width() - 1, 1, QColor(*LIGHT, 70))
    else:
        k = (0.5 if r.width() * r.height() > BIG else 1.0) * strength
        # a diagonal run of light whatever the shape: the gradient's end is turned so that its bands lie from the lower left to the upper right
        w, h = float(r.width()), float(r.height())
        t = 2.0 * w * h / (w * w + h * h)
        g = QLinearGradient(QPointF(r.left(), r.top()), QPointF(r.left() + t * h, r.top() + t * w))
        for at, colour, alpha in ((0.0, LIGHT, 105), (0.30, LIGHT, 28), (0.46, LIGHT, 58), (0.60, LIGHT, 0), (0.80, SHADE, 22), (1.0, SHADE, 66)):
            g.setColorAt(at, QColor(*colour, round(alpha * k)))
        painter.fillRect(r, QBrush(g))
        painter.fillRect(r.left(), r.top(), r.width() - 1, 1, QColor(*LIGHT, round(80 * k)))
    painter.restore()


@lru_cache(maxsize=8)
def _sheet_image(rgb: int) -> QImage:
    """A large sheet of the brushed metal with the broad, quiet reflections a lamp at the upper left leaves on it. It repeats without a seam."""
    return picture_cache.kept(f"metal-sheet-{rgb:08x}", RECIPE, SHEET_W, SHEET_H, lambda: _draw_sheet(rgb))


def _draw_sheet(rgb: int) -> QImage:
    img = QImage(SHEET_W, SHEET_H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.fillRect(img.rect(), QBrush(_grain(rgb)))
    nx, ny = 1.0 / SHEET_W, 1.0 / SHEET_H
    end = QPointF(nx / (nx * nx + ny * ny), ny / (nx * nx + ny * ny))            # one period of the gradient = one tile across and one tile down
    g = QLinearGradient(QPointF(0, 0), end)
    g.setSpread(QGradient.Spread.RepeatSpread)
    for at, colour, alpha in ((0.00, LIGHT, 10), (0.14, LIGHT, 62), (0.24, LIGHT, 20), (0.31, LIGHT, 38), (0.46, LIGHT, 0), (0.66, SHADE, 30), (0.80, SHADE, 12), (0.90, SHADE, 24), (1.00, LIGHT, 10)):
        g.setColorAt(at, QColor(*colour, alpha))
    p.fillRect(img.rect(), QBrush(g))
    p.end()
    return img


def sheet_metal(color: QColor) -> QBrush:
    """The face of a whole window in `color`: brushed, with its reflections. Keeps `color` as the brush's colour."""
    brush = QBrush(color)
    brush.setTextureImage(_sheet_image(color.rgb()))
    return brush


def round_bevel(painter: QPainter, rect: QRect, face, dot=None, theme: str | None = None) -> None:
    """The pressed-in circle of a radio button: shadow on the upper left half, light on the lower right, an optional dot in the middle."""
    c = KEY_PALETTE[theme or theme_of_app()]
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(face)
    painter.drawEllipse(rect)
    painter.setPen(QPen(QColor(c["sh"] if (theme or theme_of_app()) != "dark" else c["gl"]), 2))
    painter.drawArc(rect, 45 * 16, 180 * 16)
    painter.setPen(QPen(QColor(c["hi"] if (theme or theme_of_app()) != "dark" else c["hi2"]), 2))
    painter.drawArc(rect, 225 * 16, 180 * 16)
    if dot is not None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot)
        d = rect.width() // 4 + 1
        painter.drawEllipse(rect.adjusted(d, d, -d, -d))
    painter.restore()


def _frame(p: QPainter, r: QRect, top_left: str, bottom_right: str) -> None:
    if r.width() < 2 or r.height() < 2:
        return
    p.fillRect(r.left(), r.top(), r.width() - 1, 1, QColor(top_left))
    p.fillRect(r.left(), r.top() + 1, 1, r.height() - 2, QColor(top_left))
    p.fillRect(r.left(), r.bottom(), r.width(), 1, QColor(bottom_right))
    p.fillRect(r.right(), r.top(), 1, r.height() - 1, QColor(bottom_right))


@lru_cache(maxsize=32)
def _grain(rgb: int) -> QImage:
    """A tile of brushed metal in the colour `rgb`: short strokes of many lengths, each only a shade lighter or darker, over a very fine speckle, so that no row stands out as a
    line. The same tile every time (a fixed seed); it repeats without a seam."""
    return picture_cache.kept(f"metal-tile-{rgb:08x}", RECIPE, TILE, TILE, lambda: _draw_grain(rgb))


def _draw_grain(rgb: int) -> QImage:
    base = QColor.fromRgb(rgb)
    shades = [QColor(*(max(0, min(255, v + d)) for v in (base.red(), base.green(), base.blue()))).rgb() for d in range(-GRAIN_STRENGTH * 2, GRAIN_STRENGTH * 2 + 1)]
    mid = GRAIN_STRENGTH * 2
    rnd = random.Random(98)
    img = QImage(TILE, TILE, QImage.Format.Format_RGB32)
    for y in range(TILE):
        x, start = 0, rnd.randrange(TILE)
        while x < TILE:
            run = min(TILE - x, rnd.randint(6, 46))
            stroke = rnd.randint(-GRAIN_STRENGTH, GRAIN_STRENGTH)
            for i in range(run):
                img.setPixel((start + x + i) % TILE, y, shades[mid + stroke + rnd.randint(-2, 2)])
            x += run
    return img


def brushed(color: QColor) -> QBrush:
    """The brushed face in `color`: fine horizontal strokes. The brush also keeps `color` as its colour, so code that asks a palette for the colour gets the face's own."""
    brush = QBrush(color)
    brush.setTextureImage(_grain(color.rgb()))
    return brush


def clear_cache() -> None:
    _grain.cache_clear()
    _sheet_image.cache_clear()
