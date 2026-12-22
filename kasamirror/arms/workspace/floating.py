# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A phone moved out of the tabs into a window of its own."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QTimer
from PySide6.QtWidgets import QMainWindow

from ... import APP_NAME
from .app_icon import app_icon
from .aspect_lock import AspectWindowMixin
from .frameless import ACTION as BARE, BareWindowMixin
from .magnet_window import MagnetWindowMixin
from .menus import ActionMenus
from .phone_tab import PhoneTab
from .window_place import keep_on_screen, watch_windows


class FloatingWindow(BareWindowMixin, MagnetWindowMixin, AspectWindowMixin, QMainWindow):
    def __init__(self, tab: PhoneTab, on_closed, picture=None, files=None, settings=None, at: QPoint | None = None, origin: str = "tab"):
        """`picture`: (the picture area, the picture size) the phone had in the tab (tab.fit.snapshot()); the window is built around the same. `at`: where the pointer
        let go when the phone was dragged out (the window's title bar comes under it). `origin`: "tab" or "multi" (where it goes back to)."""
        super().__init__()
        self.tab = tab
        self.origin = origin
        self._at = at
        self._released = False
        self._on_closed = on_closed
        self._picture = picture
        self.setWindowTitle(f"{tab.device.title} · {APP_NAME}")
        self.setWindowIcon(app_icon())
        self.setCentralWidget(tab)
        tab.show()                         # a tab taken out of the tab widget is hidden; moving it into this window does not show it again
        self.resize(560, 1000)
        watch_windows()
        self._menus = ActionMenus(self.menuBar(), self, files=files, settings=settings)      # the same menus, for this window's device
        self._menus.set_tab(tab)
        act = tab.action_map().get(BARE)
        if act is not None:
            act.setEnabled(True)                # the frameless look is offered in a window of its own

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._settle)

    def _settle(self):
        """Once the window is on screen: the picture gets the size it had, the window stays on the screen."""
        if self._picture is not None:
            self.tab.fit.adopt(self._picture)
            self._picture = None
        if self._at is not None:
            self.move(self._at - QPoint(self.width() // 2, 16))        # dragged out: the title bar sits under the pointer
            self._at = None
        keep_on_screen(self)
        self.tab.canvas.setFocus()

    def aspect_tab(self):
        return self.tab

    def release_tab(self) -> PhoneTab:
        """The phone goes back to the main window: the very same PhoneTab widget is taken out (nothing about its connection is touched) and this window closes quietly."""
        self._released = True
        self.set_bare(False)                     # in the main window it has its bars again
        act = self.tab.action_map().get(BARE)
        if act is not None:
            act.setEnabled(False)
        tab = self.takeCentralWidget()
        self.close()
        return tab

    def changeEvent(self, event):                                # noqa: N802 (Qt name)
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.magnet is not None:
            self.magnet.refresh_states()                            # maximised, minimised or full screen: the window leaves its links

    def closeEvent(self, event):
        if self.magnet is not None:
            self.magnet.unregister(self)                            # a closed window has no links
        if not self._released:
            self._on_closed(self)
        super().closeEvent(event)
