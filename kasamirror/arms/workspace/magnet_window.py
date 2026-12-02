# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The hook of a window of its own into the magnetic windows (MANYETIK-PENCERE-FIKRI-01): Windows tells a window when the user starts a move or a resize, while it goes on (the
rectangle can be changed there) and when it ends; this passes those messages to the MagnetManager. Mix in BEFORE AspectWindowMixin: for a resize the picture's aspect ratio is applied
first and the manager then scales the linked windows from that result."""
from __future__ import annotations

import sys
from ctypes import wintypes


WM_SIZING, WM_MOVING, WM_ENTERSIZEMOVE, WM_EXITSIZEMOVE = 0x0214, 0x0216, 0x0231, 0x0232


class MagnetWindowMixin:
    magnet = None                                   # the MagnetManager (set when the window is registered)

    def magnet_min_size(self) -> tuple:
        """The smallest VISIBLE size (physical pixels) this window may be scaled to: what its layout needs plus its frame."""
        dpr = self.devicePixelRatioF()
        frame, client = self.frameGeometry(), self.geometry()
        hint = self.minimumSizeHint().expandedTo(self.minimumSize())
        return (round((hint.width() + frame.width() - client.width()) * dpr), round((hint.height() + frame.height() - client.height()) * dpr))

    def nativeEvent(self, event_type, message):                      # noqa: N802 (Qt name)
        if sys.platform == "win32" and self.magnet is not None and event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            m = msg.message
            if m == WM_ENTERSIZEMOVE and not self.isFullScreen() and not self.isMaximized():
                self.magnet.enter(self)
            elif m == WM_EXITSIZEMOVE:
                self.magnet.exit(self)
            elif m == WM_MOVING and not self.isFullScreen() and not self.isMaximized():
                if self.magnet.moving(self, wintypes.RECT.from_address(msg.lParam)):
                    return True, 1
            elif m == WM_SIZING and not self.isFullScreen() and not self.isMaximized():
                done = super().nativeEvent(event_type, message)       # the picture's aspect ratio first
                changed = self.magnet.sizing(self, msg.wParam, wintypes.RECT.from_address(msg.lParam))
                return (True, 1) if changed or done[0] else done
        return super().nativeEvent(event_type, message)
