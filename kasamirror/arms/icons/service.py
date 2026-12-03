# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the icon arm offers to the rest of the program (through ports.icons): ONE place that answers every question about an icon: which symbol, which size, which tone or key, which
state, drawn for the current theme and screen scale, cached. A screen asks; it never draws an icon or chooses an icon colour of its own."""
from __future__ import annotations

from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication

from . import filetypes, frames, glyph, surface
from .keys import KeyButton, PairKey
from .symbols import FILLED, SYMBOLS, symbol_of


def _dpr(dpr: float | None) -> float:
    if dpr:
        return dpr
    screen = QApplication.primaryScreen()
    return max(1.0, screen.devicePixelRatio() if screen else 1.0)


class IconService:
    KEY, GAP, BAR = surface.KEY, surface.GAP, surface.BAR           # the key's measures at 100 % (logical pixels)

    def has(self, symbol: str) -> bool:
        return symbol in SYMBOLS

    def symbol_of(self, name: str) -> str | None:
        """The symbol for a name older code used for an icon (an alias), or for a symbol name itself; None when there is none."""
        return name if (name in SYMBOLS or name in FILLED) else symbol_of(name)

    def glyph_pixmap(self, symbol: str, size: int, tone: str = "text", dpr: float | None = None, disabled: bool = False) -> QPixmap:
        return glyph.glyph_pixmap(self.symbol_of(symbol) or symbol, size, tone, _dpr(dpr), disabled)

    def glyph_icon(self, symbol: str, size: int, tone: str = "button", dpr: float | None = None, disabled_tone: str | None = None) -> QIcon:
        return glyph.glyph_icon(self.symbol_of(symbol) or symbol, size, tone, _dpr(dpr), disabled_tone)

    def tone_color(self, tone: str):
        """A tone as a colour (for the few places that fill a shape, such as the disc behind a tick)."""
        from .tones import tone_color
        return tone_color(tone)

    def key_button(self, symbol: str, symbol_off: str | None = None, plain: bool = False, key: int | None = None, focusable: bool = False) -> KeyButton:
        return KeyButton(self.symbol_of(symbol) or symbol, self.symbol_of(symbol_off) if symbol_off else None, plain, key or surface.KEY, focusable)

    def pair_key(self, first, second, first_symbol: str, second_symbol: str) -> PairKey:
        return PairKey(first, second, self.symbol_of(first_symbol) or first_symbol, self.symbol_of(second_symbol) or second_symbol)

    def is_key(self, widget) -> bool:
        return isinstance(widget, KeyButton)

    # ---- the surface of everything that is not a key (frames.py): the same metal, the same light

    def look(self) -> str:
        from .tones import theme_of_app
        return theme_of_app()

    def set_look(self, name: str) -> None:
        from .tones import LOOK_PROPERTY
        QApplication.instance().setProperty(LOOK_PROPERTY, name)

    def metal(self, theme: str | None = None) -> dict:
        return frames.metal(theme)

    def bevel(self, painter, rect, sunken: bool = False, face=None, outline: bool = False, depth: int = 2, theme: str | None = None):
        return frames.bevel(painter, rect, sunken, face, outline, depth, theme)

    def brushed(self, color):
        return frames.brushed(color)

    def sheet_metal(self, color):
        return frames.sheet_metal(color)

    def shine(self, painter, rect, sunken: bool = False, strength: float = 1.0):
        frames.shine(painter, rect, sunken, strength)

    def round_bevel(self, painter, rect, face, dot=None, theme: str | None = None):
        frames.round_bevel(painter, rect, face, dot, theme)

    def folder_icon(self, size: int) -> QIcon:
        return filetypes.folder_icon(size)

    def file_icon(self, kind: str, size: int) -> QIcon:
        return filetypes.file_icon(kind, size)

    def clear(self) -> None:
        """The caches are emptied (a theme or scale change makes new pictures anyway: they are keyed by colour and size; this only frees the old ones)."""
        surface.clear_cache()
        glyph.clear_cache()
        filetypes.clear_cache()
        frames.clear_cache()
