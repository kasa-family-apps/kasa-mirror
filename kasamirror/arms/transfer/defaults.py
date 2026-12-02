# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where files go when the user drops them straight on a phone (or opens a place in the file window) without saying where: the Downloads folder of that place.
A folder the user chose on purpose ("Use this folder for drops") is remembered per phone and for this computer, and wins."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ...host import device_prefs, windows

PHONE_DOWNLOADS = "/sdcard/Download"
PC = "pc"
_NAME = "transfer_folder"


class _Changes(QObject):
    changed = Signal(str)                 # the drop folder of this place ("pc" or a serial) was chosen anew


changes = _Changes()


def default_folder(key: str) -> str:
    chosen = device_prefs.get(key, _NAME, "")
    if chosen:
        return chosen
    return windows.downloads_folder() if key == PC else PHONE_DOWNLOADS


def set_default_folder(key: str, folder: str) -> None:
    device_prefs.put(key, _NAME, folder)
    changes.changed.emit(key)
