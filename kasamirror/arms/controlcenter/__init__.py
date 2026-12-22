# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Control Center arm (KONTROL-MERKEZI-01): the working console in the empty multi view. It reaches the phones only through ports.ControlSource (the workspace implements it) and
every setting only through ports.SettingsHooks (the same hooks the menus and the Settings window use); it imports no other arm. The workspace shows the widget; the brain connects them.

  center    the console: who is the target, what a key does, what is read again, one or two columns
  sections  its panels: header, devices, actions, magnetic window effects, general tools, result
  widgets   its small parts: panel, segmented choice, KEIS key with words, level, theme swatch"""
from __future__ import annotations

from ...ports import ControlSource, SettingsHooks
from .center import ControlCenter


class ControlCenterArm:
    def __init__(self, source: ControlSource, hooks: SettingsHooks):
        self._source, self._hooks = source, hooks
        self._widgets: list[ControlCenter] = []

    def create(self, parent=None) -> ControlCenter:
        """The widget for the multi view (the workspace calls this when the multi view is built)."""
        widget = ControlCenter(self._source, self._hooks, parent)
        self._widgets.append(widget)
        return widget

    def refresh(self) -> None:
        """A setting changed somewhere: what the Control Center shows is read again (only while it is on screen; it reads once more when it appears)."""
        for widget in self._widgets:
            try:
                if widget.isVisible():
                    widget.refresh()
            except RuntimeError:                                # (the window that held it is gone)
                self._widgets.remove(widget)


__all__ = ["ControlCenterArm"]
