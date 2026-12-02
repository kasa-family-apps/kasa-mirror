# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The "Otomatik" resolution of a phone. It keeps the HIGHEST quality the computer can carry:

  * the starting point is the phone's own size (Full); the phone is asked for less only when it is of no use on screen (more than 2.9 times the pixels of
    the picture shown, a step the eye cannot see) or when the computer cannot keep up (the delay inside the program stays high, or the whole computer is busy);
  * when the computer has room again (low delay, low load, for a good while) the quality goes up again, one step at a time; a step that overloaded it is
    not tried again for three minutes;
  * a bigger picture (zoom, bigger window) that would otherwise be stretched is served at once;
  * a change needs patience (going down for the size 8 s, for the load 6 s, going up for the load 30 s), is never more often than every 10 s, and the
    connection of that one phone is the only thing that restarts (a short pause of the picture); the last cap that worked is remembered per phone.

The sizes are the same four the menu offers (960, 1280, 1920 or the phone's own size). It does nothing until the user chooses Otomatik for the phone, and a
fixed choice switches it off."""
from __future__ import annotations

import time
from collections import deque

from PySide6.QtCore import QObject, QTimer

from ...host import device_prefs, sysload
from ...ports import PhoneLinkPort

STEPS = (960, 1280, 1920, 0)       # the longest side asked for, smallest first; 0 = the phone's own size. The index is the "quality level" 0..3
TOP = len(STEPS) - 1
USEFUL_OVERSAMPLE = 2.9            # more than this many times the pixels (per side) of the picture shown cannot be seen (a picture up to 662 px asks for 1920)
MIN_OVERSAMPLE = 1.0               # fewer would be a stretched picture
LAG_HIGH_MS = 80.0                 # the delay inside the program above which the computer is struggling
LAG_OK_MS = 30.0
CPU_BUSY = 0.90                    # the whole computer
CPU_OK = 0.65
DOWN_SIZE_AFTER = 8                # polls (1 s each) a smaller size must be wanted before the switch
DOWN_LOAD_AFTER = 6
UP_LOAD_AFTER = 30
MIN_GAP_S = 10.0                   # no two switches closer than this (a size need that grew is the one exception)
SETTLE_S = 5.0                     # after a switch the numbers of the reconnection are not counted
HOLD_S = 180.0                     # a step up that overloaded the computer is not tried again for this long
POLL_MS = 1000
PREF_CAP = "auto_cap"              # per phone: the highest level the computer carried last time


def level_of(max_size: int) -> int:
    return STEPS.index(max_size) if max_size in STEPS else TOP


def level_for(shown_longest_px: float, native_longest_px: int, oversample: float) -> int:
    """The lowest level whose stream has at least `oversample` times the pixels of the picture shown; the phone's own size when none has."""
    need = shown_longest_px * oversample
    for i, step in enumerate(STEPS[:-1]):
        if step >= need:
            return TOP if native_longest_px and step >= native_longest_px else i
    return TOP


def wanted(shown_longest_px: float, native_longest_px: int) -> int:
    """Only for the size: the longest side to ask for (the useful cap). Also the first guess before any picture exists."""
    return STEPS[level_for(shown_longest_px, native_longest_px, USEFUL_OVERSAMPLE)]


class AutoQuality(QObject):
    """One per phone. Does nothing until activated (the user chose Otomatik for this phone)."""

    def __init__(self, link: PhoneLinkPort, canvas, clock=time.monotonic, load=sysload.cpu_fraction):
        super().__init__(canvas)
        self._link = link
        self._canvas = canvas
        self._clock = clock
        self._load = load
        self._cur = TOP                      # the level the connection has now
        self._cap = TOP                      # the highest level the computer is allowed to carry (the load decides)
        self._pending = TOP
        self._count = 0
        self._true = 0                       # the phone's own longest side, once seen (a downscaled stream does not tell it)
        self._lags: deque[float] = deque(maxlen=8)
        self._cpu: deque[float] = deque(maxlen=8)
        self._calm = 0                       # consecutive polls that were comfortable
        self._hold_until = 0.0
        self._last_switch = -1e9
        self._settle_until = 0.0
        self.log: list[tuple[float, str, int]] = []        # (time, why, the max_size asked for): what it decided, for the tests and for diagnosis
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self.poll)
        stats = getattr(link, "stats", None)
        if stats is not None:
            stats.connect(self._on_stats)

    @property
    def active(self) -> bool:
        return self._timer.isActive()

    @property
    def level(self) -> int:
        return self._cur

    def activate(self, start_size: int):
        """`start_size`: what the connection starts (or restarts) with. The watching begins; the cap starts where it worked last time."""
        self._cur = self._pending = level_of(start_size)
        saved = device_prefs.get(getattr(self._link, "serial", ""), PREF_CAP, "")
        self._cap = int(saved) if saved.isdigit() and 0 <= int(saved) <= TOP else TOP
        self._count = self._calm = 0
        self._lags.clear()
        self._cpu.clear()
        self._settle_until = self._clock() + SETTLE_S
        self._link.set_max_size(STEPS[self._cur])
        self._load()                          # the first reading only sets the reference
        self._timer.start()

    def deactivate(self):
        self._timer.stop()

    def _on_stats(self, _fps: float, lag_ms: float):
        if self._timer.isActive() and self._clock() >= self._settle_until:
            self._lags.append(float(lag_ms))

    def _switch(self, level: int, why: str):
        now = self._clock()
        self._cur = self._pending = level
        self._count = 0
        self._last_switch = now
        self._settle_until = now + SETTLE_S
        self._lags.clear()
        self._cpu.clear()
        self._calm = 0
        self.log.append((now, why, STEPS[level]))
        self._link.set_max_size(STEPS[level])            # only this phone's connection restarts

    def poll(self):
        c = self._canvas
        if not c.isVisible():
            return
        now = self._clock()
        cpu = self._load()
        if cpu is not None and now >= self._settle_until:
            self._cpu.append(cpu)
        pw, ph = c.picture_size()
        nw, nh = c.native_size()
        if not (pw and nw):
            return
        stream = max(nw, nh)
        if self._cur == TOP or stream < STEPS[self._cur]:
            self._true = stream                  # the stream is the phone's own size (or the phone is smaller than what was asked for)
        shown = max(pw, ph) * c.devicePixelRatioF()
        cap_size = level_for(shown, self._true, USEFUL_OVERSAMPLE)     # more than this cannot be seen
        need = level_for(shown, self._true, MIN_OVERSAMPLE)            # less than this would be stretched
        # --- the computer: struggling, or comfortable?
        recent = list(self._lags)[-6:]
        lag = sum(recent) / len(recent) if len(recent) >= 6 else None
        busy = sum(self._cpu) / len(self._cpu) if len(self._cpu) >= 6 else None
        struggling = lag is not None and (lag > LAG_HIGH_MS or (busy is not None and busy > CPU_BUSY and lag > LAG_HIGH_MS / 2))
        comfortable = lag is not None and len(self._lags) >= 8 and lag < LAG_OK_MS and (busy is None or busy < CPU_OK)
        if struggling:
            self._calm = 0
            if self._cur > 0:
                lower = self._cur - 1
                self._count_toward(lower, DOWN_LOAD_AFTER, "the computer is struggling")
                if self._cur == lower:                    # the switch has happened: this is the most the computer carries for now
                    self._cap = min(self._cap, lower)
                    self._hold_until = now + HOLD_S
                    self._remember()
                return
        elif comfortable:
            self._calm += 1
        else:
            self._calm = 0
        if comfortable and self._calm >= UP_LOAD_AFTER and self._cap < TOP and now >= self._hold_until:
            self._cap += 1                       # the computer has had room for a good while: allow a bigger stream again
            self._calm = 0
            self._remember()
        # --- what is wanted now: the useful size, held back by what the computer carries; never a stretched picture while the computer allows it
        target = min(cap_size, self._cap)
        if target < need and self._cap >= need:
            target = need
        if target == self._cur:
            self._pending, self._count = self._cur, 0
            return
        if target > self._cur:
            if target <= need:
                self._switch(target, "the picture is bigger: a stretched picture is not wanted")
            else:
                self._count_toward(target, 1, "the computer has room")
            return
        self._count_toward(target, DOWN_SIZE_AFTER, "the size shown needs less")

    def _count_toward(self, target: int, polls: int, why: str):
        if target != self._pending:
            self._pending, self._count = target, 0
        self._count += 1
        if self._count >= polls and self._clock() - self._last_switch >= MIN_GAP_S:
            self._switch(target, why)

    def _remember(self):
        serial = getattr(self._link, "serial", "")
        if serial:
            device_prefs.put(serial, PREF_CAP, str(self._cap))
