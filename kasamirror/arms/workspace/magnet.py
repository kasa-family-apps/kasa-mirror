# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The control centre of magnetic windows (MANYETIK-PENCERE-FIKRI-01): windows of their own (floating windows) pull flush against each other and against the free area of the
monitors, link, move together and are resized together. It only coordinates; the arithmetic is magnet_geometry.py, who is linked to whom is magnet_links.py, what Windows says is
magnet_win32.py, what is drawn is magnet_lines.py, and the hook in the window is magnet_window.py.

What the user does and what happens:
  moves a window       it is pulled flush to near windows (all four edges) and to the monitors' free areas (single windows and whole groups); the windows linked to it move with it. Linked edges are shown by turquoise lines (magnet_lines.py)
  lets go              windows that touch (a shared segment, edges flush) are linked, unless that pair was unlinked and has not been moved apart since
  resizes a window     (its picture keeps the phone's aspect ratio) every linked window is scaled by the same factor about the same fixed point: edges stay flush, every shape stays
  holds Shift          the window moves on its own and leaves ALL its links (and only its own: the others keep theirs); the pairs it left are not linked again until they have been moved apart
A window that is maximised, minimised, full screen, closed or returned to the main window loses its links."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from .window_memory import load_magnet_hint, save_magnet_hint

from . import magnet_geometry as geo
from . import magnet_win32 as w32
from .magnet_links import Links

WMSZ_LEFT, WMSZ_RIGHT, WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT, WMSZ_BOTTOM, WMSZ_BOTTOMLEFT, WMSZ_BOTTOMRIGHT = 1, 2, 3, 4, 5, 6, 7, 8
_LEFT_EDGES = (WMSZ_LEFT, WMSZ_TOPLEFT, WMSZ_BOTTOMLEFT)
_TOP_EDGES = (WMSZ_TOP, WMSZ_TOPLEFT, WMSZ_TOPRIGHT)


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
                      "start": {x: self._os.visible_rect(x) for x in live}, "borders": {x: self._os.borders(x) for x in live}, "group": {h} if self._os.shift_held() else self.links.group(h)}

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
        for m in group:
            if m == h or m not in start:
                continue
            self._os.set_visible_rect(m, geo.shifted(start[m], dx, dy), b[m])
        win_rect = self._os.to_window(geo.shifted(start[h], dx, dy), b[h])
        changed = win_rect != (rect.left, rect.top, rect.right, rect.bottom)
        rect.left, rect.top, rect.right, rect.bottom = win_rect
        self.changed.emit()
        return changed

    def sizing(self, win, edge: int, rect) -> bool:
        """WM_SIZING (after the picture's aspect ratio has been applied): every window linked to this one is scaled by the same factor about the same fixed point."""
        d = self._drag
        if d is None or d["h"] != self.key(win):
            self.enter(win)
            d = self._drag
        h, b, start, group = d["h"], d["borders"], d["start"], d["group"]
        if len(group) < 2 or h not in start:
            return False
        old = start[h]
        new = self._os.to_visible((rect.left, rect.top, rect.right, rect.bottom), b[h])
        s = geo.height(new) / max(1, geo.height(old)) if edge in (WMSZ_TOP, WMSZ_BOTTOM) else geo.width(new) / max(1, geo.width(old))
        anchor = (old[2] if edge in _LEFT_EDGES else old[0], old[3] if edge in _TOP_EDGES else old[1])
        rects = {m: start[m] for m in group if m in start}
        mins = {m: self._wins[m].magnet_min_size() for m in rects}
        lo, hi = geo.scale_limits(rects, anchor, mins, d["works"])
        sc = max(lo, min(hi, s))
        scaled = geo.scale_about(rects, anchor, sc)
        for m, r in scaled.items():
            if m != h:
                self._os.set_visible_rect(m, r, b[m])
        win_rect = self._os.to_window(scaled[h], b[h])
        changed = win_rect != (rect.left, rect.top, rect.right, rect.bottom)
        rect.left, rect.top, rect.right, rect.bottom = win_rect
        self.changed.emit()
        return changed

    def exit(self, win) -> None:
        """The user let go: windows that touch are linked; a window moved with Shift left its links."""
        d, self._drag = self._drag, None
        if d is None:
            return
        h = d["h"]
        if d["free"]:
            for o in list(self.links.neighbours(h)):
                self.links.unlink(h, o)                      # left on purpose: held, so it does not link again while it still touches
        live = self._live()
        rects = {x: self._os.visible_rect(x) for x in live}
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
        live = set(self._live())
        for a, b, side in self.links.pairs():
            if a in live and b in live:
                out.append((self._wins[a], self._wins[b], side, self._os.visible_rect(a), self._os.visible_rect(b), self._os.scale_of(a)))
        return out

    def group_size(self, win) -> int:
        return len(self.links.group(self.key(win)))
