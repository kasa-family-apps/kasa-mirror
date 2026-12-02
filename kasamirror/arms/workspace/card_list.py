# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The list of device cards. In the free space under the cards it paints the engraved logo: centred in that space,
as large as fits (never stretched), smaller when the window shrinks, gone when the cards leave too little room.
It only paints; clicks, selection and scrolling are the list's own."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QApplication, QListWidget

from ...ports import looks
from .engrave import engraved

MARGIN = 18          # space kept between the last card, the window edge and the logo
MIN_LOGO = 110       # smaller than this (its longer side) it would only be a smudge: hide it
MAX_LOGO = 380
SHARE = (0.84, 0.92)   # at most this share of the free width / height: big, but with air around it


class CardList(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._scaled = None          # (key, picture): the engraving scaled to the current size

    def logo_rect(self) -> QRect | None:
        """Where the logo is drawn (viewport coordinates), or None when there is no room."""
        view = self.viewport().rect()
        top = 0
        if self.count():
            last = self.visualItemRect(self.item(self.count() - 1))
            top = last.bottom() + self.spacing() + MARGIN
        free = QRect(0, top, view.width(), view.height() - top - MARGIN)
        picture = engraved(True)                      # same proportions for every theme
        aspect = picture.width() / picture.height()
        height = min(free.height() * SHARE[1], free.width() * SHARE[0] / aspect, MAX_LOGO / max(1.0, aspect))
        width = int(height * aspect)
        height = int(height)
        if max(width, height) < MIN_LOGO:
            return None
        return QRect(free.center().x() - width // 2, free.top() + (free.height() - height) // 2, width, height)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        if not self.selectedItems():                 # Tab into the list: the first usable card is selected, so the focus is visible
            for i in range(self.count()):
                if self.item(i).flags() & Qt.ItemFlag.ItemIsEnabled:
                    self.item(i).setSelected(True)
                    break

    def refresh(self):
        """The theme changed: draw the logo again with the new colours."""
        self._scaled = None
        self.viewport().update()

    def _picture(self, width: int, height: int, dark: bool, dpr: float):
        key = (width, height, dark, dpr)
        if self._scaled is None or self._scaled[0] != key:
            source = engraved(dark)
            if looks.engraving is not None:                      # a theme's own light on the cut
                source = looks.engraving(source)
            picture = source.scaled(max(1, round(width * dpr)), max(1, round(height * dpr)),
                                                  Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            picture.setDevicePixelRatio(dpr)
            self._scaled = (key, picture)
        return self._scaled[1]

    def paintEvent(self, event):
        rect = self.logo_rect()
        if rect is not None:
            dark = QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(rect.topLeft(), self._picture(rect.width(), rect.height(), dark, self.devicePixelRatioF()))
            painter.end()
        super().paintEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.viewport().update()
