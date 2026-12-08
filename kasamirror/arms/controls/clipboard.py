# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The phone's clipboard to this computer, only when the person asks (PC to phone is Ctrl+V in the picture, as before):

  * the menu entry copies the text that is on the phone's clipboard now;
  * Ctrl+C / Ctrl+X in the picture send the same keys to the phone and then bring what they put on its clipboard.

Nothing is watched in the background, so the computer's clipboard never changes by itself and nothing goes back and forth. With Ctrl+C / Ctrl+X the computer's clipboard is changed only when
something was really put on the phone's clipboard (also the same text again; nothing selected: nothing happens). The text is never logged or stored."""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QGuiApplication

from ...host import android_keys
from ...ports import Action, PhoneLinkPort, tr

SETTLE = 0.35                      # the phone's app needs a moment to put the text there
KEY_C, KEY_X = 31, 52              # Android key codes


class PhoneClipboard(QObject):
    message = Signal(str, int)     # text for the status line and how long to show it (ms)
    _got = Signal(object)

    def __init__(self, link: PhoneLinkPort):
        super().__init__()
        self._link = link
        self._busy = False
        self._got.connect(self._put)

    def fetch(self) -> None:
        self._run(None)

    def copy_key(self, letter: str) -> None:
        self._run(KEY_C if letter == "C" else KEY_X)

    def _run(self, key) -> None:
        if self._busy:
            return
        self._busy = True
        threading.Thread(target=self._work, args=(key,), name="phone-clipboard", daemon=True).start()

    def _work(self, key) -> None:
        try:
            if key is None:
                text = self._link.clipboard_text()
            else:
                before = self._link.clipboard_stamp()
                self._link.tap_key(key, android_keys.META_CTRL)
                time.sleep(SETTLE)
                text = self._link.clipboard_text()
                if before is None or self._link.clipboard_stamp() == before:
                    text = False                                  # nothing new was copied: the computer's clipboard is left as it is
            self._got.emit(text)
        except Exception:                                         # noqa: BLE001
            self._got.emit(None)

    def _put(self, text) -> None:
        self._busy = False
        if text is False:
            return
        if text is None:
            self.message.emit(tr("clip.failed"), 3500)
        elif not text:
            self.message.emit(tr("clip.empty"), 3500)
        else:
            QGuiApplication.clipboard().setText(text)
            self.message.emit(tr("clip.got", n=len(text)), 3500)

    def actions(self) -> list[Action]:
        hidden = dict(where="none", group="capture")
        return [
            Action("clip.get", "clip.get_tip", self.fetch, where="menu", order=27, group="capture", separator_before=True),
            Action("clip.copy", "", lambda: self.copy_key("C"), order=28, shortcut="Ctrl+C", **hidden),
            Action("clip.cut", "", lambda: self.copy_key("X"), order=29, shortcut="Ctrl+X", **hidden),
        ]
