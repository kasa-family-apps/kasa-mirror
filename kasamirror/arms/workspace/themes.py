# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The themes that stand beside the original looks. A theme brings its own shapes, colours and sheet and changes nothing in "follow Windows", light or dark. Adding one:
its colours and style in files of its own, its metal in the icon arm (tones.KEY_PALETTE, under the same key), its name in the 15 language files, and one entry here."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QStyle

from . import titanium, walnut
from .titanium_style import TitaniumStyle
from .walnut_style import WalnutStyle


@dataclass(frozen=True)
class Theme:
    title: str                          # translation key of its name
    style: Callable[[], QStyle]         # the shapes
    palette: Callable[[], QPalette]     # the colours
    sheet: Callable[[], str]            # sizes and the edges the style cannot reach
    dark: bool = False                  # whether Windows' title bar and the state colours should be the dark ones
    title_bar: "tuple[str, str] | None" = None     # (bar, words) colours of Windows' own title bar; None leaves Windows' colours
    accent_tone: str = "on_accent"      # the icon tone on a main button (ports.looks)
    engraving: "Callable | None" = None  # the theme's light on the engraved logo (picture -> picture)
    picture_ground: "str | None" = None  # the colour around a mirrored phone's picture (None: the viewer's own dark ground)


THEMES = {
    "retro": Theme(title="theme.retro", style=TitaniumStyle, palette=titanium.palette, sheet=titanium.sheet, title_bar=titanium.TITLE_BAR,
                   picture_ground=titanium.PICTURE_GROUND),
    "walnut": Theme(title="theme.walnut", style=WalnutStyle, palette=walnut.palette, sheet=walnut.sheet, dark=True, title_bar=walnut.TITLE_BAR, accent_tone="button",
                    engraving=walnut.engraving, picture_ground=walnut.PICTURE_GROUND),
}
