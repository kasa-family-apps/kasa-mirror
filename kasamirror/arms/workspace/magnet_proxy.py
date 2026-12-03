# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The group preview (MANYETIK-ONIZLEME-01, a PROTOTYPE that is OFF by default): while the user holds an edge of one window of a joined group, ONE light window shows the whole group at the size it
is being given, and the real windows are not resized or painted at every step. Why: every real window repaints its whole self at every new size (a themed Python-drawn window plus a
graphics-card picture), so the cost of a step grows with the number of joined windows.

How: the preview is a plain, shaped window of the program that holds nothing but Windows' own LIVE pictures of the real windows (DWM thumbnails). The compositor of Windows scales them into the new
layout, so the program draws nothing at all while the edge is held, no phone's picture is ever read back or frozen (the real windows keep running, invisible and at their old size, and the compositor
shows what they show now), and the theme, the title bars and the pictures are exactly the real ones. When the edge is let go the real windows are put at the final layout in one go, drawn once with the full
filter, and the preview goes. Which window goes where is worked out by the manager exactly as without the preview (this file only shows it). It switches on with the environment variable
KASA_MIRROR_MAGNET_PREVIEW=1; any failure hands the drag back to the normal way."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from . import magnet_win32 as w32


def enabled() -> bool:
    return os.environ.get("KASA_MIRROR_MAGNET_PREVIEW", "") == "1"


class GroupPreview(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)      # nothing of its own is drawn: the live pictures of Windows cover the whole shape
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(12, 12, 14))
        self.setPalette(pal)
        self._members: dict[int, tuple] = {}              # hwnd -> (window, thumbnail handle, source rectangle inside the real window)
        self._origin = (0, 0)

    def paintEvent(self, _event):                                   # noqa: N802 (Qt name)
        return

    # ---- start and end -----------------------------------------------------------------------------------------------------

    def begin(self, members: dict) -> None:
        """`members`: {hwnd: (window, visible rectangle)}. The preview is shown over the group (looking the same) and only then are the real windows made invisible."""
        me = int(self.winId())
        for h, (win, rect) in members.items():
            handle = w32.thumbnail_register(me, h)
            if handle is None:
                self._drop()
                raise RuntimeError("the live picture of a window could not be made")
            left, top, right, bottom = w32.window_rect(h)
            bl, bt, br, bb = w32.borders(h)
            self._members[h] = (win, handle, (bl, bt, right - left - br, bottom - top - bb))        # (what Windows shows of the window: without its invisible borders)
        self.layout({h: r for h, (_w, r) in members.items()})
        self.show()
        w32.to_front(me)
        for _ in range(3):
            QApplication.processEvents()                                    # the compositor has the first picture before the real windows go
        for win, _handle, _src in self._members.values():
            win.setWindowOpacity(0.0)

    def finish(self) -> None:
        for win, _handle, _src in self._members.values():
            try:
                win.setWindowOpacity(1.0)
            except RuntimeError:
                pass                                                        # the window was closed in the meantime
        self._drop()
        self.hide()
        self.deleteLater()

    def _drop(self) -> None:
        for _win, handle, _src in self._members.values():
            w32.thumbnail_drop(handle)
        self._members = {}

    # ---- every step --------------------------------------------------------------------------------------------------------

    def layout(self, rects: dict) -> None:
        """`rects`: {hwnd: visible rectangle} where every window of the group is to be shown now (physical pixels)."""
        rects = {h: r for h, r in rects.items() if h in self._members}
        if not rects:
            return
        left, top = min(r[0] for r in rects.values()), min(r[1] for r in rects.values())
        right, bottom = max(r[2] for r in rects.values()), max(r[3] for r in rects.values())
        w32.set_visible_rect(int(self.winId()), (left, top, right, bottom), (0, 0, 0, 0))
        local = {h: (r[0] - left, r[1] - top, r[2] - left, r[3] - top) for h, r in rects.items()}
        w32.set_region(int(self.winId()), list(local.values()))              # the preview is exactly the shape of the group: nothing else is covered
        for h, r in local.items():
            w32.thumbnail_show(self._members[h][1], r, self._members[h][2])
