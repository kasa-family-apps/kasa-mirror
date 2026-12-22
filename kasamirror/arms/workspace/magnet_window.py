# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The hook of a window of its own into the magnetic windows (MANYETIK-PENCERE-FIKRI-01): Windows tells a window when the user starts a move or a resize, while it goes on (the
rectangle can be changed there) and when it ends; this passes those messages to the MagnetManager. Mix in BEFORE AspectWindowMixin: for a resize the picture's aspect ratio is applied
first and the manager then resizes the linked windows from that result."""
from __future__ import annotations

import sys
from ctypes import wintypes

from PySide6.QtCore import QEvent, QTimer

from ...ports import resizing
from . import magnet_win32 as w32


WM_SIZING, WM_MOVING, WM_ENTERSIZEMOVE, WM_EXITSIZEMOVE = 0x0214, 0x0216, 0x0231, 0x0232


class MagnetWindowMixin:
    magnet = None                                   # the MagnetManager (set when the window is registered)

    placing = False                                 # the program itself is moving this window: not a drag of the user (never a drop onto the main window)

    def place_quietly(self):
        """Said just before the program moves or reshapes this window, maybe while the mouse button is still held (the button that asked for it)."""
        self.placing = True
        QTimer.singleShot(200, lambda: setattr(self, "placing", False))

    magnet_can_rejoin = True                        # a phone's window can go back into the main window by being dropped on it (the main window itself cannot)

    def magnet_min_size(self) -> tuple:
        """The smallest VISIBLE size (physical pixels) this window may be scaled to: what its layout needs plus what Windows shows around it. The non-client part is MEASURED on the real
        window (visible frame minus client area), because Qt's frame geometry includes the invisible resize borders and would make the smallest size a pixel or two too small: a window
        asked for that size is kept bigger by Windows and would then lie on its neighbour."""
        dpr = self.devicePixelRatioF()
        hint = self.minimumSizeHint().expandedTo(self.minimumSize())
        try:
            v = w32.visible_rect(int(self.winId()))
            around = ((v[2] - v[0]) - round(self.width() * dpr), (v[3] - v[1]) - round(self.height() * dpr))
        except Exception:
            frame, client = self.frameGeometry(), self.geometry()
            around = (round((frame.width() - client.width()) * dpr), round((frame.height() - client.height()) * dpr))
        return (round(hint.width() * dpr) + around[0], round(hint.height() * dpr) + around[1])

    def changeEvent(self, event):                                    # noqa: N802 (Qt name)
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.magnet is not None and self.isActiveWindow():
            self.magnet.activated(self)                               # clicked: its whole group comes to the front with it

    def nativeEvent(self, event_type, message):                      # noqa: N802 (Qt name)
        if sys.platform == "win32" and self.magnet is not None and event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            m = msg.message
            if m == WM_ENTERSIZEMOVE and not self.isFullScreen() and not self.isMaximized():
                self.magnet.enter(self)
            elif m == WM_EXITSIZEMOVE:
                resizing.set(False)                          # the picture is drawn with the full filter again
                self.magnet.exit(self)
            elif m == WM_MOVING and not self.isFullScreen() and not self.isMaximized():
                if self.magnet.moving(self, wintypes.RECT.from_address(msg.lParam)):
                    return True, 1
            elif m == WM_SIZING and not self.isFullScreen() and not self.isMaximized():
                resizing.set(True)                                    # while an edge is held the pictures use the cheap filter (see ports.ResizeHub)
                done = super().nativeEvent(event_type, message)       # the picture's aspect ratio first
                changed = self.magnet.sizing(self, msg.wParam, wintypes.RECT.from_address(msg.lParam))
                return (True, 1) if changed or done[0] else done
        return super().nativeEvent(event_type, message)
