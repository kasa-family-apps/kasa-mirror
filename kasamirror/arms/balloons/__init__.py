# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Balloons arm: the one place that shows an explanation balloon, for every window of the program. Its control centre is BalloonsArm (it answers every request for a tooltip,
follows the language for the balloons given by key); bubble.py draws the bubble and says what gets one. Other arms reach it only through ports.balloons."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QTabBar, QWidget

from ...ports import balloons, texts, tr
from .bubble import Balloon, wanted


class BalloonsArm(QObject):
    """Installed on the application: every request for a tooltip is answered here."""

    def __init__(self, app):
        super().__init__(app)
        self.balloon: Balloon | None = None
        self._of = None
        self._app = app
        app.installEventFilter(self)
        balloons.provide(self)
        texts.changed.connect(self._retranslate)

    def _retranslate(self) -> None:
        """The balloons given by key are written again in the new language."""
        for widget in self._app.allWidgets():
            key = widget.property("balloon_key")
            if key:
                widget.setToolTip(tr(key, **(widget.property("balloon_values") or {})))
        self.hide_now()

    def show_now(self, widget: QWidget, over: QRect, text: str) -> None:
        if self.balloon is None:
            self.balloon = Balloon()
        self.balloon.setFont(widget.window().font())
        self.balloon.setPalette(widget.window().palette())
        self._of = widget
        screen = widget.screen()
        self.balloon.show_for(text, over, screen.availableGeometry() if screen is not None else over.adjusted(-400, -400, 400, 400))

    def hide_now(self) -> None:
        if self.balloon is not None:
            self.balloon.hide()

    def shutdown(self) -> None:
        """The program ends: nothing is watched any more and the bubble goes."""
        self._app.removeEventFilter(self)
        texts.changed.disconnect(self._retranslate)
        self.hide_now()
        self.balloon = None

    def eventFilter(self, watched, event):                      # noqa: N802 (Qt name)
        try:
            return self._filter(watched, event)
        except RuntimeError:                                     # (a window, or the bubble itself, is being taken apart)
            self.balloon = None
            return False

    def _filter(self, watched, event) -> bool:
        kind = event.type()
        if kind == QEvent.Type.ToolTip and isinstance(watched, QWidget):
            self._ask(watched, event)
            return True                                          # Windows' own tooltip is never shown
        if self.balloon is not None and self.balloon.isVisible() and kind in (QEvent.Type.Leave, QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress, QEvent.Type.Wheel,
                                                                              QEvent.Type.WindowDeactivate, QEvent.Type.Hide) and (watched is self._of or kind != QEvent.Type.Hide):
            if kind != QEvent.Type.Leave or watched is self._of:
                self.balloon.hide()
        return False

    def _ask(self, widget: QWidget, event) -> None:
        text, over = widget.toolTip(), None
        if isinstance(widget, QTabBar):
            index = widget.tabAt(event.pos())
            text = widget.tabToolTip(index) if index >= 0 else ""
            if index >= 0:
                rect = widget.tabRect(index)
                over = QRect(widget.mapToGlobal(rect.topLeft()), rect.size())
        text = text.strip()
        if not text or not wanted(widget):
            if self.balloon is not None:
                self.balloon.hide()
            return
        if over is None:
            over = QRect(widget.mapToGlobal(QPoint(0, 0)), widget.size())
        if self.balloon is None:
            self.balloon = Balloon()
        self.balloon.setFont(widget.window().font() if widget.window() is not None else self.balloon.font())
        self.balloon.setPalette(widget.window().palette())
        screen = widget.screen() if widget.screen() is not None else None
        free = screen.availableGeometry() if screen is not None else QRect(QCursor.pos(), over.size())
        self._of = widget
        self.balloon.show_for(text, over, free)


__all__ = ["BalloonsArm", "Balloon", "wanted"]
