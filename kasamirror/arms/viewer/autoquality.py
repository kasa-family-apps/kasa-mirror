# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The "Otomatik" resolution of a phone. It keeps the HIGHEST quality the computer can carry:

  * the starting point is the phone's own size (Full); the phone is asked for less only when it is of no use on screen (more than 2.9 times the pixels of
    the picture shown, a step the eye cannot see) or when the computer cannot keep up (the delay inside the program stays high, or the whole computer is busy);
  * when the computer has room again (low delay, low load, for a good while) the quality goes up again, one step at a time; a step that overloaded it is
    not tried again for three minutes;
  * a bigger picture (zoom, bigger window) that would otherwise be stretched is served at once;
  * short swings change nothing: a smaller size is wanted for 8 s and with room to spare (a window sized near a step does not flip), an overload lasts 5 fresh samples,
    spare capacity 30 moving samples, with 10 s between normal changes; a level that overloaded again after it was raised waits twice as long each time (up to half an hour);
  * only the picture's size changes: the phone restarts its capture on the same connection (a very short pause); the last cap that worked is remembered per phone.

The sizes are the same four the menu offers (960, 1280, 1920 or the phone's own size). It does nothing until the user chooses Otomatik for the phone, and a
fixed choice switches it off."""
from __future__ import annotations

import time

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
DOWN_LOAD_AFTER = 5                # a few seconds of real strain: a short burst (the live queue drops its backlog anyway) changes nothing
SIZE_SPARE = 1.04                  # a smaller size only when it still serves a picture this much bigger than the one shown
RELAPSE_S = 600.0                  # strain this soon after a raise means the raise was wrong: the next hold is twice as long
HOLD_MOST_S = 1800.0
FRESH_S = 2.5                   # allow for the phase difference between the stats and GUI timers
MOVING_FPS = 8.0                # only distinct pictures can demonstrate spare decoding capacity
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
        self._metrics = getattr(link, "video_metrics", None)
        self._sample = (0.0, 0.0, 0.0)
        self._consumed = self._last_reset = -1e9
        self._hot = 0
        self._calm = 0                       # equivalent moving samples since the last strain
        self._hold_until = 0.0
        self._raised_at = -1e9               # when a higher cap was last allowed
        self._relapses = 0
        self._last_switch = -1e9
        self._settle_until = 0.0
        self.log: list[tuple[float, str, int]] = []        # (time, why, the max_size asked for): what it decided, for the tests and for diagnosis
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self.poll)
        stats = getattr(link, "stats", None)
        if stats is not None and self._metrics is None:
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
        self._hot = 0
        self._settle_until = self._clock() + SETTLE_S
        self._link.set_max_size(STEPS[self._cur])
        self._load()                          # the first reading only sets the reference
        self._timer.start()

    def deactivate(self):
        self._timer.stop()

    def _on_stats(self, fps: float, lag_ms: float):
        if self._timer.isActive():
            self._sample = self._clock(), lag_ms, fps

    def _switch(self, level: int, why: str):
        now = self._clock()
        self._cur = self._pending = level
        self._count = 0
        self._last_switch = now
        self._settle_until = now + SETTLE_S
        self._hot = 0
        self._calm = 0
        self.log.append((now, why, STEPS[level]))
        self._link.set_max_size(STEPS[level])            # only this phone's capture restarts (its connection stays)

    def poll(self):
        c = self._canvas
        if not self.active or not c.isVisible():
            self._calm = self._hot = 0
            return
        now = self._clock()
        cpu = self._load()
        pw, ph = c.picture_size()
        nw, nh = c.native_size()
        if not (pw and nw):
            return
        stream = max(nw, nh)
        if now >= self._settle_until and (self._cur == TOP or stream < STEPS[self._cur]):      # (just after a change the old picture is still shown: it says nothing about the phone)
            self._true = stream                  # the stream is the phone's own size (or the phone is smaller than what was asked for)
        shown = max(pw, ph) * c.devicePixelRatioF()
        cap_size = level_for(shown, self._true, USEFUL_OVERSAMPLE)     # more than this cannot be seen
        need = level_for(shown, self._true, MIN_OVERSAMPLE)            # less than this would be stretched
        # --- the computer: struggling, or comfortable?
        at, lag, movement = self._sample
        reset = 0.0
        if self._metrics is not None:
            m = self._metrics()
            at, lag, movement = m["sampled_at"], m["lag_ms"], m["changed_fps"]
            reset = max(m["last_reset"], m.get("last_late", 0.0))
        if now - max(self._consumed, self._last_reset) > FRESH_S:
            self._hot = 0
        # A transport burst can also force resynchronisation. Without a local
        # timing sample, only count an incident if the host is actually busy.
        incident = reset > self._last_reset and reset >= self._settle_until and now - reset <= FRESH_S
        fresh = at > self._consumed and at >= max(self._settle_until, reset) and now - at <= FRESH_S
        if incident or fresh:
            self._last_reset = max(self._last_reset, reset)
            self._consumed = max(self._consumed, at)
            busy = cpu is not None and cpu > CPU_BUSY
            hot = (lag > LAG_HIGH_MS or (busy and lag > LAG_HIGH_MS / 2)) if fresh else busy
            self._hot = self._hot + 1 if hot else 0
            if hot or (fresh and (lag >= LAG_OK_MS or (cpu is not None and cpu >= CPU_OK))):
                self._calm = 0
            elif fresh and not incident and movement > 0 and self._cap < cap_size:
                # Quiet gaps neither prove nor disprove capacity. Short bursts and
                # slow scrolling contribute proportionally, each sample only once.
                self._calm += min(1.0, movement / MOVING_FPS)
            if self._hot >= DOWN_LOAD_AFTER and self._cur > 0 and now - self._last_switch >= MIN_GAP_S:
                self._switch(self._cur - 1, "the computer is struggling")
                self._cap = min(self._cap, self._cur)
                self._relapses = self._relapses + 1 if now - self._raised_at < RELAPSE_S else 0
                self._hold_until = now + min(HOLD_MOST_S, HOLD_S * 2 ** self._relapses)
                self._remember()
                return
        if fresh and not incident and movement > 0 and self._calm >= UP_LOAD_AFTER and self._cap < cap_size and now >= self._hold_until:
            self._cap += 1                       # the computer has had room for a good while: allow a bigger stream again
            self._raised_at = now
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
            elif not self._hot:  # already within the known cap; the hold applies only to learning a higher cap
                self._count_toward(target, 1, "the computer has room")
            return
        if self._cap >= self._cur and level_for(shown * SIZE_SPARE, self._true, USEFUL_OVERSAMPLE) >= self._cur:
            self._pending, self._count = self._cur, 0      # (right at the edge of a step: stay)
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
