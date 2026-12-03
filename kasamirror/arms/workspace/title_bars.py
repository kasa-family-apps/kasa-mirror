# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A theme may give Windows' own title bar its colours (every window of the program: the main window, a phone's own window, Settings, the file window, the dialogs). Only the colours:
Windows still draws the bar and its buttons and manages the window, so moving, snapping, the magnet and the keyboard work as always. A window that was never coloured is never
touched, so the original looks keep exactly Windows' own bar."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication, QWidget

from ...host import windows
from ...ports import resizing
from .window_place import TITLED


class TitleBars(QObject):
    def __init__(self, app: QApplication):
        super().__init__(app)
        self._colors: tuple[str, str] | None = None
        self._listening = False
        resizing.changed.connect(self._edge)

    def _edge(self, held: bool) -> None:
        """While an edge is held no window is being shown: the watcher (called for every event of the program) rests, and is back when the edge is let go."""
        if self._listening:
            app = QApplication.instance()
            app.removeEventFilter(self) if held else app.installEventFilter(self)

    def wear(self, colors: "tuple[str, str] | None") -> None:
        """The title bar colours of the theme in force (None: Windows' own)."""
        self._colors = colors
        app = QApplication.instance()
        if (colors is not None) != self._listening:                    # new windows are watched only while a theme colours them
            self._listening = colors is not None
            if self._listening:
                app.installEventFilter(self)
            else:
                app.removeEventFilter(self)
        for widget in app.topLevelWidgets():
            if widget.isVisible() or widget.property("kasaCaption"):
                self._color(widget)

    def stop(self) -> None:
        """The program ends: nothing is watched any more (the colours the windows have stay)."""
        if self._listening:
            self._listening = False
            QApplication.instance().removeEventFilter(self)

    def eventFilter(self, watched, event):                             # noqa: N802 (Qt name)
        if event.type() == QEvent.Type.Show and isinstance(watched, QWidget) and watched.isWindow():
            self._color(watched)
        return False

    def _color(self, widget: QWidget) -> None:
        if widget.windowType() not in TITLED or widget.windowFlags() & Qt.WindowType.FramelessWindowHint:
            return
        if self._colors is None:
            if widget.property("kasaCaption"):                          # give Windows' own colours back
                windows.set_title_bar_colors(int(widget.winId()), None, None)
                widget.setProperty("kasaCaption", False)
        elif windows.set_title_bar_colors(int(widget.winId()), *self._colors):
            widget.setProperty("kasaCaption", True)
