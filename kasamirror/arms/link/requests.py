# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Questions to the phone's helper, each answered over the same connection the picture comes on: numbering, waiting, matching and giving up, for every kind of question."""
from __future__ import annotations

import itertools
import threading
from typing import Callable

TIMEOUT = 2.0                      # an answer takes milliseconds; after this the caller uses its other way


class Requests:
    def __init__(self, timeout: float = TIMEOUT):
        self._timeout = timeout
        self._numbers = itertools.count(1)
        self._lock = threading.Lock()
        self.waiting: dict[int, list] = {}              # request -> [event, answer]

    def ask(self, send: Callable[[int], bool], timeout: float | None = None):
        """`send(request)` puts the question on the connection and says whether there is one. Returns the answer, or None."""
        request = next(self._numbers) & 0x7FFFFFFF
        slot = [threading.Event(), None]
        with self._lock:
            self.waiting[request] = slot
        try:
            if not send(request):
                return None
            slot[0].wait(self._timeout if timeout is None else timeout)
            return slot[1]
        finally:
            with self._lock:
                self.waiting.pop(request, None)

    def answer(self, request: int, value) -> None:
        """An answer arrived (called on the connection's reading thread). One nobody waits for any more is dropped."""
        with self._lock:
            slot = self.waiting.get(request)
        if slot is not None:
            slot[1] = value
            slot[0].set()

    def drop(self) -> None:
        """The connection ended: every waiting question ends without an answer."""
        with self._lock:
            slots = list(self.waiting.values())
        for slot in slots:
            slot[0].set()
