# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The control centre of magnetic windows (MANYETIK-PENCERE-FIKRI-01): windows of their own (floating windows) pull flush against each other and against the free area of the
monitors, link, move together and are resized together. It only coordinates; the arithmetic is magnet_geometry.py, who is linked to whom is magnet_links.py, what Windows says is
magnet_win32.py, what is drawn is magnet_lines.py, and the hook in the window is magnet_window.py.

What the user does and what happens:
  moves a window       it is pulled flush to near windows (all four edges) and to the monitors' free areas (single windows and whole groups); the windows linked to it move with it. Linked edges are shown by turquoise lines (magnet_lines.py)
  lets go              windows that touch (a shared segment, edges flush) are linked, unless that pair was unlinked and has not been moved apart since
  resizes a window     with the window-ratio lock on (the default) the whole joined group grows or shrinks as one piece, every window by the same factor, about the side of the group
                       opposite to the held edge (that side stays, the group grows toward the pointer, no gap opens); with the lock off the window is resized the way Windows does it (held
                       edge moves, opposite edge stays) and the windows joined to an edge that moves are carried by as much, the others stay; a join that no longer touches is undone
  holds Shift          the window moves on its own and leaves ALL its links (and only its own: the others keep theirs); the pairs it left are not linked again until they have been moved apart
A window that is maximised, minimised, full screen, closed or returned to the main window loses its links.

The main window is one of these windows too (MANYETIK-ANA-PENCERE-01): phone windows join it, it moves with its group and Shift separates it like any other; resizing it follows the same
rule as resizing a phone window (MANYETIK-BOYUT-01, MANYETIK-BOYUT-02)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from .window_memory import load_magnet_hint, save_magnet_hint

from . import magnet_geometry as geo
from ...ports import resizing
from . import magnet_proxy
from . import magnet_win32 as w32
from .magnet_links import Links
from .window_fit import lock_setting
from .scale import notifier as text_size

WMSZ_LEFT, WMSZ_RIGHT, WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT, WMSZ_BOTTOM, WMSZ_BOTTOMLEFT, WMSZ_BOTTOMRIGHT = 1, 2, 3, 4, 5, 6, 7, 8


class MagnetManager(QObject):
    changed = Signal()                       # a link was made or undone, or windows were moved or resized by the group: the lines look again
    first_link = Signal(object)              # the very first magnetic join (once ever, remembered): the window that was moved, for the one-time Shift note

    def __init__(self, adapter=w32):
        super().__init__()
        self._os = adapter
        self.links = Links()
        self._wins: dict = {}                # hwnd -> window
        self._drag: dict | None = None
        self._hint_done = load_magnet_hint()
        text_size.changed.connect(self._text_size_changed)
        self._before: dict = {}
        lock_setting.changing.connect(self._lock_changing)
        lock_setting.changed.connect(self._lock_changed)

    def _lock_changing(self, _on) -> None:
        """The window-ratio lock is about to be switched: note where the windows are (MANYETIK-KILIT-01)."""
        self._before = {h: self._os.visible_rect(h) for h in self._live()}

    def _lock_changed(self, _on) -> None:
        """The lock was switched and the phone windows took (or kept) their shapes, each around its own centre: once they are done the joined windows are put flush again along their links,
        so nothing overlaps and no gap opens; the links, the turquoise lines and the sizes the windows took stay."""
        QTimer.singleShot(0, self._reflow_after_lock)

    def _reflow_after_lock(self) -> None:
        before, self._before = self._before, {}
        live = self._live()
        old = {h: r for h, r in before.items() if h in live}
        now = {h: self._os.visible_rect(h) for h in live}
        if not old:
            return
        edges = self.links.pairs()
        scale = max((self._os.scale_of(h) for h in old), default=1.0)
        placed = geo.reflow(old, {h: now[h] for h in old}, edges, self._os.work_areas(), scale)
        for h, r in placed.items():
            if r != now[h]:
                self._os.set_visible_rect(h, r, self._os.borders(h))
        rects = {h: self._os.visible_rect(h) for h in live}
        for a, b, _side in self.links.pairs():
            if a in rects and b in rects and geo.contact(rects[a], rects[b], scale) is None:
                self.links.drop(a, b)
        self.changed.emit()
        QTimer.singleShot(450, self._after_layout)               # a window the screen rule moves later (a group taller than the monitor leaves a window off it): a join that then does not touch is undone, never kept as a fake

    def _text_size_changed(self) -> None:
        """The text size changed: the windows took the room their bars and words now need. A little later the joins whose edges no longer touch are undone (nothing is moved: the windows keep what
        their layout asked for)."""
        QTimer.singleShot(400, self._after_layout)

    def _after_layout(self) -> None:
        rects = {h: self._os.visible_rect(h) for h in self._live()}
        for a, b, _side in self.links.pairs():
            if a not in rects or b not in rects or geo.contact(rects[a], rects[b], self._os.scale_of(a)) is None:
                self.links.drop(a, b)
        self.changed.emit()

    # ---- the windows -----------------------------------------------------------------------------------------------------------------

    def register(self, win) -> int:
        h = int(win.winId())
        self._wins[h] = win
        return h

    def unregister(self, win) -> None:
        h = self.key(win)
        self._wins.pop(h, None)
        if self.links.remove(h):
            self.changed.emit()

    @staticmethod
    def key(win) -> int:
        return int(win.winId())

    def window(self, h: int):
        return self._wins.get(h)

    def _live(self) -> list:
        return [h for h, w in self._wins.items() if w.isVisible() and not self._os.is_zoomed_or_iconic(h) and not w.isFullScreen()]

    def visible_rect(self, h: int) -> tuple:
        return self._os.visible_rect(h)

    def refresh_states(self) -> None:
        """A window was maximised, minimised or made full screen: it leaves its links."""
        gone = [h for h in list(self._wins) if h not in self._live() and self.links.neighbours(h)]
        for h in gone:
            self.links.remove(h)
        if gone:
            self.changed.emit()

    # ---- a drag of the user ----------------------------------------------------------------------------------------------------------

    def enter(self, win) -> None:
        h = self.key(win)
        live = self._live()
        self._drag = {"h": h, "free": self._os.shift_held(), "scale": self._os.scale_of(h), "works": self._os.work_areas(),
                      "live": set(live), "now": {}, "start": {x: self._os.visible_rect(x) for x in live}, "borders": {x: self._os.borders(x) for x in live}, "group": {h} if self._os.shift_held() else self.links.group(h)}

    def _preview_step(self, d: dict, rect) -> bool:
        """The group preview (off unless KASA_MIRROR_MAGNET_PREVIEW=1): the group is shown at its new layout by ONE light window and the real windows stay as they are until the edge is let go. True when
        the preview took this step (the held window's rectangle is given back unchanged, so nothing real is resized now)."""
        p = d.get("preview")
        if p is None:
            if d.get("preview_off") or not magnet_proxy.enabled():
                return False
            try:
                members = {m: (self._wins[m], d["start"][m]) for m in d["group"] if m in d["start"] and m in self._wins}
                if len(members) < 2 or len({self._os.scale_of(m) for m in members}) != 1:
                    raise RuntimeError("one window, or windows of different scales")
                p = magnet_proxy.GroupPreview()
                p.begin(members)
                d["preview"] = p
                resizing.preview = True
            except Exception:                                    # anything that goes wrong: the normal way, this drag and the next
                d["preview_off"] = True
                return False
        try:
            p.layout(d["now"])
        except Exception:
            self._end_preview(d)
            d["preview_off"] = True
            return False
        h = d["h"]
        left, top, right, bottom = self._os.to_window(d["start"][h], d["borders"][h])
        rect.left, rect.top, rect.right, rect.bottom = left, top, right, bottom          # (the window under the pointer is not resized now: the preview shows its new size)
        return True

    def _end_preview(self, d: dict) -> None:
        """The edge was let go (or the preview failed): the real windows go to the layout the preview showed, in one go, and are drawn once with the full filter."""
        p = d.pop("preview", None)
        if p is None:
            return
        resizing.preview = False
        b = d["borders"]
        final = d.get("now") or {}
        try:
            self._put([(m, r, b[m]) for m, r in final.items() if m in b])
            for m in final:
                win = self._wins.get(m)
                if win is not None:
                    win.repaint()
        finally:
            p.finish()

    def _put(self, moves: list) -> None:
        """Put the other windows of the group at their places: all in one go (no window is seen half-way, the group moves as one piece), the one that is already there not touched."""
        batch = getattr(self._os, "set_visible_rects", None)
        if batch is not None:
            batch(moves)
        else:
            for m, r, bm in moves:
                self._os.set_visible_rect(m, r, bm)

    def _release_holds(self, rects: dict, scale: float) -> None:
        for a, b in self.links.held_pairs():
            if a in rects and b in rects and geo.gap_released(rects[a], rects[b], scale):
                self.links.release(a, b)

    def moving(self, win, rect) -> bool:
        """WM_MOVING: `rect` (a RECT: the window rectangle the user is dragging to) is rewritten when the window is pulled to a neighbour or an edge. Windows linked to it follow."""
        d = self._drag
        if d is None or d["h"] != self.key(win):
            self.enter(win)
            d = self._drag
        h, b, start = d["h"], d["borders"], d["start"]
        if h not in start:
            return False
        prop = self._os.to_visible((rect.left, rect.top, rect.right, rect.bottom), b[h])
        dx, dy = prop[0] - start[h][0], prop[1] - start[h][1]
        if d["free"]:
            return False
        group = d["group"]
        members = {m: geo.shifted(start[m], dx, dy) for m in group if m in start}
        outside = [(o, start[o]) for o in start if o not in group]
        self._release_holds(start, d["scale"])
        ignore = {o for o, _r in outside if any(self.links.held(m, o) for m in group)}
        sx, sy = geo.snap(list(members.values()), outside, d["works"], d["scale"], ignore)
        dx, dy = dx + sx, dy + sy
        d["now"] = {m: geo.shifted(start[m], dx, dy) for m in group if m in start}
        self._put([(m, d["now"][m], b[m]) for m in group if m != h and m in start])
        win_rect = self._os.to_window(geo.shifted(start[h], dx, dy), b[h])
        changed = win_rect != (rect.left, rect.top, rect.right, rect.bottom)
        rect.left, rect.top, rect.right, rect.bottom = win_rect
        self.changed.emit()
        return changed

    def sizing(self, win, edge: int, rect) -> bool:
        """WM_SIZING (after the picture's aspect ratio has been applied): the window is resized the way Windows does it (the held edge or corner moves, the opposite one stays: its rectangle is
        not touched here). The windows joined to an edge that moves are carried by as much as that edge moved, the others stay: the same rule for the main window and the phone windows."""
        d = self._drag
        if d is None or d["h"] != self.key(win):
            self.enter(win)
            d = self._drag
        h, b, start, group = d["h"], d["borders"], d["start"], d["group"]
        d["sized"] = True
        if len(group) < 2 or h not in start:
            return False
        new = self._os.to_visible((rect.left, rect.top, rect.right, rect.bottom), b[h])
        if lock_setting.enabled:                               # the window-ratio lock is on: the joined windows grow and shrink as ONE piece, every window by the same factor
            return self._scale_group(win, edge, rect, new)
        edges = [p for p in self.links.pairs() if p[0] in group and p[1] in group]
        moved = {m: geo.shifted(start[m], dx, dy) for m, (dx, dy) in geo.carried(edges, h, start[h], new).items() if m in start}
        d["now"] = {**moved, h: new}
        if self._preview_step(d, rect):
            self.changed.emit()
            return True
        self._put([(m, r, b[m]) for m, r in moved.items()])
        self.changed.emit()
        return False

    def _scale_group(self, win, edge: int, rect, new: tuple) -> bool:
        """The group is scaled about the corner or side of its bounding box OPPOSITE to the held edge (that side never moves), by the one factor that puts the held edge where the pointer is;
        every window keeps its own shape and every shared edge stays flush (no gap opens). The main window and the phone windows are treated alike."""
        d = self._drag
        h, b, start, group = d["h"], d["borders"], d["start"], d["group"]
        fixed = d.get("fixed_scale")                                 # what does not change while the pointer moves is worked out once per drag (the smallest sizes are measured on the real windows)
        if fixed is None or fixed[0] != edge:
            rects = {m: start[m] for m in group if m in start}
            lo, hi = geo.scale_limits(rects, {m: self._wins[m].magnet_min_size() for m in rects}, d["works"])
            fixed = d["fixed_scale"] = (edge, rects, geo.group_anchor(edge, geo.bounding(rects.values())), lo, hi)
        _edge, rects, anchor, lo, hi = fixed
        s = geo.held_scale(edge, anchor, start[h], new)
        scaled = geo.scale_about(rects, anchor, max(lo, min(hi, s)))
        d["now"] = dict(scaled)
        if self._preview_step(d, rect):
            self.changed.emit()
            return True
        self._put([(m, r, b[m]) for m, r in scaled.items() if m != h])
        win_rect = self._os.to_window(scaled[h], b[h])
        changed = win_rect != (rect.left, rect.top, rect.right, rect.bottom)
        rect.left, rect.top, rect.right, rect.bottom = win_rect
        self.changed.emit()
        return changed

    def in_resize(self) -> bool:
        """A window is being resized right now (the lines then follow the geometry only; the stacking is worked out again when the user lets go)."""
        return bool(self._drag and self._drag.get("sized"))

    def leader(self):
        """The window the user is dragging right now (its joined windows follow it), or None."""
        return self._wins.get(self._drag["h"]) if self._drag else None

    def exit(self, win) -> None:
        """The user let go: windows that touch are linked; a window moved with Shift left its links."""
        d, self._drag = self._drag, None
        if d is None:
            return
        self._end_preview(d)
        h = d["h"]
        if d["free"]:
            for o in list(self.links.neighbours(h)):
                self.links.unlink(h, o)                      # left on purpose: held, so it does not link again while it still touches
        live = self._live()
        rects = {x: self._os.visible_rect(x) for x in live}
        if d.get("sized"):                                  # resized: a link whose edges no longer touch (the window grew away from a joined edge that stayed) goes without a hold
            for a, o, _side in self.links.pairs():
                if a in d["group"] and o in d["group"] and (a not in rects or o not in rects or geo.contact(rects[a], rects[o], d["scale"]) is None):
                    self.links.drop(a, o)
        self._release_holds(rects, d["scale"])
        for m in d["group"]:
            for o in rects:
                if o == m or m not in rects or d["free"] and m != h:
                    continue
                c = geo.contact(rects[m], rects[o], d["scale"])
                if c is not None and not self.links.linked(m, o) and self.links.link(m, o, c[0]) and not self._hint_done:
                    self._hint_done = True
                    save_magnet_hint()
                    self.first_link.emit(self._wins.get(h))
        self.changed.emit()

    # ---- what the lines ask ------------------------------------------------------------------------------------------------------------

    def pairs(self) -> list:
        """[(window a, window b, side of a, a's visible rectangle, b's visible rectangle, scale)] for every link that can be drawn now (both windows on screen)."""
        out = []
        d = self._drag
        live = d["live"] if d is not None else set(self._live())          # (nothing is minimised or maximised in the middle of a drag)
        now = d["now"] if d is not None else {}                           # where the dragged group has just been put: no need to ask Windows for it at every step
        for a, b, side in self.links.pairs():
            if a in live and b in live:
                out.append((self._wins[a], self._wins[b], side, now.get(a) or self._os.visible_rect(a), now.get(b) or self._os.visible_rect(b),
                            d["scale"] if d is not None else self._os.scale_of(a)))
        return out

    def stacking(self, a, b) -> tuple:
        """(the higher window, the lower window) of a pair in Windows' own stacking order: a line sits directly above the higher one."""
        return self._os.stacking(self.key(a), self.key(b))

    def covering(self, low: int, high: int, ignore: set) -> list:
        return self._os.covering(low, high, ignore)

    def put_above(self, line: int, ref: int) -> None:
        self._os.put_above(line, ref)

    def group_size(self, win) -> int:
        return len(self.links.group(self.key(win)))
