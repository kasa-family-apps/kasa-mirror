# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The PC keyboard typed into the phone."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from ...host import android_keys
from ...ports import PhoneLinkPort
from . import keymap


class KeyboardInput:
    def __init__(self, link: PhoneLinkPort):
        self._link = link

    def handle(self, e) -> bool:
        """Send a key press to the phone. Returns False when the key is not ours (Alt combinations stay
        window shortcuts, unknown keys go back to Qt)."""
        key, mods = e.key(), e.modifiers()
        if mods & (Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier):
            return False
        if mods & Qt.KeyboardModifier.ControlModifier:
            if key == Qt.Key.Key_V:
                text = QGuiApplication.clipboard().text()
                if text:
                    self._link.send_text(text)
                return True
            if key in keymap.CTRL_LETTERS:
                self._link.tap_key(keymap.CTRL_LETTERS[key], android_keys.META_CTRL)
                return True
            return False
        if key in keymap.SPECIAL:
            self._link.tap_key(keymap.SPECIAL[key])
            return True
        if e.text() and e.text().isprintable():
            self._link.send_text(e.text())
            return True
        return False
