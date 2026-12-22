# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The arithmetic of magnetic windows (MANYETIK-PENCERE-FIKRI-01): rectangles in physical pixels (left, top, right, bottom; right and bottom are the first pixel outside), measured on
what the user SEES of a window (Windows adds invisible resize borders around a window: they are not part of a rectangle here). No Qt, no Win32: pure functions, so every case (several
monitors, other scales, any number of windows) is tested with plain numbers.

  contact()      do two rectangles touch along an edge, and how long is the shared segment
  snap()         how far a moving set of windows must move to sit flush against other windows or against the free area of a monitor (and to line its edges up)
  group_anchor() the fixed point of a proportional resize: the corner or side of the group's bounding box OPPOSITE to the edge the user holds
  held_scale()   the one factor that puts the held edge of the dragged window where the pointer is, about that fixed point
  scale_about()  the rectangles of a group after it is scaled about a fixed point (one factor for every window: every aspect ratio stays and edges that were flush stay flush)
  scale_limits() the factors a group may be scaled by (no window below its smallest size or beyond what a monitor can show)
  carried()      how far the windows linked to a resized window are carried (the way Windows resizes: held edge moves, opposite edge stays; only joins at a moved edge are carried);
                 used while the window-ratio lock is off"""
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


def visible_edges(stack: list, need: int = 24) -> list:
    """The edges of other programs' windows that can really be seen (MANYETIK-GENISLETME-01). `stack` is [(rect, other)] from the top window down (`other`: another program's window;
    ours only cover). Gives [(side, position, from, to)] with side "left"/"right"/"top"/"bottom" of the window it belongs to and the stretch of it that no window above hides."""
    out, above = [], []
    for r, other in stack:
        if other:
            for side, pos, lo, hi, probe in (("left", r[0], r[1], r[3], r[0]), ("right", r[2], r[1], r[3], r[2] - 1), ("top", r[1], r[0], r[2], r[1]), ("bottom", r[3], r[0], r[2], r[3] - 1)):
                across = side in ("left", "right")
                free = [(lo, hi)]
                for c in above:
                    if (c[0] <= probe < c[2]) if across else (c[1] <= probe < c[3]):
                        a, b = (c[1], c[3]) if across else (c[0], c[2])
                        free = [part for x, y in free for part in ((x, min(y, a)), (max(x, b), y)) if part[1] > part[0]]
                out += [(side, pos, x, y) for x, y in free if y - x >= need]
        above.append(r)
    return out


def snap(members: list, outside: list, works: list, scale: float = 1.0, ignore: set | None = None, edges: list = ()) -> tuple:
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
        for side, pos, lo, hi in edges:                                                  # another program's visible edge: a window is put against it from outside
            if side in ("left", "right"):
                if overlap(m[1], m[3], lo, hi) > 0:
                    xs.append(pos - m[2] if side == "left" else pos - m[0])
            elif overlap(m[0], m[2], lo, hi) > 0:
                ys.append(pos - m[3] if side == "top" else pos - m[1])
        for w in works:                                                                  # the free area of a monitor: its four edges, from inside
            if overlap(m[0], m[2], w[0], w[2]) > 0 and overlap(m[1], m[3], w[1], w[3]) > 0:
                xs += [w[0] - m[0], w[2] - m[2]]
                ys += [w[1] - m[1], w[3] - m[3]]
    return _best(xs, limit), _best(ys, limit)


def gap_released(a: Rect, b: Rect, scale: float = 1.0) -> bool:
    return gap(a, b) >= round(RELEASE * scale)


LEFT, RIGHT, TOP, TOPLEFT, TOPRIGHT, BOTTOM, BOTTOMLEFT, BOTTOMRIGHT = 1, 2, 3, 4, 5, 6, 7, 8        # Windows' WMSZ_* codes: which edge or corner the user holds


def group_anchor(edge: int, box: Rect) -> tuple:
    """The fixed point of a proportional resize of a group: the side or corner of the group's bounding box opposite to the held edge, so the group grows from there toward the pointer and
    the opposite edge never moves. A side held alone (left or right) keeps the group's top, a top or bottom edge keeps its left side (that is where a window grows when its shape is kept)."""
    ax = box[2] if edge in (LEFT, TOPLEFT, BOTTOMLEFT) else box[0]
    ay = box[3] if edge in (TOP, TOPLEFT, TOPRIGHT) else box[1]
    return ax, ay


def held_scale(edge: int, anchor: tuple, old: Rect, new: Rect) -> float:
    """The factor that puts the held edge of the dragged window (`old` -> `new`, its rectangle) where the pointer put it, about `anchor`. The edge used is the held one; a corner uses its
    side edge (the shape follows from the window's own ratio)."""
    if edge in (TOP, BOTTOM):
        o, n, a = (old[1], new[1], anchor[1]) if edge == TOP else (old[3], new[3], anchor[1])
    else:
        left = edge in (LEFT, TOPLEFT, BOTTOMLEFT)
        o, n, a = (old[0], new[0], anchor[0]) if left else (old[2], new[2], anchor[0])
    return (n - a) / (o - a) if o != a else 1.0


def scale_about(rects: dict, anchor: tuple, s: float) -> dict:
    """Every rectangle of the group scaled by the factor `s` about the point `anchor`: edges that were flush stay flush (the same coordinate gives the same result), every window keeps its shape."""
    ax, ay = anchor
    return {k: (round(ax + (r[0] - ax) * s), round(ay + (r[1] - ay) * s), round(ax + (r[2] - ax) * s), round(ay + (r[3] - ay) * s)) for k, r in rects.items()}


def scale_limits(rects: dict, mins: dict, works: list) -> tuple:
    """(smallest, largest) factor for the group: no window smaller than its own minimum (width, height), and the scaled group may not grow beyond the biggest free monitor area
    (it would be unusable). The factor 1.0 is always allowed."""
    lo = 0.0
    for k, r in rects.items():
        mw, mh = mins.get(k, (1, 1))
        lo = max(lo, mw / max(1, width(r)), mh / max(1, height(r)))
    hi = 1e9
    if works:
        box = bounding(rects.values())
        bw, bh = max(width(w) for w in works), max(height(w) for w in works)
        hi = min(bw / max(1, width(box)), bh / max(1, height(box)))
    return min(lo, 1.0), max(hi, 1.0)


_OPPOSITE = {"right": "left", "left": "right", "bottom": "top", "top": "bottom"}


def carried(edges: list, h, old: Rect, new: Rect) -> dict:
    """The shifts {key: (dx, dy)} of the windows linked to `h` when `h` is resized from `old` to `new` the way Windows resizes a window: the held edge or corner moves, the opposite one
    stays. A window joined to an edge that MOVED is carried by exactly as far as that edge moved (so it stays flush and nothing grows in the opposite direction); one joined to an
    edge that stayed does not move. Windows linked to a carried window are carried with it, rigidly. `edges` is [(a, b, side of a that touches b)]."""
    moved = {"right": (new[2] - old[2], 0), "left": (new[0] - old[0], 0), "bottom": (0, new[3] - old[3]), "top": (0, new[1] - old[1])}
    near: dict = {}
    for a, b, side in edges:
        near.setdefault(a, []).append((b, side))
        near.setdefault(b, []).append((a, _OPPOSITE[side]))
    out, seen, todo = {}, {h}, [h]
    while todo:
        cur = todo.pop(0)
        for n, side in near.get(cur, []):
            if n not in seen:
                seen.add(n)
                out[n] = moved[side] if cur == h else out[cur]
                todo.append(n)
    return {k: v for k, v in out.items() if v != (0, 0)}


def _axis_place(group: list, edges: list, old: dict, new: dict, root, root_pos: int, axis: int, need: int) -> dict:
    """The coordinate (x for axis 0, y for axis 1) of every window of a joined group after its windows changed size, from ALL the links, not from a spanning tree. Along one axis a link either
    FIXES a coordinate (side by side on x: b.left == a.right; one above the other on y) or only asks the two windows to still share a long enough stretch (the other axis). So: windows tied by
    the fixing links form chains that are placed exactly (a closed loop needs no special case: its two chains are independent on each axis); the chains are then put against each other by the
    sharing links, each keeping its old offset as far as the shared stretch stays long enough. A tie that cannot hold together with the others (it would need a window of another size)
    is simply not satisfied and, since the windows then do not touch, the join is undone later: no join is ever faked."""
    fixing = ("right", "left") if axis == 0 else ("bottom", "top")
    low = (lambda k: new[k][axis])
    size = (lambda k: new[k][axis + 2] - new[k][axis])
    ties: dict = {k: [] for k in group}                      # k -> [(other, delta)]: pos[other] = pos[k] + delta
    cross: dict = {k: [] for k in group}
    for a, b, side in edges:
        if a not in ties or b not in ties:
            continue
        if side in fixing:
            delta = size(a) if side in ("right", "bottom") else -size(b)
            ties[a].append((b, delta))
            ties[b].append((a, -delta))
        else:
            cross[a].append(b)
            cross[b].append(a)
    comp: dict = {}
    rel: dict = {}
    members: list = []
    for start in sorted(group, key=lambda k: (k != root, old[k][axis], str(k))):
        if start in comp:
            continue
        cid = len(members)
        members.append([start])
        comp[start], rel[start] = cid, 0
        todo = [start]
        while todo:
            k = todo.pop(0)
            for o, d in ties[k]:
                if o not in comp:
                    comp[o], rel[o] = cid, rel[k] + d
                    members[cid].append(o)
                    todo.append(o)
    off: dict = {comp[root]: root_pos - rel[root]}
    pos = {k: rel[k] + off[comp[k]] for k in group if comp[k] in off}
    todo = list(pos)
    while todo:
        a = todo.pop(0)
        for b in cross[a]:
            if comp[b] in off:
                continue
            want = pos[a] + (old[b][axis] - old[a][axis])
            want = max(pos[a] - (size(b) - need), min(pos[a] + size(a) - need, want))
            off[comp[b]] = want - rel[b]
            for k in members[comp[b]]:
                pos[k] = rel[k] + off[comp[b]]
                todo.append(k)
    for k in group:                                          # (a window no link reached keeps where it was)
        pos.setdefault(k, old[k][axis])
    return pos


def _clear_overlaps(rect: dict, edges: list, root, need: int) -> dict:
    """Windows of a group must never lie on top of each other. Where two do (windows of other sizes next to a common neighbour), the one farther from the fixed window slides ALONG the edge it
    is joined by (so it stays joined as long as the shared stretch stays long enough), or, when that is not possible, is pushed out the shortest way; a join that is then no longer touching is
    undone like any other. Returns the corrected rectangles."""
    depth = {root: 0}
    near: dict = {}
    for a, b, side in edges:
        if a in rect and b in rect:
            near.setdefault(a, []).append((b, side))
            near.setdefault(b, []).append((a, _OPPOSITE[side]))
    todo = [root]
    while todo:
        k = todo.pop(0)
        for o, _s in near.get(k, []):
            if o not in depth:
                depth[o] = depth[k] + 1
                todo.append(o)
    out = dict(rect)

    def pen(a, b):
        return (overlap(a[0], a[2], b[0], b[2]), overlap(a[1], a[3], b[1], b[3]))

    for _ in range(60):
        hit = None
        keys = sorted(out, key=str)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                px, py = pen(out[a], out[b])
                if px > 1 and py > 1:
                    hit = (a, b)
                    break
            if hit:
                break
        if not hit:
            break
        a, b = hit
        mover, other = (b, a) if (depth.get(b, 99), str(b)) >= (depth.get(a, 99), str(a)) and b != root else (a, b)
        if mover == root:
            mover, other = other, mover
        m, o = out[mover], out[other]
        tangents = {1 if side in ("right", "left") else 0 for _n, side in near.get(mover, [])}          # a join on a vertical edge lets the window slide up and down, and so on
        moved = False
        for axis in sorted(tangents):
            neg = o[axis] - m[axis + 2]                                                      # shift (<= 0) that puts the mover before the other window
            pos_ = o[axis + 2] - m[axis]                                                     # shift (>= 0) that puts it after
            for shift in sorted((neg, pos_), key=abs):
                cand = shifted(m, shift, 0) if axis == 0 else shifted(m, 0, shift)
                ok = all(geo_touch(cand, out[n], side, need) for n, side in near.get(mover, []) if depth.get(n, 99) < depth.get(mover, 99))
                if ok and not any(pen(cand, out[x])[0] > 1 and pen(cand, out[x])[1] > 1 for x in out if x != mover):
                    out[mover] = cand
                    moved = True
                    break
            if moved:
                break
        if moved:
            continue
        px, py = pen(m, o)
        if px <= py:                                                                          # the shortest way out
            shift = (o[0] - m[2]) if (m[0] + m[2]) < (o[0] + o[2]) else (o[2] - m[0])
            out[mover] = shifted(m, shift, 0)
        else:
            shift = (o[1] - m[3]) if (m[1] + m[3]) < (o[1] + o[3]) else (o[3] - m[1])
            out[mover] = shifted(m, 0, shift)
    for _ in range(400):                                                                      # what is still on top of another window (windows that cannot all fit around one neighbour): below it
        hit = next(((a, b) for a in sorted(out, key=str) for b in sorted(out, key=str) if str(a) < str(b) and pen(out[a], out[b])[0] > 1 and pen(out[a], out[b])[1] > 1), None)
        if hit is None:
            break
        a, b = hit
        mover, other = (b, a) if b != root else (a, b)
        m, o = out[mover], out[other]
        out[mover] = shifted(m, 0, o[3] - m[1])
    return out


def geo_touch(a: Rect, b: Rect, side: str, need: int) -> bool:
    """Do `a` and `b` still touch on the edge `side` of a (flush within FLUSH, shared stretch at least `need`)?"""
    c = contact(a, b, max(1.0, need / MIN_SHARED))
    return c is not None and c[0] == side


def reflow(old: dict, new: dict, edges: list, works: list, scale: float = 1.0) -> dict:
    """Where the windows of joined groups go after some of them changed SIZE on their own (the window-ratio lock was switched and every phone window took its own shape): the links
    are kept and every joined edge is flush again, so nothing overlaps and no gap opens. `old` and `new` are {key: rect} before and after the size change, `edges` is
    [(a, b, side of a that touches b)]. Each connected group keeps one window where it is (a window whose size did not change, else the top-left-most one); every other window is placed
    from ALL the links of the group (_axis_place: closed loops, L, T, rows and columns alike), keeping its old offset along a shared edge as far as the two still share a stretch long
    enough for a link; windows that would lie on top of each other slide apart (_clear_overlaps); a join that cannot hold is not faked (it ends up not touching and is undone by the caller).
    A group that now sticks out of the monitor it was on is moved back inside as one piece. Returns the new rectangle of every window of a group (windows without links: not listed)."""
    near: dict = {}
    for a, b, side in edges:
        if a in new and b in new and a in old and b in old:
            near.setdefault(a, []).append((b, side))
            near.setdefault(b, []).append((a, _OPPOSITE[side]))
    need = round(MIN_SHARED * scale)
    out: dict = {}
    for start in sorted(near, key=lambda k: (old[k][1], old[k][0], str(k))):
        if start in out:
            continue
        group, todo = [start], [start]
        seen = {start}
        while todo:
            for n, _s in near[todo.pop()]:
                if n not in seen:
                    seen.add(n)
                    group.append(n)
                    todo.append(n)
        unchanged = [k for k in group if width(old[k]) == width(new[k]) and height(old[k]) == height(new[k])]
        root = min(unchanged or group, key=lambda k: (old[k][1], old[k][0], str(k)))
        src = new if unchanged else old
        gedges = [e for e in edges if e[0] in seen and e[1] in seen]
        xs = _axis_place(group, gedges, old, new, root, src[root][0], 0, need)
        ys = _axis_place(group, gedges, old, new, root, src[root][1], 1, need)
        rect = {k: (xs[k], ys[k], xs[k] + width(new[k]), ys[k] + height(new[k])) for k in group}
        rect = _clear_overlaps(rect, gedges, root, need)
        box = bounding(rect.values())
        best = max(works, key=lambda a: max(0, overlap(box[0], box[2], a[0], a[2])) * max(0, overlap(box[1], box[3], a[1], a[3])), default=None)
        dx = dy = 0
        if best is not None:                                                              # a group that sticks out is brought back in as one piece (the top-left stays visible if it is bigger)
            dx = min(0, best[2] - box[2]) if box[2] > best[2] else 0
            dy = min(0, best[3] - box[3]) if box[3] > best[3] else 0
            dx = max(dx, best[0] - box[0]) if box[0] + dx < best[0] else dx
            dy = max(dy, best[1] - box[1]) if box[1] + dy < best[1] else dy
        for k, r in rect.items():
            out[k] = shifted(r, dx, dy)
    return out


def bounding(rects) -> Rect:
    rs = list(rects)
    return (min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs))


def shifted(r: Rect, dx: int, dy: int) -> Rect:
    return (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy)
