# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The arithmetic of magnetic windows (MANYETIK-PENCERE-FIKRI-01): rectangles in physical pixels (left, top, right, bottom; right and bottom are the first pixel outside), measured on
what the user SEES of a window (Windows adds invisible resize borders around a window: they are not part of a rectangle here). No Qt, no Win32: pure functions, so every case (several
monitors, other scales, any number of windows) is tested with plain numbers.

  contact()      do two rectangles touch along an edge, and how long is the shared segment
  snap()         how far a moving set of windows must move to sit flush against other windows or against the free area of a monitor (and to line its edges up)
  scale_about()  the rectangles of a group after it is scaled about a fixed point (proportional resize: one factor for every window, so every aspect ratio stays)
  scale_limits() the factors a group may be scaled by (no window below its smallest size or beyond what a monitor can show)"""
from __future__ import annotations

Rect = tuple  # (left, top, right, bottom)

SNAP = 14                  # how near (at 100 %) an edge must come to a partner before it is pulled flush
MIN_SHARED = 48            # how long (at 100 %) the shared segment of two touching windows must be for a link
FLUSH = 3                  # two edges this close (at 100 %) are flush
RELEASE = 42               # a pair that was unlinked may link again once it has been this far (at 100 %) apart


def width(r: Rect) -> int:
    return r[2] - r[0]


def height(r: Rect) -> int:
    return r[3] - r[1]


def overlap(a0: int, a1: int, b0: int, b1: int) -> int:
    return min(a1, b1) - max(a0, b0)


def gap(a: Rect, b: Rect) -> int:
    """How far apart two rectangles are (0 when they touch or overlap)."""
    dx = max(0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0, max(a[1], b[1]) - min(a[3], b[3]))
    return max(dx, dy)


def contact(a: Rect, b: Rect, scale: float = 1.0):
    """None, or (side, start, end): `side` is the edge of `a` that touches `b` ("right", "left", "bottom", "top") and start..end the shared segment along that edge
    (y for right/left, x for bottom/top). Flush edges only (within FLUSH), and a shared segment of at least MIN_SHARED."""
    tol, need = max(1, round(FLUSH * scale)), round(MIN_SHARED * scale)
    vs, hs = overlap(a[1], a[3], b[1], b[3]), overlap(a[0], a[2], b[0], b[2])
    if abs(a[2] - b[0]) <= tol and vs >= need:
        return "right", max(a[1], b[1]), min(a[3], b[3])
    if abs(a[0] - b[2]) <= tol and vs >= need:
        return "left", max(a[1], b[1]), min(a[3], b[3])
    if abs(a[3] - b[1]) <= tol and hs >= need:
        return "bottom", max(a[0], b[0]), min(a[2], b[2])
    if abs(a[1] - b[3]) <= tol and hs >= need:
        return "top", max(a[0], b[0]), min(a[2], b[2])
    return None


def _best(candidates: list, limit: int) -> int:
    near = [c for c in candidates if abs(c) <= limit]
    return min(near, key=abs) if near else 0


def snap(members: list, outside: list, works: list, scale: float = 1.0, ignore: set | None = None) -> tuple:
    """The (dx, dy) that pulls the moving `members` (rectangles of one group, already at their proposed place) flush against `outside` windows and the monitors' free areas.
    `outside` is a list of (key, rect); `ignore` is a set of keys the group must not snap to (a pair that was just unlinked). A window attracts along an edge only while the two
    overlap in the other direction (or are within the snap distance of overlapping), so a window far above does not pull a window sideways. Edges that line up (tops with tops,
    bottoms with bottoms, lefts with lefts, rights with rights) are pulled too, but only next to a window the group touches or is about to touch."""
    limit = max(2, round(SNAP * scale))
    ignore = ignore or set()
    xs, ys = [], []
    for m in members:
        for key, o in outside:
            if key in ignore:
                continue
            near_y = overlap(m[1], m[3], o[1], o[3]) > -limit
            near_x = overlap(m[0], m[2], o[0], o[2]) > -limit
            if near_y:
                xs += [o[0] - m[2], o[2] - m[0]]
            if near_x:
                ys += [o[1] - m[3], o[3] - m[1]]
            if near_y and (abs(o[0] - m[2]) <= limit or abs(o[2] - m[0]) <= limit):      # side by side: line the tops and the bottoms up
                ys += [o[1] - m[1], o[3] - m[3]]
            if near_x and (abs(o[1] - m[3]) <= limit or abs(o[3] - m[1]) <= limit):      # one above the other: line the lefts and the rights up
                xs += [o[0] - m[0], o[2] - m[2]]
        for w in works:                                                                  # the free area of a monitor: its four edges, from inside
            if overlap(m[0], m[2], w[0], w[2]) > 0 and overlap(m[1], m[3], w[1], w[3]) > 0:
                xs += [w[0] - m[0], w[2] - m[2]]
                ys += [w[1] - m[1], w[3] - m[3]]
    return _best(xs, limit), _best(ys, limit)


def gap_released(a: Rect, b: Rect, scale: float = 1.0) -> bool:
    return gap(a, b) >= round(RELEASE * scale)


def scale_about(rects: dict, anchor: tuple, s: float) -> dict:
    """Every rectangle of the group scaled by the factor `s` about the point `anchor`: edges that were flush stay flush, every window keeps its shape."""
    ax, ay = anchor
    return {k: (round(ax + (r[0] - ax) * s), round(ay + (r[1] - ay) * s), round(ax + (r[2] - ax) * s), round(ay + (r[3] - ay) * s)) for k, r in rects.items()}


def scale_limits(rects: dict, anchor: tuple, mins: dict, works: list) -> tuple:
    """(smallest, largest) factor for the group: no window smaller than its own minimum (width, height), and the scaled group may not grow beyond the biggest free monitor area
    (it would be unusable). The factor 1.0 is always allowed."""
    lo = 0.0
    for k, r in rects.items():
        mw, mh = mins.get(k, (1, 1))
        lo = max(lo, mw / max(1, width(r)), mh / max(1, height(r)))
    hi = 1e9
    if works:
        bw, bh = max(width(w) for w in works), max(height(w) for w in works)
        xs0, xs1 = min(r[0] for r in rects.values()), max(r[2] for r in rects.values())
        ys0, ys1 = min(r[1] for r in rects.values()), max(r[3] for r in rects.values())
        hi = min(bw / max(1, xs1 - xs0), bh / max(1, ys1 - ys0))
    return min(lo, 1.0), max(hi, 1.0)


def bounding(rects) -> Rect:
    rs = list(rects)
    return (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))


def shifted(r: Rect, dx: int, dy: int) -> Rect:
    return (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy)
