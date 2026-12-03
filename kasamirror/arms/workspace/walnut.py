# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Retro Walnut 98: the colours of the theme, its palette, its sheet and its title bar. An old good hi-fi set: dark walnut panels (walnut_wood.py), matt brushed brass keys, dark
graphite recesses with cream words, KASA's turquoise only where something is picked or under way. These resources belong to this theme alone. The brass is the KEIS "walnut" metal
(ports.icons); the shapes are drawn by walnut_style.py."""
from __future__ import annotations

from PySide6.QtGui import QColor, QImage, QPalette

from ...ports import icons
from . import material, walnut_wood

TITLE_BAR = ("#2e1b10", "#f3e6cb")           # Windows' own title bar in this theme: the deep walnut and the cream words

# A recess cut into the walnut: a warm burnt-walnut floor, a little warmer where the light from the upper left reaches it and deeper at the lower right, inside a thin brass lip
FLOOR, FLOOR_LIT, FLOOR_DEEP = "#2e1c10", "#3d2716", "#24150a"
LIP_LIT, LIP_SHADE = "#a07e47", "#5e4524"
PICTURE_GROUND = "#27170c"          # around a mirrored phone's picture: the same burnt walnut, flat (it is painted with every frame); the picture itself is never touched


ENGRAVE_LIGHT, ENGRAVE_ALPHA = (236, 184, 120), 190        # the lip of a cut in walnut catches a warm light; its floor stays in deep shadow
_engraved: dict = {}


def engraving(picture: QImage) -> QImage:
    """The engraved logo as cut into walnut: the same shape and the same shadow; its lit edge turns from grey-white into the warm light of the wood."""
    key = picture.cacheKey()
    if key not in _engraved:
        image = picture.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied).copy()
        data = bytes(image.constBits())
        lit = max(data[0::4])                                    # (premultiplied: the white edge holds its own alpha in every colour channel, the shadow holds 0)
        if lit:
            out = bytearray(data)
            new_alpha = {lit: ENGRAVE_ALPHA}
            out[3::4] = data[3::4].translate(bytes(new_alpha.get(v, v) for v in range(256)))
            for channel, colour in zip((0, 1, 2), reversed(ENGRAVE_LIGHT)):          # stored blue, green, red
                out[channel::4] = data[channel::4].translate(bytes(min(255, round(v / lit * ENGRAVE_ALPHA * colour / 255)) for v in range(256)))
            image = QImage(bytes(out), image.width(), image.height(), image.bytesPerLine(), QImage.Format.Format_ARGB32_Premultiplied).copy()
        _engraved[key] = image
    return _engraved[key]


def roles() -> dict:
    m = icons.metal("walnut")
    return dict(window="#3a2316", panel="#4a2e1d", field="#2e1c10", alt="#38241a", text="#f3e6cb", muted="#e2cdac", button=m["f1"], button_text=m["gl"], hover=m["f0"],
                pressed=m["f2"], accent="#136a72", on_accent="#ffffff", link="#5ad3e0", mid="#6d5136", disabled="#ab937a", disabled_button=m["dis"], hi="#8d6743", hi2="#664630",
                sh="#150b05", sh2="#241409", out="#0e0703", warn="#ffb4a4", overlay=m["hi"])


def palette() -> QPalette:
    c = roles()
    return material.palette(c, walnut_wood.face(c["window"]), icons.brushed(QColor(c["button"])))


def _recess_sheet() -> str:
    """The recessed panels the style cannot draw (a plain widget or label with a background of its own): the same warm floor and brass lip as walnut_style.py draws."""
    lip = f"border-style: solid; border-width: 2px; border-color: {LIP_LIT} {LIP_SHADE} {LIP_SHADE} {LIP_LIT};"
    floor = (f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {FLOOR_LIT}, stop:0.35 {FLOOR}, stop:0.75 {FLOOR}, stop:1 {FLOOR_DEEP})")
    return f"""
QWidget#pane {{ background: {floor}; {lip} }}
#settingswin QListWidget#netlist {{ background: {floor}; {lip} }}
#settingswin QFrame#card[notes="true"] {{ background: {floor}; {lip} }}
QLabel#pill {{ background: {FLOOR}; border-style: solid; border-width: 1px; border-color: {LIP_SHADE} {LIP_LIT} {LIP_LIT} {LIP_SHADE}; }}
"""


def sheet() -> str:
    c = roles()
    return material.sheet(c, accent_words="button-text", overlay_words=c["overlay"]) + _recess_sheet()          # a main button here is brass like the others: its words are engraved dark
