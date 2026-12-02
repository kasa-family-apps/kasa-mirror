# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Leaving full screen without having to know the key: while a phone's window is in full screen,
  * Esc leaves full screen (a window shortcut that exists ONLY while the window is in full screen, so in the normal view Esc still goes to the
    phone as Back; in full screen the phone's Back is the right mouse button), F11 and the Görünüm entry do too;
  * a small button in the top corner says how ("Tam ekrandan çık (Esc veya F11)"): shown for a few seconds when full screen starts, and again
    whenever the mouse is brought to the top-right corner. It sits over the picture only then, never otherwise.
The state is read from the window every 200 ms while the tab is on screen (no event filter on a window that changes when a tab is detached)."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QCursor, QKeySequence, QShortcut
from PySide6.QtWidgets import QPushButton

from ...ports import looks, tr

SHOW_MS = 5000              # how long the button stays after full screen starts
CORNER = (360, 90)          # the top-right zone (width, height, device-independent pixels) where the mouse brings the button back
EDGE = 14                   # distance of the button from the corner


class FullscreenExit(QObject):
    def __init__(self, tab, leave, changed=None):
        super().__init__(tab)
        self._tab = tab
        self._leave = leave                       # what ends full screen (the window's showNormal)
        self._changed = changed                   # called when the window went into or out of full screen (the menu words and the picture size follow)
        self._full = False
        self._until = 0.0
        self._shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), tab)
        self._shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut.setEnabled(False)
        self._shortcut.activated.connect(self._leave)
        self.button = QPushButton(tab)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setFocusPolicy(Qt.FocusPolicy.NoFocus)          # the keyboard stays with the picture
        self.button.setObjectName("overlay")
        looks.sheet(self.button, "QPushButton { background: rgba(20,20,24,220); color: white; border: 1px solid rgba(255,255,255,120); border-radius: 8px; padding: 6px 14px; }QPushButton:hover { background: rgba(60,60,70,235); }")
        self.button.clicked.connect(self._leave)
        self.button.hide()
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.retranslate()

    def retranslate(self):
        self.button.setText(tr("fullscreen.exit_hint"))
        self.button.adjustSize()
        self._place()

    def _place(self):
        if not self._tab.isAncestorOf(self._tab.canvas):             # the picture is not in the tab yet (the tab is still being built)
            return
        corner = self._tab.canvas.mapTo(self._tab, self._tab.canvas.rect().topRight())      # over the picture, not over the toolbar
        self.button.move(corner.x() - self.button.width() - EDGE, corner.y() + EDGE)
        self.button.raise_()

    def refresh(self):
        """Follow the window: Esc is armed and the button appears only in full screen."""
        full = self._tab.isVisible() and self._tab.window().isFullScreen()
        now = time.monotonic()
        if full != self._full:
            self._full = full
            self._shortcut.setEnabled(full)
            self._until = now + SHOW_MS / 1000 if full else 0.0
            if self._changed is not None:
                self._changed()
        if not full:
            self.button.hide()
            return
        zone = self._tab.canvas.mapToGlobal(self._tab.canvas.rect().topRight())
        cursor = QCursor.pos()
        near = zone.x() - CORNER[0] <= cursor.x() <= zone.x() and zone.y() <= cursor.y() <= zone.y() + CORNER[1]
        if near:
            self._until = max(self._until, now + 1.0)
        show = now < self._until
        if show:
            self._place()
        self.button.setVisible(show)
