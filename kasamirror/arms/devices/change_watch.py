# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Hears from adb the moment the list of connections changes."""
from __future__ import annotations

import threading
from typing import Callable

from ...host import adb

RETRY = 10.0                                       # seconds before asking again when adb ended the report (server gone, or an adb that cannot report changes)


class ChangeWatch:
    """Keeps `adb track-devices` open and calls `changed` whenever it says something. Nothing is read out of what it says: the tracker reads the list its own way.
    The tracker's regular reading stays, so an adb without this report only costs the wait it always cost. It ends only its own adb process, never the adb server."""

    def __init__(self, changed: Callable[[], None]):
        self._changed = changed
        self._stop = threading.Event()
        self._proc = None
        self._thread = threading.Thread(target=self._loop, name="device-changes", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._end()

    def _end(self):
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass

    def _loop(self):
        while not self._stop.is_set():
            try:
                if not adb.server_listening():                 # no server (yet): `track-devices` would start one of its own; the tracker starts the server, from one place, and this waits
                    self._stop.wait(RETRY)
                    continue
                self._proc = adb.popen_raw(["track-devices"], stdout=True)
                if self._stop.is_set():                        # stopped while it was being started
                    self._end()
                with self._proc.stdout as report:
                    while report.read1(4096):
                        self._changed()
                self._proc.wait()
            except Exception:                                  # no usable adb at the moment: the regular reading says so itself
                pass
            self._stop.wait(RETRY)
