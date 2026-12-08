# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How big the menus are, in ONE place for every theme: the words (points, before the text size the user and Windows ask for), the height of the bar and of a row, and the room a click has.
Only sizes are changed; each theme keeps drawing its menus its own way."""
from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleFactory, QStyleOptionMenuItem

FONT_PT = 11.0          # the menu bar and the menus
MIN_ROW = 30            # logical pixels: the bar and every entry (separators keep their own height)
ROW_EXTRA_W = 16        # more room to the sides of an entry
TITLE_EXTRA_W = 8       # ... and of a title of the bar


def grow(element, option, size: QSize) -> QSize:
    if element == QStyle.ContentsType.CT_MenuBarItem:
        return QSize(size.width() + TITLE_EXTRA_W, max(size.height(), MIN_ROW))
    if element == QStyle.ContentsType.CT_MenuItem and not (isinstance(option, QStyleOptionMenuItem) and option.menuItemType == QStyleOptionMenuItem.MenuItemType.Separator and not option.text):
        return QSize(size.width() + ROW_EXTRA_W, max(size.height(), MIN_ROW))
    return size


class FusionMenus(QProxyStyle):
    """The plain looks (follow Windows, light, dark): Fusion as it is, with the menus at their size."""

    def __init__(self):
        super().__init__(QStyleFactory.create("Fusion"))

    def sizeFromContents(self, element, option, size, widget=None):                      # noqa: N802 (Qt name)
        return grow(element, option, super().sizeFromContents(element, option, size, widget))
