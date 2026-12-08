# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Questions about the phone's screen: one full-size picture of it, the controls on it, the apps it can start, and its screen timeout."""
from __future__ import annotations

from typing import Callable

from .requests import Requests

PICTURE_TIMEOUT = 4.0                          # the phone compresses a full screen in a fraction of a second; after this the adb command takes the picture
TREE_TIMEOUT = 8.0
READ, WRITE = 0, 1
DONE = 0


class ScreenRequests:
    def __init__(self, requests: Requests, send_picture: Callable[[int], bool], send_timeout: Callable[[int, int, int, int], bool], send_tree: Callable[[int], bool] = None, send_apps: Callable[[int], bool] = None):
        self._requests = requests
        self._send_picture = send_picture
        self._send_timeout = send_timeout
        self._send_tree = send_tree
        self._send_apps = send_apps

    def apps(self) -> str | None:
        """The launcher's apps as the phone's JSON text, or None."""
        reply = self._requests.ask(self._send_apps, TREE_TIMEOUT) if self._send_apps else None
        return reply[2] if reply and reply[1] == DONE else None

    def tree(self) -> str | None:
        """The controls of the window in front as the phone's JSON text, or None when they are not to be had."""
        reply = self._requests.ask(self._send_tree, TREE_TIMEOUT) if self._send_tree else None
        return reply[2] if reply and reply[1] == DONE else None

    def picture(self) -> bytes | None:
        """The screen as the phone's PNG, or None when it is not to be had this way."""
        reply = self._requests.ask(self._send_picture, PICTURE_TIMEOUT)
        return reply[2] if reply and reply[1] == DONE and reply[2] else None

    def timeout(self):
        """(milliseconds, the phone's serial number), or None."""
        reply = self._requests.ask(lambda number: self._send_timeout(number, READ, 0, -1))
        return (reply[2], reply[3]) if reply and reply[1] == DONE and reply[2] > 0 else None

    def set_timeout(self, value: int, expected: int | None = None):
        """Set it (only if it is still `expected`, when given): (written, milliseconds now, the phone's serial number), or None when no answer came."""
        reply = self._requests.ask(lambda number: self._send_timeout(number, WRITE, value, -1 if expected is None else expected))
        return (reply[1] == DONE, reply[2], reply[3]) if reply else None
