# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Settings arm: the one place for the user's lasting preferences (AYARLAR-MERKEZI-01). Its control centre is SettingsArm; the files are its suckers:

  window    the window: categories as an icon list on the left, the chosen category on the right
  pages     one page per category (Genel, Dosyalar ve kayıtlar, Bağlantı, Güncellemeler, Hakkında)
  widgets   card, row, switch, folder control
  look      the design (from the application's palette) and the drawn category icons

It owns no setting: each control reads and writes through the hooks the brain gives it (ports.SettingsHooks), so the arm that keeps a value stays its only keeper. The menus keep
the quick actions; this window is where the lasting choices live."""
from __future__ import annotations

from PySide6.QtCore import QObject

from ...ports import SettingsHooks


class SettingsArm(QObject):
    def __init__(self, hooks: SettingsHooks, parent_window=lambda: None):
        super().__init__()
        self._hooks = hooks
        self._parent = parent_window
        self._window = None

    def open(self, page: str = "general", part: str = ""):
        """Show the window (one only, built the first time it is asked for, so nothing costs anything before) at a category, and at one part of it when asked."""
        if self._window is None:
            from .window import SettingsWindow
            self._window = SettingsWindow(self._hooks)
            parent = self._parent()
            if parent is not None and parent.isVisible():
                centre = parent.frameGeometry().center()
                self._window.move(centre.x() - self._window.width() // 2, centre.y() - self._window.height() // 2)      # (the workspace keeps it inside the screen)
        self._window.select(page)
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()
        if part:
            self._window.show_part(part)

    def ask_reset(self, parent=None) -> None:
        """The menu's "reset preferences": the same question, the same reset as on the Genel page."""
        from .pages import confirm_reset
        if self._hooks.reset is not None and confirm_reset(parent or self._parent()):
            self._hooks.reset()
            self.refresh()

    def show_phone(self, row: str, serial: str):
        """The per-phone row of this name turns to this phone (its setting was just changed)."""
        if self._window is not None:
            self._window.show_phone(row, serial)

    def refresh(self):
        """Something the window shows has changed elsewhere (a phone connected, a check ended): read again if it is open."""
        if self._window is not None and self._window.isVisible():
            self._window.refresh()

    def shutdown(self):
        if self._window is not None:
            self._window.close()


__all__ = ["SettingsArm"]
