# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A KEIS symbol on its own, without a key: the same drawing as on a key (symbols.py: 24 x 24, sharp corners, square line ends) in one tone of the application palette, for menus,
buttons that already have a frame of their own, lists and information marks (an information mark has no key face on purpose: it is plainly not something to click)."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .symbols import FILLED, SYMBOLS
from .tones import tone_color


@lru_cache(maxsize=256)
def _pixmap(n: int, dpr: float, symbol: str, rgb: str) -> QPixmap:
    if symbol in FILLED:                                       # a solid mark (the GitHub mark): filled in the tone, on its own grid
        grid, path = FILLED[symbol]
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {grid} {grid}" width="{n}" height="{n}"><path fill="{rgb}" d="{path}"/></svg>'
    else:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{n}" height="{n}"><g fill="none" stroke="{rgb}" stroke-width="2.3" '
               f'stroke-linejoin="miter" stroke-linecap="square"><path d="{SYMBOLS[symbol]}"/></g></svg>')
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    img = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(p, QRectF(0, 0, n, n))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm


def glyph_pixmap(symbol: str, size: int, tone: str, dpr: float, disabled: bool = False) -> QPixmap:
    """The symbol `size` logical pixels square in the colour of `tone` (the disabled colour of the tone when `disabled`)."""
    return _pixmap(max(8, round(size * dpr)), dpr, symbol, tone_color(tone, disabled).name())


def glyph_icon(symbol: str, size: int, tone: str, dpr: float, disabled_tone: str | None = None) -> QIcon:
    """An icon: normal, disabled (the disabled colour of the tone, or `disabled_tone` when given), and the same normal picture for a selected or hovered row (a plain icon would be tinted by Qt)."""
    icon = QIcon()
    normal = glyph_pixmap(symbol, size, tone, dpr)
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Active, QIcon.Mode.Selected):
        icon.addPixmap(normal, mode)
    icon.addPixmap(glyph_pixmap(symbol, size, disabled_tone or tone, dpr, disabled_tone is None), QIcon.Mode.Disabled)
    return icon


def clear_cache() -> None:
    _pixmap.cache_clear()
