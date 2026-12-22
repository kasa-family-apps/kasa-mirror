# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeps a window's picture at the phone's aspect ratio while the user drags its edges (Windows)."""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

WM_SIZING = 0x0214
WMSZ_LEFT, WMSZ_RIGHT, WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT, WMSZ_BOTTOM = 1, 2, 3, 4, 5, 6
_TOP_EDGES = (WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT)


class AspectWindowMixin:
    """Mix in before QMainWindow. Implement aspect_tab() to return the PhoneTab on show, or None."""

    def aspect_tab(self):
        return None

    def fit_picture(self, oversize: bool) -> bool:
        """The screen cannot hold this window (window_place asks): with a phone's picture on show it is sized by the picture's own rules. True when it was."""
        tab = self.aspect_tab()
        return tab is not None and tab.fit.keep_inside(oversize)

    def nativeEvent(self, event_type, message):
        if sys.platform == "win32" and event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_SIZING and not self.isFullScreen() and not self.isMaximized():
                tab = self.aspect_tab()
                if tab is not None and self._constrain(tab, msg.wParam, wintypes.RECT.from_address(msg.lParam)):
                    return True, 1
        return super().nativeEvent(event_type, message)

    def _constrain(self, tab, edge: int, rect) -> bool:
        magnet = getattr(self, "magnet", None)
        if not tab.fit.locked and (magnet is None or magnet.group_size(self) < 2):      # (a joined phone window keeps its shape with the lock off too)
            return False
        rw, rh = tab.canvas.rotated_native_size()
        if not rw or not rh:
            return False
        dpr = self.devicePixelRatioF()
        frame = self.frameGeometry()
        inner = self.geometry()
        chrome_w = (self.width() - tab.canvas.width() + frame.width() - inner.width()) * dpr
        chrome_h = (self.height() - tab.canvas.height() + frame.height() - inner.height()) * dpr
        aspect = rw / rh
        video_w = rect.right - rect.left - chrome_w
        video_h = rect.bottom - rect.top - chrome_h
        if edge in (WMSZ_TOP, WMSZ_BOTTOM):
            rect.right = rect.left + round(video_h * aspect + chrome_w)
        else:
            new_h = round(video_w / aspect + chrome_h)
            if edge in _TOP_EDGES:
                rect.top = rect.bottom - new_h
            else:
                rect.bottom = rect.top + new_h
        return True
