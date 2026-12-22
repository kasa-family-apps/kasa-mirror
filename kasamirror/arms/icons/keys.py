# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A key drawn in KEIS: the same QToolButton as before (its action, its balloon, its accessible name, its click, the keyboard shortcut of the action, no keyboard
focus), only drawn as a KEIS key. It follows the Windows light and dark look, the text size and the screen scale (the key is drawn in whole device pixels)."""
from __future__ import annotations

from ...ports import balloons

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QToolButton

from .surface import KEY, key_pixmap
from .symbols import symbol_of
from .tones import theme_of_app


def px(value: int) -> int:
    """Logical pixels at the text size Windows has (the application font relative to 9 pt, never below 1): the same rule as everywhere else in the program."""
    return round(value * max(1.0, QApplication.font().pointSizeF() / 9.0))


class KeyButton(QToolButton):
    """`symbol` is the KEIS symbol of the action's icon, `symbol_off` the one shown while a switch is off (the speaker with a cross). `plain`: a switch whose symbol shows its state
    (it is never drawn sunken)."""

    def __init__(self, symbol: str, symbol_off: str | None = None, plain: bool = False, key: int = KEY, focusable: bool = False):
        """`key`: the key's size at 100 % (a smaller key for a card corner). `focusable`: the key can be reached with the Tab key (the tool bar keys keep the keyboard on the picture; the
        keys of a window with cards do not)."""
        super().__init__()
        self._symbol, self._symbol_off, self._plain, self._key = symbol, symbol_off, plain, key
        self.setAutoRaise(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if focusable else Qt.FocusPolicy.NoFocus)          # (tool bar: keep keyboard focus on the picture)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def fit_height(self, height: int) -> None:
        """The key becomes `height` logical pixels square (a key that stands beside an ordinary button is made as tall as that button)."""
        key = height / max(1.0, QApplication.font().pointSizeF() / 9.0)
        if height > 0 and px(key) != self.width():
            self._key = key
            self.setFixedSize(height, height)
            self.updateGeometry()
            self.update()

    # ---- what is shown -------------------------------------------------------------------------------------------

    def set_symbol(self, symbol: str) -> None:
        """A key without a QAction of its own that shows its state by another symbol (the Control Center's speaker)."""
        if symbol != self._symbol:
            self._symbol = symbol
            self.update()

    def symbol(self) -> str:
        act = self.defaultAction()
        if self._symbol_off and act is not None and act.isCheckable() and not act.isChecked():
            return self._symbol_off
        return self._symbol

    def active(self) -> bool:
        """A switch that is on (and does not show its state by its symbol) is drawn sunken with the lit bar."""
        return bool(self.isCheckable() and self.isChecked() and not self._plain)

    def state(self) -> str:
        if not self.isEnabled():
            return "disabled"
        if self.isDown():
            return "pressed"
        if self.active():
            return "active"
        if self.underMouse():
            return "hover"
        return "normal"

    def device_size(self) -> int:
        return max(8, round(px(self._key) * self.devicePixelRatioF()))

    # ---- size and painting ---------------------------------------------------------------------------------------

    def sizeHint(self) -> QSize:                                # noqa: N802 (Qt name)
        return QSize(px(self._key), px(self._key))

    def minimumSizeHint(self) -> QSize:                         # noqa: N802
        return self.sizeHint()

    def paintEvent(self, _event):                               # noqa: N802
        dpr = self.devicePixelRatioF()
        n = self.device_size()
        pm = key_pixmap(n, dpr, self.symbol(), theme_of_app(), self.state())
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawPixmap((self.width() * dpr - n) / 2 / dpr, (self.height() * dpr - n) / 2 / dpr, pm)         # centred in whole device pixels
        if self.hasFocus():                                         # a key that can be reached with Tab shows where the focus is
            p.setPen(QPen(self.palette().color(QPalette.ColorRole.Link), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()

    def changeEvent(self, event):                               # noqa: N802
        super().changeEvent(event)
        self.update()


def symbol_for(icon_name: str) -> str | None:
    return symbol_of(icon_name) if icon_name else None


class PairKey(KeyButton):
    """One key for two opposite actions (Start / Stop): it shows the KEIS symbol and the balloon of the action that can be used now and runs it. While the second one (Stop) is the one
    that can be used, a recording runs: the key is drawn sunken with a lit bar and the red square, so the state does not rest on colour alone."""

    def __init__(self, first, second, first_symbol: str, second_symbol: str):
        super().__init__(first_symbol)
        self._first, self._second = first, second
        self._first_symbol, self._second_symbol = first_symbol, second_symbol
        first.changed.connect(self.refresh)
        second.changed.connect(self.refresh)
        self.clicked.connect(self._run)
        self.refresh()

    def _active(self):
        return self._second if (self._second.isEnabled() and not self._first.isEnabled()) else self._first

    def symbol(self) -> str:
        return self._second_symbol if self._active() is self._second else self._first_symbol

    def active(self) -> bool:
        return self._active() is self._second            # recording: the Stop key

    def refresh(self):
        a = self._active()
        balloons.say(self, a.toolTip())
        self.setAccessibleName(a.text().replace("&", ""))
        self.setEnabled(a.isEnabled())

    def _run(self):
        a = self._active()
        if a.isEnabled():
            a.trigger()
