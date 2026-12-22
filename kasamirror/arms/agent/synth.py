# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Key and mouse events made inside the program and handed straight to a widget (Qt's own event delivery). Nothing touches the system's input queue: the real mouse and
keyboard are not used and not moved, and the person's own input is never mistaken for these (they are not "spontaneous" events). Our own small version of what Qt's test
module offers, so that module need not be shipped."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget


def key_click(widget: QWidget, key: int, mods=Qt.KeyboardModifier.NoModifier, text: str = "") -> None:
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(widget, QKeyEvent(kind, key, mods, text))


def key_text(key: int, mods) -> str:
    """The character a key writes, as a real key press carries it. None for a key with Ctrl or Alt, for a key that writes nothing, and for a digit or a sign with Shift (which sign that is
    depends on the keyboard's language)."""
    code, shift = int(key), bool(mods & Qt.KeyboardModifier.ShiftModifier)
    if not 0x20 <= code < 0x7F or mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
        return ""
    char = chr(code)
    if char.isalpha():
        return char if shift else char.lower()
    return "" if shift and char != " " else char


def type_text(widget: QWidget, text: str) -> None:
    for ch in text:
        key_click(widget, ord(ch.upper()) if ch.isalnum() else Qt.Key.Key_unknown, Qt.KeyboardModifier.NoModifier, ch)


def mouse_click(widget: QWidget, pos: QPoint) -> None:
    local, glob = QPointF(pos), QPointF(widget.mapToGlobal(pos))
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        buttons = Qt.MouseButton.LeftButton if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
        QApplication.sendEvent(widget, QMouseEvent(kind, local, glob, Qt.MouseButton.LeftButton, buttons, Qt.KeyboardModifier.NoModifier))
