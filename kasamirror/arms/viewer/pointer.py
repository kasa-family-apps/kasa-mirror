# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The mouse used as a finger: click and drag, wheel, right click for back, middle click for home."""
from __future__ import annotations

from PySide6.QtCore import Qt

from ...host import android_keys
from ...ports import PhoneLinkPort


class PointerInput:
    def __init__(self, canvas, link: PhoneLinkPort):
        self._canvas = canvas           # needs: native_point(pos, clamp), setFocus()
        self._link = link
        self._touching = False

    def press(self, e):
        self._canvas.setFocus()
        if e.button() == Qt.MouseButton.LeftButton:
            point = self._canvas.native_point(e.position())
            if point:
                self._touching = True
                self._link.send_touch(0, *point)
        elif e.button() == Qt.MouseButton.RightButton:
            self._link.tap_key(android_keys.KEYCODE_BACK)
        elif e.button() == Qt.MouseButton.MiddleButton:
            self._link.tap_key(android_keys.KEYCODE_HOME)

    def move(self, e):
        if self._touching:
            point = self._canvas.native_point(e.position(), clamp=True)
            if point:
                self._link.send_touch(2, *point)

    def release(self, e):
        if self._touching and e.button() == Qt.MouseButton.LeftButton:
            self._touching = False
            point = self._canvas.native_point(e.position(), clamp=True)
            if point:
                self._link.send_touch(1, *point)

    def wheel(self, e):
        point = self._canvas.native_point(e.position())
        if point:
            d = e.angleDelta()
            self._link.send_scroll(*point, d.x() / 120.0, d.y() / 120.0)
