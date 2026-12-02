# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""DEVELOPER TOOL ONLY (never packaged): the numpy reference of how the engraved logo is made. tools/make_engraved.py uses it to
write kasamirror/assets/engraved-dark.png and engraved-light.png (so the program itself needs no numpy), and tools/engravetest.py
checks that the shipped pictures are exactly what this code makes.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter

from kasamirror.host.resources import asset

PAD = 24                                      # transparent border added around the picture so edges are not cut off
NAME = "KASA Mirror"                           # written under the logo
NAME_WIDTH = 0.80                             # the name is this share of the logo's width
NAME_GAP = 44                                 # space between the logo and the name (pixels of the 1244 px logo)
RETRO_DEPTH = 7                               # bevel width in pixels of the 1244 px logo
RETRO_DARK = {True: 0.85, False: 0.50}        # the dark (shadow) bevel edge on a dark / a light page
RETRO_LIGHT = {True: 0.42, False: 1.0}        # the white (highlight) edge


def _name_mask(width: int) -> np.ndarray:
    """The name as solid, bold letters (0..1), `width` pixels wide, set in the interface font."""
    font = QFont()
    font.setFamilies(["Segoe UI", "Arial", "Helvetica"])
    font.setBold(True)
    font.setPixelSize(200)
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 104)
    advance = QFontMetricsF(font).horizontalAdvance(NAME)
    font.setPixelSize(max(8, int(200 * width / advance)))
    metrics = QFontMetricsF(font)
    height = int(metrics.height()) + 8
    image = QImage(width + 16, height, QImage.Format.Format_Grayscale8)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.setFont(font)
    painter.setPen(QColor(255, 255, 255))
    painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, NAME)
    painter.end()
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(height, image.bytesPerLine())[:, : width + 16]
    letters = rows.astype(np.float32) / 255.0
    ys, xs = np.where(letters > 0.5)                                       # trim to the letters
    return letters[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]


@lru_cache(maxsize=1)
def _mask() -> np.ndarray:
    """Logo strokes and the name under it, as 0..1 (opacity), with PAD transparent pixels around."""
    image = QImage(str(asset("logo-retro.webp"))).convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = image.width(), image.height()
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(h, image.bytesPerLine())[:, : w * 4]
    alpha = rows.reshape(h, w, 4)[..., 3].astype(np.float32) / 255.0
    drawn = np.where((alpha > 0.5).any(axis=1))[0]                        # the empty rows above and below the drawing are left out,
    alpha = alpha[drawn[0]: drawn[-1] + 1]                                # so the name stands NAME_GAP under the logo itself
    h = alpha.shape[0]
    name = _name_mask(int(w * NAME_WIDTH))
    canvas = np.zeros((h + NAME_GAP + name.shape[0], w), np.float32)
    canvas[:h] = alpha
    x0 = (w - name.shape[1]) // 2
    canvas[h + NAME_GAP: h + NAME_GAP + name.shape[0], x0: x0 + name.shape[1]] = name
    return np.pad(canvas, PAD)


def _shift(a: np.ndarray, dx: int, dy: int) -> np.ndarray:
    return np.roll(np.roll(a, dy, axis=0), dx, axis=1)


@lru_cache(maxsize=2)
def engraved(dark: bool) -> QImage:
    """The logo as a transparent picture (its own proportions plus the padding), ready to draw over the page."""
    shape = _mask() > 0.5
    down, right = _shift(shape, 0, RETRO_DEPTH), _shift(shape, RETRO_DEPTH, 0)
    shadow = (shape & ~(down & right)).astype(np.float32) * RETRO_DARK[dark]    # inside, where the neighbour above or left is empty
    lip = ((down | right) & ~shape).astype(np.float32) * RETRO_LIGHT[dark]      # outside, below or to the right
    # black shadow edge and white lip never overlap: premultiplied colour is simply the lip's white
    h, w = shape.shape
    out = np.empty((h, w, 4), np.uint8)
    grey = np.clip(lip * 255 + 0.5, 0, 255)                     # premultiplied: white at the lip's opacity, black elsewhere
    out[..., 0] = out[..., 1] = out[..., 2] = grey
    out[..., 3] = np.clip((shadow + lip) * 255 + 0.5, 0, 255)
    return QImage(out.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
