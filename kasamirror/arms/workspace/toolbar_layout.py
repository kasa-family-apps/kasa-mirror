# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The toolbar of a phone tab: nine small buttons side by side (ARAYUZ-KOMPAKT-01). WHAT EACH BUTTON HOLDS IS DECIDED IN ONE PLACE: the TOOLBAR table below.

  nine buttons, each one action, nothing hidden in a group: power, volume down, volume up, rotate left, rotate right, full-screen picture, region picture,
  the phone's sound on this PC (on/off), and ONE record button (it starts the recording, and while it runs stops it: its icon and balloon change)

An id names an action by the translation key of its label. The arms only offer actions; the workspace decides how they show. An action that is
offered for the toolbar but named nowhere in the table still gets a button of its own, so a new arm's action is never lost. Every action stays in the
menus too (menus.py), and every shortcut keeps working: a button runs the very same QAction as its menu entry."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import QToolBar, QToolButton

from ...ports import icons
from .scale import px


class KeyToolBar(QToolBar):
    """The tool bar of a phone tab: the KEIS keys 2 px apart. Qt sets the item spacing again whenever the style is applied (a new theme, a changed text size), so the gap is put back
    each time; no style sheet is used on the bar itself (it would add margins: 43 px instead of the 39 px bar)."""

    def _gap(self):
        lay = self.layout()
        if lay is not None and lay.spacing() != px(icons.GAP):
            lay.setSpacing(px(icons.GAP))
            lay.invalidate()

    def event(self, e):                                          # noqa: N802 (Qt name)
        done = super().event(e)
        if e.type() in (QEvent.Type.Polish, QEvent.Type.StyleChange, QEvent.Type.Show, QEvent.Type.LayoutRequest):
            self._gap()
        return done

# (button name, kind, translation key of the balloon ("" = the action's own balloon), ids of the actions)
#   kind "one"   a single action
#   kind "pair"  one button for two opposite actions: it shows and runs the one that is enabled now (start / stop)
TOOLBAR = (
    ("power", "one", "", ("nav.power",)),
    ("vol_down", "one", "", ("nav.vol_down",)),
    ("vol_up", "one", "", ("nav.vol_up",)),
    ("rot_left", "one", "", ("rotate.left",)),
    ("rot_right", "one", "", ("rotate.right",)),
    ("shot", "one", "", ("capture.shot",)),
    ("snip", "one", "", ("capture.snip",)),
    ("sound", "one", "", ("audio.toggle",)),
    ("record", "pair", "", ("rec.start", "rec.stop")),
)

def sized(button: QToolButton, icon: int, width: int, height: int):
    button.setIconSize(QSize(icon, icon))
    button.setFixedSize(QSize(width, height))
    return button
