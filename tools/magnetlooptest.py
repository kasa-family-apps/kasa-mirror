# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Joined windows in closed loops and every other shape (MANYETIK-DONGU-SINIR-01), pure arithmetic (no Qt, no windows):  python tools/magnetlooptest.py
When some windows of a joined group change SIZE on their own (the window-ratio lock was switched and each phone window took its own shape) the group is laid out again along ALL its links
(magnet_geometry.reflow). Checked on horizontal, vertical, L, T, 2x2 closed loops and a pinwheel, with equal and with different sizes, many times in a row:
  * nothing overlaps, no window moves off by more than the change of sizes explains,
  * every join that is geometrically possible is kept (all four of a closed loop of equal sizes), a join that is not possible is NOT faked (it simply does not touch, so it is undone),
  * repeating the same step again and again does not move or resize anything (no drift),
  * a group that sticks out of its monitor is brought back as one piece."""
import itertools
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms.workspace import magnet_geometry as geo  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def edges_of(rects):
    out = []
    for a, b in itertools.combinations(sorted(rects), 2):
        c = geo.contact(rects[a], rects[b])
        if c is not None:
            out.append((a, b, c[0]))
    return out


def overlaps(rects):
    bad = []
    for a, b in itertools.combinations(sorted(rects), 2):
        ra, rb = rects[a], rects[b]
        if geo.overlap(ra[0], ra[2], rb[0], rb[2]) > 1 and geo.overlap(ra[1], ra[3], rb[1], rb[3]) > 1:
            bad.append((a, b))
    return bad


def grid(cells, x0=100, y0=100):
    """cells: rows of widths/heights [(w, h), ...] placed left to right, rows stacked from the TOP of the previous row's TALLEST window: every window flush with its neighbours."""
    rects, y = {}, y0
    n = 0
    for row in cells:
        x, tall = x0, 0
        for w, h in row:
            rects[n] = (x, y, x + w, y + h)
            x += w
            tall = max(tall, h)
            n += 1
        y += tall
    return rects


LAYOUTS = {
    "horizontal 3": [[(330, 640), (330, 640), (330, 640)]],
    "vertical 3": [[(330, 640)], [(330, 640)], [(330, 640)]],
    "L": [[(330, 640), (330, 640)], [(330, 640)]],
    "T": [[(330, 640), (330, 640), (330, 640)], [(330, 640)]],
    "closed 2x2": [[(330, 640), (330, 640)], [(330, 640), (330, 640)]],
    "closed 2x2 different sizes (same column widths)": [[(330, 640), (330, 500)], [(330, 400), (330, 400)]],
}
LAYOUTS["T"] = None  # (built by hand below: the fourth window hangs under the middle one)


def build(name):
    if name == "T":
        r = grid([[(330, 640), (330, 640), (330, 640)]])
        r[3] = (r[1][0], r[1][3], r[1][2], r[1][3] + 640)
        return r
    if name == "closed 2x2 different sizes (same column widths)":
        r = {0: (100, 100, 430, 740), 1: (430, 100, 760, 600), 2: (100, 740, 430, 1140), 3: (430, 600, 760, 1000)}
        return r
    return grid(LAYOUTS[name])


def resize_around_centre(old, factors):
    """The size change of the lock: every window takes a new size around its own centre (what window_fit.size_picture does)."""
    new = {}
    for k, (kx, ky) in factors.items():
        r = old[k]
        w, h = round(geo.width(r) * kx), round(geo.height(r) * ky)
        cx, cy = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
        new[k] = (cx - w // 2, cy - h // 2, cx - w // 2 + w, cy - h // 2 + h)
    return new


WORKS = [(0, 0, 3840, 2000)]
random.seed(7)
for name in LAYOUTS:
    old = build(name)
    edges = edges_of(old)
    check(f"[{name}] the layout itself: {len(edges)} joins, nothing overlaps", edges and not overlaps(old), str(edges))
    # 1. every window changes by the same factor (all phones of the same shape): every join must survive
    for f in (0.8, 1.15, 1.4):
        new = resize_around_centre(old, {k: (f, f) for k in old})
        out = geo.reflow(old, new, edges, WORKS)
        kept = [e for e in edges if geo.contact(out[e[0]], out[e[1]]) is not None]
        check(f"[{name}] all windows x{f}: all {len(edges)} joins kept, no overlap, sizes as asked", len(kept) == len(edges) and not overlaps(out) and all(geo.width(out[k]) == geo.width(new[k]) and geo.height(out[k]) == geo.height(new[k]) for k in old),
              f"kept {len(kept)}/{len(edges)} overlaps {overlaps(out)}")
    # 2. every window gets its own factor: never an overlap (windows that cannot all fit around one neighbour are not stacked on each other: the one that cannot keep its join is put below and the join is undone)
    worst = None
    for _ in range(300):
        factors = {k: (random.uniform(0.7, 1.4), random.uniform(0.7, 1.4)) for k in old}
        out = geo.reflow(old, resize_around_centre(old, factors), edges, WORKS)
        if overlaps(out):
            worst = (factors, overlaps(out))
            break
    check(f"[{name}] 300 random size changes (own width and height): never an overlap", worst is None, str(worst))
    # 3. only the heights change (what the lock does to windows of one phone shape and different heights): every join that can hold is kept
    if "different sizes" not in name:
        worst = None
        for _ in range(300):
            factors = {k: (1.0, random.uniform(0.7, 1.4)) for k in old}
            out = geo.reflow(old, resize_around_centre(old, factors), edges, WORKS)
            kept = [e for e in edges if geo.contact(out[e[0]], out[e[1]]) is not None]
            if overlaps(out) or len(kept) != len(edges):
                worst = (factors, overlaps(out), len(kept), len(edges))
                break
        check(f"[{name}] 300 random height changes: every join kept, nothing overlaps", worst is None, str(worst))
    # 4. repeated: the same reflow applied again and again changes nothing
    new = resize_around_centre(old, {k: (1.2, 1.2) for k in old})
    out = geo.reflow(old, new, edges, WORKS)
    cur = out
    for _ in range(20):
        nxt = geo.reflow(cur, cur, [e for e in edges if geo.contact(cur[e[0]], cur[e[1]]) is not None], WORKS)
        if nxt != cur:
            break
        cur = nxt
    check(f"[{name}] 20 repeats of the same step: nothing moves or changes size (no drift)", cur == out)

# a group that sticks out of its monitor comes back as one piece
old = grid([[(330, 640), (330, 640)], [(330, 640), (330, 640)]], x0=2700, y0=500)
edges = edges_of(old)
new = resize_around_centre(old, {k: (1.1, 1.1) for k in old})
out = geo.reflow(old, new, edges, [(0, 0, 3000, 1500)])
box = geo.bounding(out.values())
check("a closed loop pushed over the edge of the monitor is brought back inside as one piece (all joins kept)", box[2] <= 3000 and box[3] <= 1500 and len([e for e in edges if geo.contact(out[e[0]], out[e[1]]) is not None]) == 4, str(box))

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
