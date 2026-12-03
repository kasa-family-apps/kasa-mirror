# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The engraved logo (shared by the device list and the About page of Settings, so neither arm needs the other): the logo behind the device cards, drawn into the page surface the way Windows 95/98 drew sunken things: the master logo and the
name "KASA Mirror" under it, as strokes and letters together, with a hard 1-bit bevel made from that mask only (dark inside the top and
left edges, white just outside the bottom and right edges). Nothing is redrawn, nothing glows.

The two finished pictures (dark and light page) are shipped as lossless PNG files in assets (engraved-dark.png, engraved-light.png) instead of
being computed at start-up, so the program needs no numpy for them and starts faster. They were made by tools/make_engraved.py from the
master logo; tools/engravetest.py checks that they are exactly what the original computation (tools/engrave_reference.py) produces."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtGui import QImage

from .resources import asset


@lru_cache(maxsize=2)
def engraved(dark: bool) -> QImage:
    """The logo as a transparent picture (its own proportions plus the padding), ready to draw over the page."""
    image = QImage(str(asset("engraved-dark.png" if dark else "engraved-light.png")))
    return image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
