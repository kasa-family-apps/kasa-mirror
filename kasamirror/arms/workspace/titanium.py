# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The colours of the Retro Titanium 98 theme (palette and sheet are built by material.py, shared by the themes that draw everything). They belong to this theme alone: the original looks (theme.py) do not read this
file. The metal is the KEIS "retro" metal (ports.icons.metal): brushed brass. The shapes are drawn by titanium_style.py; the sheet only sizes things and edges the few plain
widgets the style cannot reach. A screen takes part by its object name."""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

from ...ports import icons
from . import material

ACCENT = "#0e6e7a"                           # KASA's teal: cream words on it keep >= 4.5 : 1
LINK = "#0a525b"                             # its darker tone, readable as a line on the brass
WARN = "#6e1f14"


TITLE_BAR = ("#d2bc85", "#1d1608")         # Windows' own title bar in this theme: the panel brass and the near-black words
PICTURE_GROUND = "#c6ae76"                  # around a mirrored phone's picture: the window brass, flat (it is painted with every frame); the picture itself is never touched


def roles() -> dict:
    """The named places of the program and the value each takes: brushed brass, near-black words, cream fields; KASA's teal for what is picked."""
    m = icons.metal("retro")
    return dict(window=PICTURE_GROUND, panel="#d2bc85", field="#f6eeda", alt="#e6d6ad", text=m["out"], muted="#3d2f10", button="#cdb67e", button_text=m["out"], hover=m["f0"],
                pressed=m["f1"], accent=ACCENT, on_accent="#f6eeda", link=LINK, mid=m["f2"], disabled=m["dis"], disabled_button=m["dis"], hi=m["hi"], hi2=m["hi2"],
                sh=m["sh2"], sh2=m["f2"], out=m["out"], warn=WARN)


def palette() -> QPalette:
    c = roles()
    return material.palette(c, icons.sheet_metal(QColor(c["window"])), icons.brushed(QColor(c["button"])))


def sheet() -> str:
    return material.sheet(roles())
