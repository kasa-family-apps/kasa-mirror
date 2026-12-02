# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The icon arm (the common icon sucker of Mutantopus): every icon of KASA Mirror comes from here.

  symbols    the KEIS symbols (ONE 24 x 24 drawing of each) and the names older code used for them
  tones      every icon colour: the titanium of a key in the light and dark look, and the named tones of a bare symbol
  surface    the key: its face, edges, engraving and five states, drawn in whole device pixels
  glyph      a symbol on its own (menus, framed buttons, lists, information marks)
  keys       the key widgets (KeyButton, PairKey)
  frames     the surface of everything that is not a key: square raised and sunken bevels and the brushed face, from the same metal
  filetypes  the coloured pictures of file types (file-type visuals, kept as they were, made here and not in the screen that shows them)
  service    the one object the rest of the program asks (ports.icons)

Its control centre (this class) only registers the service; nothing else is done here. The brain creates it before the arms that draw. No other arm imports this one: they ask
ports.icons, so no screen has an icon geometry or an icon colour of its own. The program does not read the shared KEIS library folder while it runs: the symbols are in symbols.py."""
from __future__ import annotations

from ...ports import icons
from .service import IconService


class IconsArm:
    def __init__(self):
        self.service = IconService()
        icons.register(self.service)


__all__ = ["IconsArm"]
