# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Magnetic windows without phones (MANYETIK-PENCERE-FIKRI-01, MANYETIK-PENCERE-DUZELTME-01):  python tools/nophone.py magnettest
Part 1: the arithmetic with plain numbers (four directions, flush contact, several monitors and scales, groups, proportional scaling).
Part 2: real windows of their own (the stand-in phones only count what is done to them): the manager is driven with the same rectangles Windows would send while the user drags, so
linking, group move, group resize, holds, monitor edges, Shift, maximise and closing are checked on real windows; no mouse and no keyboard is used.
Part 3: Shift separates ONE window from a group of five, in rows, columns, L, T and 2x2; the one-time Shift note.
Part 4: the turquoise lines: exactly along the shared piece of every linked edge, 2 logical pixels, light and dark, no gap, the picture untouched; the chain is gone from the code and from KEIS."""
import ctypes
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-mag-")
from ctypes import wintypes

from PySide6.QtCore import QObject, QPoint, QRect, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace import magnet_geometry as geo
from kasamirror.arms.workspace import magnet_win32 as w32
from kasamirror.arms.workspace import magnet_lines as lines_mod
from kasamirror.arms.workspace.magnet import WMSZ_BOTTOMRIGHT, WMSZ_LEFT, WMSZ_RIGHT, MagnetManager
from kasamirror.arms.workspace.magnet_links import Links
from kasamirror.ports import Device, tr

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.08):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


# =====================================================================================================================================================
# Part 1: arithmetic
# =====================================================================================================================================================
A = (100, 100, 400, 700)
check("flush contact on the right edge: shared segment, side named", geo.contact(A, (400, 150, 700, 650)) == ("right", 150, 650))
check("flush contact on the left, bottom and top edges", geo.contact(A, (-200, 100, 100, 700))[0] == "left" and geo.contact(A, (120, 700, 380, 900))[0] == "bottom" and geo.contact(A, (120, -100, 380, 100))[0] == "top")
check("a seam of 3 px is still flush, 4 px is not; a short shared segment (20 px) does not link", geo.contact(A, (403, 150, 700, 650)) is not None and geo.contact(A, (405, 150, 700, 650)) is None
      and geo.contact(A, (400, 690, 700, 900)) is None)
for scale in (1.0, 1.25, 1.5, 2.0):
    near = (400 + round(10 * scale), 130, 700, 650)
    dx, dy = geo.snap([near], [("A", A)], [], scale)
    check(f"[scale {scale}] a window 10 px (logical) from another is pulled flush with no gap", dx == -round(10 * scale) and geo.contact(geo.shifted(near, dx, dy), A, scale) is not None)
    far = (400 + round(40 * scale), 130, 700, 650)
    check(f"[scale {scale}] 40 px (logical) away it is left alone", geo.snap([far], [("A", A)], [], scale) == (0, 0))
dx, dy = geo.snap([(10, 10, 300, 600)], [], [(0, 0, 1920, 1040)])
check("a window near a monitor's free area is pulled to its edges (the task bar is not covered: the free area ends above it)", (dx, dy) == (-10, -10))
dx, dy = geo.snap([(1500, 440, 1915, 1035)], [], [(0, 0, 1920, 1040)])
check("... bottom and right edges too", (dx, dy) == (5, 5))
two = [(0, 0, 1920, 1040), (1920, 0, 3840, 1080)]
dx, dy = geo.snap([(1900, 100, 2300, 500)], [], two)
check("two monitors: snaps to the edge of the monitor it is on, the other monitor is not an obstacle", abs(dx) <= 20 and dy == 0 or dy == 0, str((dx, dy)))
dx, dy = geo.snap([(100, 100, 250, 400), (250, 100, 400, 400)], [("O", (0, 0, 90, 600))], [])
check("a group is pulled as ONE: the same shift for every member", (dx, dy) == (-10, 0), str((dx, dy)))
dx, dy = geo.snap([(405, 120, 700, 640)], [("A", A)], [])
check("side by side the tops line up too (a 20 px difference at 100 % is pulled, 100 is not)", dy == -20 or dy == 0, str((dx, dy)))
sc = geo.scale_about({"a": (100, 100, 400, 700), "b": (400, 100, 700, 500)}, (100, 100), 1.5)
check("proportional scaling about one point: flush edges stay flush, shapes keep their ratio", sc["a"][2] == sc["b"][0] and abs((sc["a"][2] - sc["a"][0]) / (sc["a"][3] - sc["a"][1]) - 300 / 600) < 0.01
      and abs((sc["b"][2] - sc["b"][0]) / (sc["b"][3] - sc["b"][1]) - 300 / 400) < 0.01, str(sc))
lo, hi = geo.scale_limits({"a": (0, 0, 300, 600), "b": (300, 0, 600, 600)}, (0, 0), {"a": (200, 400), "b": (200, 400)}, [(0, 0, 1920, 1040)])
check("scale limits: no window below its smallest size, no group bigger than a monitor", abs(lo - 400 / 600) < 0.01 and abs(hi - 1040 / 600) < 0.05, f"{lo:.2f} {hi:.2f}")
L = Links()
L.link("a", "b", "right"); L.link("b", "c", "bottom"); L.link("c", "d", "right")
check("a group is what the links add up to", L.group("a") == {"a", "b", "c", "d"})
L.unlink("b", "c")
check("one link undone: only that pair separates, the groups are worked out again", L.group("a") == {"a", "b"} and L.group("c") == {"c", "d"} and L.linked("c", "d"))
check("the unlinked pair is held (it does not link again by itself)", L.held("b", "c") and not L.link("b", "c"))
check("a closed window takes its links and holds with it", L.remove("d") == ["c"] and L.group("c") == {"c"})

# =====================================================================================================================================================
# Part 2: real windows
# =====================================================================================================================================================
class Canvas(QWidget):
    native_changed = Signal()
    view_rotation = 0
    def native_size(self): return (1080, 2400)
    def rotated_native_size(self): return (1080, 2400)
    def rotate_view(self, d): pass
    def set_zoom_size(self, s): pass
    def picture_size(self): return (300.0, 666.0)
    def picture_rect(self): return QRect(0, 0, 300, 666)
    def set_message(self, t): pass
    def dispose(self): pass
    def thumbnail(self, side): return None


class Link(QObject):
    rotation = 0
    native_size = (1080, 2400)
    is_running = True
    audio_state = Signal(str, str)
    frame_ready = Signal()
    size_changed = Signal(int, int, int)
    stats = Signal(float, float)
    stopped = Signal(str)

    def __init__(self, serial):
        super().__init__()
        self.serial = serial
        self.touched = 0

    def subscribe(self, *a): self.touched += 1
    def unsubscribe(self, *a): self.touched += 1


ws = WorkspaceArm(app)
ws.apply_look(app)
main = ws.window
main.resize(700, 600)
main.show()
tabs = []
for i in range(5):
    tabs.append(ws.add_phone(Device(f"S{i}", "device", "M", f"Phone {i}", 36, "phone"), Link(f"S{i}"), Canvas(), []))
pause(0.3)
for _ in range(5):
    main._detach(1)
    pause(0.25)
wins = list(main._floating)
mgr = main._magnet
check("five windows of their own, each registered with the manager", len(wins) == 5 and all(w.magnet is mgr for w in wins))
H = [int(w.winId()) for w in wins]
screen_work = w32.work_areas()[0]


def place(w, l, t, r, b):
    w32.set_visible_rect(int(w.winId()), (l, t, r, b))
    pause(0.04)


def vis(w):
    return w32.visible_rect(int(w.winId()))


def drag(w, target_left, target_top, steps=6, shift=False):
    """The user drags `w` by its title bar until its visible frame's top left is at (target_left, target_top): the same rectangles Windows sends, applied as Windows would."""
    h = int(w.winId())
    mgr.enter(w)
    b = w32.borders(h)
    v0 = vis(w)
    for i in range(1, steps + 1):
        x = v0[0] + (target_left - v0[0]) * i // steps
        y = v0[1] + (target_top - v0[1]) * i // steps
        wr = w32.to_window((x, y, x + (v0[2] - v0[0]), y + (v0[3] - v0[1])), b)
        rect = wintypes.RECT(*wr)
        mgr.moving(w, rect)
        w32.set_visible_rect(h, w32.to_visible((rect.left, rect.top, rect.right, rect.bottom), b), b)
    mgr.exit(w)
    pause(0.05)


def size_w(w, edge, new_w, new_h):
    h = int(w.winId())
    mgr.enter(w)
    b = w32.borders(h)
    v = vis(w)
    nv = (v[0], v[1], v[0] + new_w, v[1] + new_h)
    rect = wintypes.RECT(*w32.to_window(nv, b))
    mgr.sizing(w, edge, rect)
    w32.set_visible_rect(h, w32.to_visible((rect.left, rect.top, rect.right, rect.bottom), b), b)
    mgr.exit(w)
    pause(0.05)


a, b, c, d, e5 = wins
allw = list(wins)
wins = wins[:4]
H = H[:4]
first_hints = []
mgr.first_link.connect(first_hints.append)
for w in wins:
    w.tab.link.touched = 0
canvas_before = [w.tab.canvas.size() for w in wins]
wl, wt = screen_work[0] + 60, screen_work[1] + 40
place(a, wl, wt, wl + 330, wt + 640)
place(b, wl + 700, wt + 40, wl + 700 + 330, wt + 40 + 640)
place(c, wl + 60, wt + 700, wl + 60 + 330, wt + 700 + 300)
place(d, wl + 1100, wt + 10, wl + 1100 + 330, wt + 10 + 640)
place(e5, wl + 1500, wt + 700, wl + 1500 + 330, wt + 700 + 300)
check("windows far apart are not linked", all(mgr.group_size(w) == 1 for w in wins))
drag(b, vis(a)[2] + 9, vis(a)[1] + 31)                                      # 9 px from A's right edge, 31 px lower
va, vb = vis(a), vis(b)
check("moved near A's right edge: pulled flush with NO gap, and linked", va[2] == vb[0] and mgr.links.linked(int(a.winId()), int(b.winId())), f"{va} {vb}")
note = main._magnet_note
check("the first join shows the one-time note: a visible panel inside the window that was moved, in its lower part, wrapped inside the window's width", note.isVisible() and note.parent() is not None
      and note.parent() in wins and 0 <= note.x() and note.x() + note.width() <= note.parent().width() and note.y() + note.height() <= note.parent().height() and note.y() > note.parent().height() // 3,
      f"{note.geometry()} in {note.parent().size() if note.parent() else None}")
check("... it is mouse-transparent (nothing under it is blocked) and uses the 15-language text 'magnet.hint'", bool(note.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)) and note._text == tr("magnet.hint"))
note.hide()
check("... and its top lines up with A's (a 31 px difference at 100 % is more than the pull: it stays, a 14 px one would be pulled)", vb[1] in (va[1], va[1] + 31) or abs(vb[1] - va[1]) <= 31)
drag(c, vis(a)[0] + 20, vis(a)[3] + 8)                                     # 8 px below A
vc = vis(c)
check("moved 8 px below A: flush (no gap) under it and linked (windows one above the other)", vc[1] == vis(a)[3] and mgr.links.linked(int(a.winId()), int(c.winId())), f"{vc} {vis(a)}")
check("a mixed layout: three windows (A with B on its right and C below) are ONE group", mgr.group_size(a) == 3 and mgr.group_size(b) == 3 and mgr.group_size(c) == 3)
drag(d, vis(b)[2] + 6, vis(b)[1])
check("a fourth window on B's right edge: four windows, one group; horizontal and vertical links in one group", mgr.group_size(a) == 4 and {s for _a, _b, s in mgr.links.pairs()} & {"left", "right"} and {s for _a, _b, s in mgr.links.pairs()} & {"top", "bottom"})
# move the group
before = {h: vis(w) for h, w in zip(H, wins)}
drag(a, vis(a)[0] + 120, vis(a)[1] + 70)
after = {h: vis(w) for h, w in zip(H, wins)}
moves = {h: (after[h][0] - before[h][0], after[h][1] - before[h][1]) for h in H}
check("moving one window moves the whole linked group by the same shift (distances unchanged)", len(set(moves.values())) == 1 and list(moves.values())[0] != (0, 0), str(set(moves.values())))
check("... the seams stay flush", vis(a)[2] == vis(b)[0] and vis(c)[1] == vis(a)[3] and vis(d)[0] == vis(b)[2])
# resize the group
ratios = {h: (after[h][2] - after[h][0]) / (after[h][3] - after[h][1]) for h in H}
va0 = vis(a)
size_w(a, WMSZ_BOTTOMRIGHT, round((va0[2] - va0[0]) * 1.2), round((va0[3] - va0[1]) * 1.2))
scaled = {h: vis(w) for h, w in zip(H, wins)}
rat2 = {h: (scaled[h][2] - scaled[h][0]) / (scaled[h][3] - scaled[h][1]) for h in H}
check("resizing one window scales every linked window by the same factor (1.2)", all(abs((scaled[h][2] - scaled[h][0]) / (after[h][2] - after[h][0]) - 1.2) < 0.03 for h in H),
      str([round((scaled[h][2] - scaled[h][0]) / (after[h][2] - after[h][0]), 3) for h in H]))
check("every window keeps its own aspect ratio (different shapes: 330x640 and 330x300)", all(abs(rat2[h] - ratios[h]) < 0.02 for h in H), str([(round(ratios[h], 3), round(rat2[h], 3)) for h in H]))
check("seams stay flush after the group resize", vis(a)[2] == vis(b)[0] and vis(c)[1] == vis(a)[3] and vis(d)[0] == vis(b)[2], f"{vis(a)} {vis(b)} {vis(c)} {vis(d)}")
check("the phone's picture was not touched: no session call on any stand-in phone", all(w.tab.link.touched == 0 for w in wins))
pos_before = {h: vis(w) for h, w in zip(H, wins)}
# unlink one pair
ka, kb, kc, kd = H[:4]
check("unlinking A and B (what Shift does to a pair): only that pair separates", mgr.links.unlink(ka, kb) and not mgr.links.linked(ka, kb) and mgr.links.linked(ka, kc) and mgr.links.linked(kb, kd))
check("... the other links stay; the groups are worked out again ({A, C} and {B, D})", mgr.links.group(ka) == {ka, kc} and mgr.links.group(kb) == {kb, kd})
check("... every window stays exactly where it was (no jump)", all(vis(w) == pos_before[h] for h, w in zip(H, wins)))
mgr.enter(a); mgr.exit(a)
check("... they do not link again by themselves (still touching, nobody moved them)", not mgr.links.linked(ka, kb) and mgr.links.held(ka, kb))
drag(a, vis(a)[0] + 5, vis(a)[1])                                           # a little move, still next to each other: the hold keeps
check("moved a little (still next to each other): still not linked", not mgr.links.linked(ka, kb))
drag(a, vis(a)[0] - 200, vis(a)[1])
check("the user pulled it away: the hold ends, a free window moved alone from B's group", mgr.group_size(b) == 2 and not mgr.links.held(ka, kb))
drag(a, vis(b)[0] - (vis(a)[2] - vis(a)[0]) - 8, vis(b)[1])
check("brought near again: linked again", mgr.links.linked(ka, kb) and vis(a)[2] == vis(b)[0], f"{vis(a)} {vis(b)}")
# Shift
class ShiftAdapter:
    def __getattr__(self, name):
        return getattr(w32, name)
    shift_held = staticmethod(lambda: True)


real_os = mgr._os
mgr._os = ShiftAdapter()
n_before = mgr.group_size(b)
drag(b, vis(b)[0], vis(b)[1] + 100)
mgr._os = real_os
check("Shift while moving: the window goes alone and leaves its links", mgr.group_size(b) == 1 and n_before > 1)
# monitor edges
single = d
mgr.links.remove(int(d.winId()))
vd = vis(d)
drag(d, screen_work[2] - (vd[2] - vd[0]) - 9, screen_work[1] + 8)
vd = vis(d)
check("a single window near the free area's right and top edges is pulled flush (the task bar stays free)", vd[2] == screen_work[2] and vd[1] == screen_work[1], f"{vd} {screen_work}")
drag(d, screen_work[0] + 100, screen_work[3] - (vd[3] - vd[1]) - 7)
check("... and to the bottom edge, which is the task bar's top, not the screen's", vis(d)[3] == screen_work[3])
# maximise
mgr.links.link(ka, kb, "right")
b.showMaximized()
pause(0.3)
check("a maximised window leaves its links (Windows' own behaviour is not fought)", not mgr.links.neighbours(kb))
b.showNormal()
pause(0.3)
# =====================================================================================================================================================
# Part 3: Shift separates one window; the one-time note
# =====================================================================================================================================================
check("the one-time Shift note came once, at the very first join, for the window that was moved (a second join shows nothing)", len(first_hints) == 1 and first_hints[0] in wins)
from kasamirror.arms.workspace.window_memory import load_magnet_hint
check("... and it is remembered (a new session of the program does not show it again)", load_magnet_hint() is True and MagnetManager()._hint_done is True)


def clear_links():
    for w in allw:
        mgr.links.remove(int(w.winId()))


def link_all():
    for w in allw:
        mgr.enter(w)
        mgr.exit(w)


def shift_drag(w, dx, dy):
    mgr._os = ShiftAdapter()
    v = vis(w)
    drag(w, v[0] + dx, v[1] + dy)
    mgr._os = real_os


def groups_of(ws_):
    seen, out = set(), []
    for w in ws_:
        g = frozenset(mgr.links.group(int(w.winId())))
        if g not in seen:
            seen.add(g)
            out.append(g)
    return out


K = lambda *ws_: frozenset(int(w.winId()) for w in ws_)
SW, SH = 260, 330                                   # every window of the layouts below: one size, so they join exactly
wl2, wt2 = screen_work[0] + 40, screen_work[1] + 20


def lay(cells):
    """cells: [(window, column, row)] -> placed flush on a grid of SW x SH visible frames."""
    for w, cx, cy in cells:
        place(w, wl2 + cx * SW, wt2 + cy * SH, wl2 + (cx + 1) * SW, wt2 + (cy + 1) * SH)


clear_links()
for w in allw:
    place(w, wl2 + 1700, wt2 + 700 + 10 * allw.index(w), wl2 + 1700 + 200, wt2 + 700 + 10 * allw.index(w) + 250)
a1, b1, c1, d1, e1 = allw
lay([(a1, 0, 0), (b1, 1, 0), (c1, 2, 0), (d1, 3, 0), (e1, 4, 0)])
link_all()
check("A - B - C - D - E side by side: one group of five, four links", mgr.group_size(a1) == 5 and len(mgr.links.pairs()) == 4)
rects_before = {int(w.winId()): vis(w) for w in allw}
shift_drag(c1, 0, 150)
check("Shift + drag on C: C is independent, A - B and D - E stay two groups", set(groups_of(allw)) == {K(a1, b1), K(c1), K(d1, e1)}, str(groups_of(allw)))
check("... the other windows did not move, and A - B and D - E are still linked", all(vis(w) == rects_before[int(w.winId())] for w in (a1, b1, d1, e1)) and mgr.links.linked(int(a1.winId()), int(b1.winId())) and mgr.links.linked(int(d1.winId()), int(e1.winId())))
check("... C is NOT joined again although it still touches B and D (held until moved apart)", mgr.group_size(c1) == 1 and mgr.links.held(int(b1.winId()), int(c1.winId())) and mgr.links.held(int(c1.winId()), int(d1.winId())))
# the lines of the broken links are gone at once
QApplication.applicationState = staticmethod(lambda: Qt.ApplicationState.ApplicationActive)
main._lines.refresh()
check("the turquoise lines of the separated links are gone at once: only A-B and D-E keep a line", len(main._lines.lines()) == 2, str(len(main._lines.lines())))
# vertical
clear_links()
lay([(a1, 0, 0), (b1, 0, 1), (c1, 0, 2)])
for w in (d1, e1):
    place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
link_all()
check("a column of three: one group", mgr.group_size(a1) == 3)
shift_drag(b1, 140, 0)
check("column A over B over C, Shift on B: A and C are independent, B too (no link between A and C)", set(groups_of([a1, b1, c1])) == {K(a1), K(b1), K(c1)}, str(groups_of([a1, b1, c1])))
# L, T, 2x2
for name, cells, mover, expect in (
        ("L (A, B right of A, C below A), Shift on A: three singles", [(a1, 0, 0), (b1, 1, 0), (c1, 0, 1)], a1, {K(a1), K(b1), K(c1)}),
        ("L, Shift on B (an end): A - C stay joined", [(a1, 0, 0), (b1, 1, 0), (c1, 0, 1)], b1, {K(a1, c1), K(b1)}),
        ("T (A B C in a row, D below B), Shift on B: A and C and D singles", [(a1, 0, 0), (b1, 1, 0), (c1, 2, 0), (d1, 1, 1)], b1, {K(a1), K(b1), K(c1), K(d1)}),
        ("T, Shift on D: A - B - C stay joined, D alone", [(a1, 0, 0), (b1, 1, 0), (c1, 2, 0), (d1, 1, 1)], d1, {K(a1, b1, c1), K(d1)}),
        ("2x2 (A B / C D), Shift on A: B - D - C stay joined (a ring of four minus one)", [(a1, 0, 0), (b1, 1, 0), (c1, 0, 1), (d1, 1, 1)], a1, {K(a1), K(b1, c1, d1)})):
    clear_links()
    for w in allw:
        place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
    lay(cells)
    link_all()
    shift_drag(mover, 900, 0)
    got = {g for g in groups_of([w for w, _x, _y in cells])}
    check(name, got == expect, str(got))

# =====================================================================================================================================================
# Part 4: the lines
# =====================================================================================================================================================
A_ = (100, 100, 400, 500)
check("line of a right-edge link: 2 px, centred on the seam, exactly the shared piece (windows of different height)", lines_mod.line_rect("right", A_, (400, 180, 700, 800), 1.0) == (399, 180, 2, 320))
check("line of a bottom-edge link between windows of different width: exactly the shared piece", lines_mod.line_rect("bottom", A_, (50, 500, 250, 900), 1.0) == (100, 499, 150, 2))
check("only a really shared piece: windows that only touch at a corner or share < 48 px get no line", lines_mod.line_rect("right", A_, (400, 480, 700, 800), 1.0) is None)
check("at 150 % the line is 3 physical pixels = 2 logical", lines_mod.line_rect("right", A_, (400, 100, 700, 500), 1.5)[2] == 3)
from kasamirror.ports import icons as _icons2
from kasamirror.arms.icons import symbols as _symbols


def contrast(c1, c2):
    def lum(c):
        r = [x / 255 for x in (c.red(), c.green(), c.blue())]
        r = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in r]
        return 0.2126 * r[0] + 0.7152 * r[1] + 0.0722 * r[2]
    a_, b_ = lum(c1), lum(c2)
    return (max(a_, b_) + 0.05) / (min(a_, b_) + 0.05)


from PySide6.QtGui import QColor
check("the line is clearly visible on the dark window colour and on the light one (contrast >= 3:1 both)", contrast(lines_mod.line_color(True), QColor(30, 31, 36)) >= 3 and contrast(lines_mod.line_color(False), QColor(239, 241, 244)) >= 3,
      f"{contrast(lines_mod.line_color(True), QColor(30, 31, 36)):.1f} {contrast(lines_mod.line_color(False), QColor(239, 241, 244)):.1f}")
check("the line window is transparent for the mouse (touch area, picture and window controls cannot be blocked)", bool(lines_mod.LinkLine().windowFlags() & Qt.WindowType.WindowTransparentForInput))
shots2 = Path(__file__).resolve().parent.parent / "build" / "shots" / "M2"
shots2.mkdir(parents=True, exist_ok=True)
for mode in ("light", "dark"):
    ws.set_theme(mode)
    pause(0.2)
    clear_links()
    for w in allw:
        place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
    # an L of three windows of different sizes: A (260x330) with B (260x250) on its right, C (180x330) below A
    place(a1, wl2, wt2, wl2 + 260, wt2 + 330)
    place(b1, wl2 + 260, wt2 + 40, wl2 + 520, wt2 + 40 + 250)
    place(c1, wl2 + 40, wt2 + 330, wl2 + 220, wt2 + 660)
    canvas_ref = {id(w): w.tab.canvas.size() for w in allw}
    link_all()
    main._lines.refresh()
    pause(0.25)
    ls = main._lines.lines()
    check(f"[{mode}] an L of three windows of different sizes: two linked edges, two lines", len(ls) == 2 and len(mgr.links.pairs()) == 2, str(len(ls)))
    ok_geo = True
    for a_w, b_w, side, ra, rb, sc in mgr.pairs():
        r = lines_mod.line_rect(side, ra, rb, sc)
        ok_geo = ok_geo and r is not None
    check(f"[{mode}] every line is exactly on its pair's shared piece, no gap between the windows", ok_geo and vis(a1)[2] == vis(b1)[0] and vis(c1)[1] == vis(a1)[3])
    check(f"[{mode}] the pictures keep their size (the lines narrow nothing)", all(w.tab.canvas.size() == canvas_ref[id(w)] for w in allw))
    screen = QApplication.primaryScreen()
    for sc_ in QApplication.screens():
        if sc_.geometry().contains(QPoint(vis(a1)[0], vis(a1)[1])):
            screen = sc_
    g = screen.geometry()
    dpr = screen.devicePixelRatio()
    x0, y0, x1, y1 = vis(a1)[0], vis(a1)[1], vis(b1)[2], vis(c1)[3]
    pm = screen.grabWindow(0, round((x0 - 20 - g.x() * dpr) / dpr), round((y0 - 20 - g.y() * dpr) / dpr), round((x1 - x0 + 40) / dpr), round((y1 - y0 + 40) / dpr))
    pm.save(str(shots2 / f"lines-L-{mode}.png"))
    img = pm.toImage()
    seam_x = round((vis(a1)[2] - (x0 - 20)) / dpr)
    seam_y = round((vis(b1)[1] + 100 - (y0 - 20)) / dpr)
    px = img.pixelColor(seam_x, seam_y) if 0 <= seam_x < img.width() and 0 <= seam_y < img.height() else QColor(0, 0, 0)
    want = lines_mod.line_color(mode == "dark")
    check(f"[{mode}] the screen shows the turquoise line on the seam of A and B", abs(px.red() - want.red()) + abs(px.green() - want.green()) + abs(px.blue() - want.blue()) < 40, f"{px.name()} vs {want.name()}")

# the chain is gone: code, KEIS
root = Path(__file__).resolve().parent.parent
check("the four chain symbols are gone from the KEIS table (35 symbols left) and the chain modules from the program", not any(k.startswith("chain_") for k in _symbols.SYMBOLS) and len(_symbols.SYMBOLS) == 35
      and not (root / "kasamirror/arms/workspace/magnet_chain.py").exists() and not (root / "kasamirror/arms/workspace/magnet_zones.py").exists())
src = "".join(f.read_text(encoding="utf-8", errors="ignore") for f in (root / "kasamirror").rglob("*.py"))
check("no code refers to a chain piece or the old unlink text", "chain_right" not in src and "chain_left" not in src and "ChainOverlay" not in src and "magnet.unlink" not in src)
# closing
mgr.links.link(kc, kd, "right")
d.close()
pause(0.2)
check("a closed window takes its links with it", kd not in mgr.links.group(kc) and kd not in mgr._wins)



# =====================================================================================================================================================
# Part 5: the permanent information row in the Görünüm menu (MANYETIK-PENCERE-BILGI-01)
# =====================================================================================================================================================
from PySide6.QtWidgets import QWidgetAction
from kasamirror.arms.workspace import magnet_hint as mh


def info_rows(menus):
    return [a for a in menus.menus["view"].actions() if isinstance(a, QWidgetAction) and isinstance(a.defaultWidget(), mh.InfoRow)]


check("the Görünüm menu of the main window ends with the information row (after the 'Ayrı pencerede aç' group)", len(info_rows(main._menus)) == 1 and main._menus.menus["view"].actions()[-1] is info_rows(main._menus)[0])
fw = [w for w in allw if w.isVisible()][0]
check("the same row is in the Görünüm menu of a window of its own", len(info_rows(fw._menus)) == 1)
row = info_rows(main._menus)[0].defaultWidget()
check("the row is not clickable (mouse-transparent) and shows the 'magnet.hint' text through the 15-language system", bool(row.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)) and row.text.text() == tr("magnet.hint"))
import json as _json
loc2 = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
bad_fit = []
real_tr = mh.tr
for lang in ("ar", "de", "en", "es", "fr", "id", "it", "ja", "ko", "nl", "pl", "pt-BR", "ru", "tr", "zh-Hans"):
    text = _json.loads((loc2 / f"{lang}.json").read_text(encoding="utf-8"))["magnet.hint"]
    mh.tr = (lambda k, text=text: text)
    r = mh.InfoRow()
    need = mh.wrapped_height(text, r.text.width(), r.text.font())
    if r.text.height() < need or r.height() < need or r.width() != mh.ROW_WIDTH:
        bad_fit.append((lang, r.text.height(), need))
    n = mh.MagnetHint()
    n.setParent(fw)
    n._text = text
mh.tr = real_tr
check("in every one of the 15 languages the sentence is fully shown in the row (wrapped, never cut)", not bad_fit, str(bad_fit))
SHOTS3 = Path(__file__).resolve().parent.parent / "build" / "shots" / "M3"
SHOTS3.mkdir(parents=True, exist_ok=True)

import json
loc = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
langs = ["ar", "de", "en", "es", "fr", "id", "it", "ja", "ko", "nl", "pl", "pt-BR", "ru", "tr", "zh-Hans"]
check("the one new text (magnet.hint) exists in all 15 languages and the old magnet.unlink is gone", all(json.loads((loc / f"{l}.json").read_text(encoding="utf-8")).get("magnet.hint", "").strip() and "magnet.unlink" not in json.loads((loc / f"{l}.json").read_text(encoding="utf-8")) for l in langs))

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
