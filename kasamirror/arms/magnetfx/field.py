# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""MANYETIK-EFEKT-01: the shared state of two windows that attract each other (no drawing here, no Qt widgets).

The field watches two rectangles (logical pixels: left, top, right, bottom) and answers: which edges face each other, how far apart, how strong the pull is (a smoothed
envelope: it rises quickly while the windows approach and fades naturally when they part), and when a real join happened (a burst plus an energy wave along the seam)."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

REACH = 260.0      # how far (logical px) the pull can be seen (the effect starts well before the windows are close)
SNAP = 20.0        # inside this distance the magnet pulls the window flush
FLUSH = 3.0        # edges this close count as joined
MIN_SHARED = 24.0  # shared segment needed for a pair of facing edges
WAVE_SECONDS = 0.34


def smooth(a: float, b: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


@dataclass
class Seam:
    """The facing edges of two windows. u runs from the edge of A towards B, v along the edge."""
    side: str            # edge of A that faces B: right, left, bottom, top
    a: tuple
    b: tuple
    gap: float
    v0: float
    v1: float

    def xy(self, u: float, v: float) -> tuple:
        x0, y0, x1, y1 = self.a
        if self.side == "right":
            return x1 + u, v
        if self.side == "left":
            return x0 - u, v
        if self.side == "bottom":
            return v, y1 + u
        return v, y0 - u

    @property
    def horizontal(self) -> bool:    # the seam line runs left-right (windows are stacked)
        return self.side in ("bottom", "top")

    @property
    def length(self) -> float:
        return self.v1 - self.v0


def seam_of(a: tuple, b: tuple, reach: float = REACH):
    """The nearest facing pair of edges, or None."""
    best = None
    cands = (
        ("right", b[0] - a[2], min(a[3], b[3]) - max(a[1], b[1]), max(a[1], b[1]), min(a[3], b[3])),
        ("left", a[0] - b[2], min(a[3], b[3]) - max(a[1], b[1]), max(a[1], b[1]), min(a[3], b[3])),
        ("bottom", b[1] - a[3], min(a[2], b[2]) - max(a[0], b[0]), max(a[0], b[0]), min(a[2], b[2])),
        ("top", a[1] - b[3], min(a[2], b[2]) - max(a[0], b[0]), max(a[0], b[0]), min(a[2], b[2])),
    )
    for side, gap, shared, v0, v1 in cands:
        if shared >= MIN_SHARED and -SNAP <= gap <= reach and (best is None or abs(gap) < abs(best.gap)):
            best = Seam(side, a, b, max(0.0, gap), v0, v1)
    return best


def pull(mv: tuple, ot: tuple):
    """The magnet: the (dx, dy) that eases the moving window `mv` flush against `ot`. Soft near the edge of the range so there is no pop: the remaining gap is
    gap * (gap / SNAP) squared, so the window sticks at 0 and lets go smoothly."""
    best = None
    for side, gap, shared in (("right", mv[0] - ot[2], min(mv[3], ot[3]) - max(mv[1], ot[1])), ("left", ot[0] - mv[2], min(mv[3], ot[3]) - max(mv[1], ot[1])),
                              ("bottom", mv[1] - ot[3], min(mv[2], ot[2]) - max(mv[0], ot[0])), ("top", ot[1] - mv[3], min(mv[2], ot[2]) - max(mv[0], ot[0]))):
        if shared >= MIN_SHARED and -SNAP <= gap <= SNAP and (best is None or abs(gap) < abs(best[1])):
            best = (side, gap)
    if best is None:
        return 0.0, 0.0
    side, gap = best
    d = (0.0 if gap <= 0 else gap * (gap / SNAP) ** 2) - gap
    return {"right": (d, 0.0), "left": (-d, 0.0), "bottom": (0.0, d), "top": (0.0, -d)}[side]


@dataclass
class Wave:
    age: float = 0.0
    centre: float = 0.0          # v of the contact point
    seam: Seam | None = None

    @property
    def p(self) -> float:
        return min(1.0, self.age / WAVE_SECONDS)


@dataclass
class Field:
    seam: Seam | None = None
    level: float = 0.0           # smoothed pull strength 0..1 (what the effects draw)
    burst: float = 0.0           # 1 at the moment of joining, decays fast
    linked: bool = False
    gap: float = 0.0
    waves: list = field(default_factory=list)
    t: float = 0.0
    dark: bool = True
    density: float = 1.0
    edges: bool = True
    rects: tuple = ((0, 0, 0, 0), (0, 0, 0, 0))
    last_seam: Seam | None = None
    bounds: tuple | None = None   # the effect window (logical px): small stirrings are kept inside it

    def step(self, dt: float, a: tuple | None, b: tuple | None) -> None:
        """`a`, `b`: the two windows' rectangles (logical px), or None when no pair is near (what was there fades out where it was)."""
        self.t += dt
        if a is not None and b is not None:
            self.rects = (a, b)
        s = seam_of(a, b) if a is not None and b is not None else None
        if s is not None:
            self.last_seam = s
        was_linked = self.linked
        self.linked = s is not None and s.gap <= FLUSH
        target = 0.0
        if s is not None and not self.linked:
            target = smooth(0.0, 1.0, 1.0 - s.gap / REACH) ** 1.25
            target = max(target, 0.18 * smooth(0.0, 1.0, 1.0 - s.gap / REACH))      # a faint pull is visible from far away
        if target > self.level:
            self.level += (target - self.level) * (1 - math.exp(-dt * 16))           # attack: quick
        else:
            self.level *= math.exp(-dt * 6.5)                                         # release: ~150 ms, natural fade
        if self.linked and not was_linked and s is not None:
            self.burst = 1.0
            self.waves.append(Wave(0.0, (s.v0 + s.v1) / 2, s))
        self.burst *= math.exp(-dt * 7.0)
        for w in self.waves:
            w.age += dt
        self.waves = [w for w in self.waves if w.age < WAVE_SECONDS + 0.05]
        self.seam = s if s is not None else (self.last_seam if self.alive() else None)

    @property
    def strength(self) -> float:
        """What the arcs use: the approach envelope or the brief burst of a join."""
        return min(1.0, max(self.level, self.burst * 0.85))

    def alive(self) -> bool:
        return self.level > 0.01 or self.burst > 0.02 or bool(self.waves)


def rand_in(lo: float, hi: float) -> float:
    return lo + (hi - lo) * random.random()
