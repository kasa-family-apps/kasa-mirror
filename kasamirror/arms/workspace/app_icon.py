# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The program's own icon, set explicitly for every window (the taskbar button, the title bar, Alt+Tab).

Without it the taskbar picks the icon from the .exe resource or from the window class, and that is lost or replaced by the
generic Windows icon when the process id changes (AppUserModelID), when the shortcut is pinned, or when a window is a
floating one. The .ico carries ten sizes (16..256), so the taskbar gets a sharp one at every scale."""
from __future__ import annotations

from PySide6.QtGui import QIcon

from ...host.resources import asset

_icon: QIcon | None = None


def app_icon() -> QIcon:
    global _icon
    if _icon is None:
        _icon = QIcon(str(asset("icon.ico")))
        if _icon.isNull():                                   # the ico plugin is missing: the png still gives a picture
            _icon = QIcon(str(asset("logo-256.png")))
    return _icon
