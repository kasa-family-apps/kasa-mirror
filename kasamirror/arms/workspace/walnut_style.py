# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The shapes of Retro Walnut 98: the square mechanical shapes of the metal style (titanium_style.py), on other materials. Keys, headers and scroll thumbs are brass; panels, cards
and tabs are walnut with edges cut in wood; menus, fields, lists and scroll tracks are warm recesses of burnt walnut with a brass lip (never grey). A main button is brass too and says it is the main one by a turquoise bar. Only the places
where the materials differ are written here."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRect
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPalette
from PySide6.QtWidgets import QStyle

from ...ports import icons
from . import walnut, walnut_wood
from .titanium_style import TitaniumStyle

_R = QPalette.ColorRole
WOOD = "walnutwood"            # the edges of a wooden panel (tones.KEY_PALETTE); the brass edges are the look's own "walnut"
WINDOW = "#3a2316"


class WalnutStyle(TitaniumStyle):
    accent_words = _R.ButtonText

    def _recess(self, p, rect: QRect):
        """The floor of a recess: warm at the upper left, deeper at the lower right, with a soft shadow under the lower and right rim."""
        if rect.width() < 2 or rect.height() < 2:
            return
        g = QLinearGradient(QPointF(rect.left(), rect.top()), QPointF(rect.right(), rect.bottom()))
        for at, colour in ((0.0, walnut.FLOOR_LIT), (0.35, walnut.FLOOR), (0.75, walnut.FLOOR), (1.0, walnut.FLOOR_DEEP)):
            g.setColorAt(at, QColor(colour))
        p.fillRect(rect, QBrush(g))
        p.fillRect(rect.left(), rect.bottom() - 1, rect.width(), 2, QColor(10, 4, 0, 60))
        p.fillRect(rect.right() - 1, rect.top(), 2, rect.height(), QColor(10, 4, 0, 60))

    def _lip(self, p, rect: QRect) -> QRect:
        """The thin brass lip around a recess (lit at the upper left, shaded at the lower right); returns the rectangle inside it."""
        for colour, area in ((walnut.LIP_LIT, QRect(rect.left(), rect.top(), rect.width() - 1, 1)), (walnut.LIP_LIT, QRect(rect.left(), rect.top() + 1, 1, rect.height() - 2)),
                             (walnut.LIP_SHADE, QRect(rect.left(), rect.bottom(), rect.width(), 1)), (walnut.LIP_SHADE, QRect(rect.right(), rect.top(), 1, rect.height() - 1))):
            p.fillRect(area, QColor(colour))
        return rect.adjusted(1, 1, -1, -1)

    def _panel_bevel(self, p, rect: QRect, palette, sunken: bool = False, face=None, outline: bool = False, depth: int = 2) -> QRect:
        if isinstance(face, QColor) and face.name() == walnut.FLOOR:          # a field, a pressed-in row, a progress track: a recess with its brass lip
            inner = self._lip(p, rect)
            self._recess(p, inner)
            return inner.adjusted(1, 1, -1, -1)
        inner = icons.bevel(p, rect, sunken, None, outline, depth, WOOD)
        if face is not None:                                   # wood and graphite are satin: the light lies much more quietly on them than on brass
            p.fillRect(inner, QColor(face) if isinstance(face, str) else face)
            icons.shine(p, inner, sunken, 0.45 if sunken else 0.16)
        return inner

    def _accent_button(self, p, option, rect: QRect, down: bool, hover: bool, flat: bool):
        pal = option.palette
        inner = self._bevel(p, rect, pal, down, self._face(pal, down, hover, False), outline=not flat, depth=1 if flat else 2)
        p.fillRect(inner.left() + 2, inner.bottom() - 4, inner.width() - 4, 3, pal.color(_R.Highlight))

    def _focus_colour(self, name: str, palette):
        return palette.color(_R.ButtonText if name in ("primary", "dir") else _R.WindowText)

    def _menu_face(self, p, rect: QRect):
        self._recess(p, rect)

    def drawPrimitive(self, element, option, painter, widget=None):                    # noqa: N802
        super().drawPrimitive(element, option, painter, widget)
        if element == QStyle.PrimitiveElement.PE_PanelMenu:                  # the brass lip inside the menu's dark outline
            self._lip(painter, option.rect.adjusted(1, 1, -1, -1))

    def _card_face(self, p, rect: QRect, palette, selected: bool) -> QRect:
        return self._panel_bevel(p, rect, palette, False, walnut_wood.face(WINDOW, 24 if selected else 12))

    def _tab_face(self, palette, hover: bool):
        return walnut_wood.face(WINDOW, 10 if hover else -62)

    def _tab_light(self, painter, r: QRect):
        icons.shine(painter, r, False, 0.16)

    def _groove_face(self):
        return walnut_wood.face(walnut.FLOOR_DEEP, -48)                 # the track is the same walnut, lying deeper
