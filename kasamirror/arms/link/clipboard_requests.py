# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The phone's clipboard text, read or written only when asked."""
from __future__ import annotations

from typing import Callable

from .requests import Requests

READ, WRITE, STAMP = 0, 1, 2
DONE, NO_TEXT = 0, 1


class ClipboardRequests:
    def __init__(self, requests: Requests, send: Callable[[int, int, str], bool]):
        self._requests = requests
        self._send = send

    def read(self) -> "str | None":
        """The text on the phone's clipboard ("" when there is none), or None when the phone did not say."""
        reply = self._requests.ask(lambda number: self._send(number, READ, ""))
        if not reply or reply[1] not in (DONE, NO_TEXT):
            return None
        return reply[2] if reply[1] == DONE else ""

    def stamp(self) -> "str | None":
        """When the phone's clipboard was last written (changes also when the same text is copied again), or None."""
        reply = self._requests.ask(lambda number: self._send(number, STAMP, ""))
        return reply[2] if reply and reply[1] == DONE else None

    def write(self, text: str) -> bool:
        reply = self._requests.ask(lambda number: self._send(number, WRITE, text))
        return bool(reply) and reply[1] == DONE
