# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Every colour an icon has comes from here (and from nowhere else): the titanium of a key in the Windows light and the Windows dark look, and the named tones of a bare symbol.

The two key palettes are one metal in two lights: the same brushed titanium, the same engraving, only a shade apart (the faces are about 2.5 : 1 in brightness, not the 4.4 : 1 of
the first KEIS-01 palette), so a light and a dark window do not look like two icon sets. The symbol keeps its contrast on the face in both (>= 4.5 : 1 light, >= 4.5 : 1 dark).
A bare symbol (menu, button with its own frame, information mark) takes a named tone: the tone names a role of the application palette, so it follows the theme without a colour
being written anywhere else."""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

KEY_PALETTE = {
    "light": dict(out="#7c7e76", hi="#fbfaf5", sh="#66685f", hi2="#e9e7df", sh2="#9a9992", f0="#d9d7cf", f1="#c9c7be", f2="#b8b6ac", gl="#2f312d", ge="#f1efe8",
                  red="#bd3427", redge="#f1c4bc", dis="#8f8d85", led="#16808c"),
    "dark": dict(out="#33342f", hi="#a2a498", sh="#242520", hi2="#8a8c81", sh2="#383934", f0="#919388", f1="#82847a", f2="#73756c", gl="#0a0b09", ge="#b6b8ac",
                 red="#ff6a57", redge="#4f1c16", dis="#6b6d65", led="#4fd0de"),
    # "Retro Titanium 98": the brushed brass the owner approved (warm and matt, not a bright gold), with near-black engraving; used by that theme alone
    "retro": dict(out="#1d1608", hi="#efe0b4", sh="#55431f", hi2="#dbc58d", sh2="#7e6734", f0="#d3bd85", f1="#c2aa72", f2="#a28b56", gl="#2f230c", ge="#f1e4c0",
                  red="#8c2f22", redge="#47231e", dis="#6b572c", led="#0e6e7a", glint="#e6d29c"),
    # "Retro Walnut 98": matt brushed brass keys with a dark engraving, used by that theme alone ...
    "walnut": dict(out="#100903", hi="#efdcaa", sh="#473313", hi2="#d6bb7e", sh2="#6c5125", f0="#cdb072", f1="#b8995a", f2="#94763f", gl="#201406", ge="#efdcaa",
                   red="#8c2f22", redge="#47231e", dis="#5b4620", led="#0e6e7a", glint="#e3ca8e"),
    # ... and the edges of its wooden panels (only bevels are drawn with these; no key is made of wood)
    "walnutwood": dict(out="#0c0502", hi="#8f6844", sh="#120904", hi2="#654530", sh2="#231308", f0="#4a2e1d", f1="#3a2316", f2="#2a180e", gl="#f3e6cb", ge="#150b05",
                       red="#ff6a57", redge="#4f1c16", dis="#9a836a", led="#4fd0de"),
}

_R = QPalette.ColorRole
FIXED = {                       # tones that do not follow the theme: a symbol on a dark plate (a toast), and the colour of success
    "on_plate": "#fafafc",
    "success": "#34b262",
    "success_light": "#48c9ab",
}
TONES = {                       # tone name -> role of the application palette
    "text": _R.WindowText,
    "muted": _R.PlaceholderText,
    "button": _R.ButtonText,
    "accent": _R.Highlight,
    "on_accent": _R.HighlightedText,
    "link": _R.Link,
}


LOOK_PROPERTY = "kasaLook"          # the application says here which look it wears ("light", "dark", "retro"): two light looks cannot be told apart by their colours


def theme_of_app() -> str:
    app = QApplication.instance()
    named = app.property(LOOK_PROPERTY) if app is not None else None
    if named in KEY_PALETTE:
        return named
    return "dark" if QApplication.palette().color(_R.Window).lightness() < 128 else "light"


def tone_color(tone: str, disabled: bool = False) -> QColor:
    """The colour of a tone in the application palette as it is now (the Disabled group when `disabled`)."""
    if tone in FIXED:
        return QColor(FIXED[tone])
    group = QPalette.ColorGroup.Disabled if disabled else QPalette.ColorGroup.Active
    return QApplication.palette().color(group, TONES[tone])
