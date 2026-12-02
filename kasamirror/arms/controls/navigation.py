# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Power and volume: the phone's own buttons on the toolbar. Back, home and recent apps are not buttons of this program: the phone's own
navigation bar on the mirrored screen works with the mouse, and the right mouse button / Esc (back) and the middle one (home) do the same."""
from __future__ import annotations

from ...host import android_keys as k
from ...ports import Action, PhoneLinkPort


def navigation_actions(link: PhoneLinkPort) -> list[Action]:
    def press(code):
        return lambda: link.tap_key(code)

    return [
        Action("nav.power", "nav.power_tip", press(k.KEYCODE_POWER), order=3, icon="power", balloon="tip.power"),
        Action("nav.vol_down", "nav.vol_down_tip", press(k.KEYCODE_VOLUME_DOWN), order=4,
               icon="volume-minus", separator_before=True, balloon="tip.vol_down"),
        Action("nav.vol_up", "nav.vol_up_tip", press(k.KEYCODE_VOLUME_UP), order=5,
               icon="volume-plus", balloon="tip.vol_up"),
    ]
