# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Questions to the phone's helper about its two rotation settings."""
from __future__ import annotations

from typing import Callable

from .requests import TIMEOUT, Requests

READ, WRITE = 0, 1
DONE = 0


class RotationRequests:
    def __init__(self, send: Callable[[int, int, int, int, int], bool], timeout: float = TIMEOUT, requests: Requests | None = None):
        """`send(request, op, key, value, expected)` puts a question on the connection and says whether there is one. `requests`: the connection's one numbering and
        waiting place, shared with its other questions."""
        self._send = send
        self.requests = requests if requests is not None else Requests(timeout)

    def rows(self):
        """((value, revision), (value, revision)) of automatic rotation and the angle, or None."""
        reply = self._ask(READ, 0, 0, -1)
        return reply[2] if reply and reply[1] == DONE else None

    def put(self, index: int, value: str, expected: tuple):
        """Write `value` into row `index` only if it is still `expected` (value, revision): (written, rows after), or None when no answer came."""
        revision = expected[1]
        reply = self._ask(WRITE, index, int(value), int(revision) if revision else -1)
        return (reply[1] == DONE, reply[2]) if reply else None

    def _ask(self, op: int, key: int, value: int, expected: int):
        return self.requests.ask(lambda request: self._send(request, op, key, value, expected))

    def answer(self, payload) -> None:
        self.requests.answer(payload[0], payload)

    def drop(self) -> None:
        self.requests.drop()
