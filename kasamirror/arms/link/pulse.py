# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Is the phone still there? A still screen sends nothing, and so does a connection that was dropped without an error. After a short silence the phone is asked a
harmless question on the same connection; only its answer (or anything else from it) keeps the last picture current."""
from __future__ import annotations

import threading
import time
from typing import Callable

ASK_AFTER = 1.0          # seconds of silence before the question, and between two questions
LOST_AFTER = 2.5         # nothing heard for this long: the last picture no longer counts as the screen
_STEP = 0.25


class Pulse:
    def __init__(self, ask: Callable[[], None]):
        self._ask = ask
        self._heard = self._asked = 0.0
        self._ended = threading.Event()
        threading.Thread(target=self._run, name="pulse", daemon=True).start()

    def heard(self) -> None:
        """Something arrived from the phone (called on the connection's reading thread)."""
        self._heard = time.perf_counter()

    def alive(self) -> bool:
        return not self._ended.is_set() and time.perf_counter() - self._heard <= LOST_AFTER

    def stop(self) -> None:
        self._ended.set()

    def _run(self) -> None:
        while not self._ended.wait(_STEP):
            now = time.perf_counter()
            if now - self._heard >= ASK_AFTER and now - self._asked >= ASK_AFTER:
                self._asked = now
                self._ask()
