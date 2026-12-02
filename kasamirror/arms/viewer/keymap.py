# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Qt keys that map onto Android key codes (the codes themselves are in host.android_keys)."""
from __future__ import annotations

from PySide6.QtCore import Qt

from ...host import android_keys as k

SPECIAL = {
    Qt.Key.Key_Return: k.KEYCODE_ENTER,
    Qt.Key.Key_Enter: k.KEYCODE_ENTER,
    Qt.Key.Key_Backspace: k.KEYCODE_DEL,
    Qt.Key.Key_Delete: k.KEYCODE_FORWARD_DEL,
    Qt.Key.Key_Tab: k.KEYCODE_TAB,
    Qt.Key.Key_Escape: k.KEYCODE_BACK,
    Qt.Key.Key_Left: 21,
    Qt.Key.Key_Up: 19,
    Qt.Key.Key_Right: 22,
    Qt.Key.Key_Down: 20,
    Qt.Key.Key_Home: k.KEYCODE_MOVE_HOME,
    Qt.Key.Key_End: k.KEYCODE_MOVE_END,
    Qt.Key.Key_PageUp: 92,
    Qt.Key.Key_PageDown: 93,
    Qt.Key.Key_Insert: 124,
}

# Ctrl+letter shortcuts that work the same way on the phone (A=29 ... Z=54).
CTRL_LETTERS = {Qt.Key.Key_A: 29, Qt.Key.Key_C: 31, Qt.Key.Key_X: 52, Qt.Key.Key_Y: 53, Qt.Key.Key_Z: 54}
