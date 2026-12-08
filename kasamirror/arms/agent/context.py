# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What every command of an agent shares: the things it may look at (windows, phones), short names for windows and controls."""
from __future__ import annotations

import itertools
import threading
import weakref
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget

from ...host import agent_wire as wire


class Bridge(QObject):
    """Runs a function on the program's main thread for a connection's own thread and brings the answer back."""
    job = Signal(object)

    def __init__(self):
        super().__init__()
        self.job.connect(self._run, Qt.ConnectionType.QueuedConnection)

    @staticmethod
    def _run(j):
        try:
            j["result"] = j["fn"]()
        except Exception as e:                                     # noqa: BLE001
            j["error"] = e
        j["ev"].set()

    def post(self, fn) -> None:
        """The same without waiting for it."""
        self.job.emit({"fn": fn, "ev": threading.Event()})

    def call(self, fn, timeout: float):
        j = {"fn": fn, "ev": threading.Event()}
        self.job.emit(j)
        if not j["ev"].wait(timeout):
            raise TimeoutError("timeout")
        if "error" in j:
            raise j["error"]
        return j.get("result")


class Shared:
    """One per program run."""
    def __init__(self, host, out: Path):
        self.host, self.out = host, out
        self.bridge = Bridge()
        self.glow = None                                  # set by the arm: lights the window an agent works in
        self.pressed: dict[str, bool] = {}                # serial -> a finger is down (the stop switch lifts it)
        self.stopped_epoch = 0                            # grows with every stop: a command that started before it ends early
        self._refs: dict[str, weakref.ref] = {}
        self._ref_n = itertools.count(1)
        self._win_ids: dict[int, str] = {}
        self._win_n = itertools.count(1)

    def ref_for(self, obj) -> str:
        r = f"e{next(self._ref_n)}"
        self._refs[r] = weakref.ref(obj)
        if len(self._refs) > 6000:
            for k in list(self._refs)[:2000]:
                self._refs.pop(k, None)
        return r

    def obj_of(self, ref: str):
        o = self._refs.get(ref, lambda: None)()
        if o is None:
            raise KeyError("unknown_or_expired_ref")
        return o

    def win_id(self, w: QWidget) -> str:
        key = id(w)
        if key not in self._win_ids:
            self._win_ids[key] = f"w{next(self._win_n)}"
        return self._win_ids[key]


class Call:
    """One command of one agent."""
    def __init__(self, shared: Shared, owner="cli", inline: bool = False, who=None):
        self.s = shared
        self.owner = owner                                # which agent: its lasting connection, or "cli" for single commands
        self.inline = inline                              # it takes pictures in the answer itself
        self.who = owner if who is None else who          # whose pictures these are (single commands are told apart by the process that gave them)

    @property
    def host(self):
        return self.s.host

    def windows(self) -> list[QWidget]:
        """The program's open windows."""
        out = []
        for w in QApplication.topLevelWidgets():
            if not w.isWindow() or (not w.isVisible() and not w.isMinimized()):
                continue
            if w.windowTitle() == "" and w.width() < 40:
                continue
            if w.property("kasa_agent_overlay"):               # the glow border itself
                continue
            out.append(w)
        return out

    def window(self, wid: str) -> QWidget:
        for w in self.windows():
            if self.s.win_id(w) == wid:
                return w
        raise PermissionError(wire.OUT_OF_SCOPE)

    def scoped(self, obj) -> QWidget:
        """The widget `obj` must lie in one of the program's open windows."""
        if obj.window() not in self.windows():
            raise PermissionError(wire.OUT_OF_SCOPE)
        return obj

    def phone(self, serial: str):
        phones = self.host.phones()
        if serial not in phones:
            raise KeyError("no_such_phone")
        return phones[serial]

    def touch(self, widget) -> None:
        """Tell the glow that this window is being used by an agent now."""
        if self.s.glow is not None and widget is not None:
            self.s.glow.touch(widget.window(), self.owner)
