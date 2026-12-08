# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Only one KASA Mirror at a time: a second launch brings the first window forward instead of opening another.
Windows' own named mutex and event do the work (no socket is opened, and Qt's network library is not needed)."""
from __future__ import annotations

import os
import threading
from typing import Callable

from PySide6.QtCore import QObject, Signal

from ..host import windows

NAME = "KASA.Mirror.single-instance" + os.environ.get("KASA_MIRROR_INSTANCE_SUFFIX", "")      # the suffix lets an isolated test copy run next to the real app


class _Signal(QObject):
    arrived = Signal()


class InstanceGuard:
    def __init__(self):
        self._handles = None                      # (mutex, event) of the first instance, kept until the process ends
        self._signal = _Signal()

    def hand_over_to_running_instance(self, raise_it: bool = True) -> bool:
        """If KASA Mirror is already open, ask that window to come forward and report True. Otherwise this process becomes the owner of the name."""
        running, handles = windows.claim_instance(NAME)
        if running:
            if raise_it:                          # (not for a start an agent asked for: the person keeps the keyboard)
                windows.signal_instance(NAME)     # a failed signal only means the window is not raised; the second program still must not open
            return True
        self._handles = handles
        return False

    def listen(self, on_second_launch: Callable[[], None]):
        if self._handles is None:
            return
        self._signal.arrived.connect(on_second_launch)           # the signal is queued into the Qt thread
        event = self._handles[1]

        def wait():
            while windows.wait_for_signal(event):
                self._signal.arrived.emit()

        threading.Thread(target=wait, name="instance-signal", daemon=True).start()
