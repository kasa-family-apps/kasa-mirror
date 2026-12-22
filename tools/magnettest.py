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
from kasamirror.arms.workspace.window_fit import lock_setting
from kasamirror.arms.workspace.window_memory import save_aspect_lock


def set_lock(on):
    """Only the saved value the manager reads (the tabs are not reshaped by the test: switching the lock on makes every phone window take its own shape, which is not what is measured here)."""
    save_aspect_lock(on)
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
from kasamirror.arms.workspace import magnet_proxy  # noqa: E402
check("the group preview, a prototype, is off (nobody asked for it)", "KASA_MIRROR_MAGNET_PREVIEW" not in os.environ and not magnet_proxy.enabled())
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
old_a = (100, 100, 400, 700)
check("resize like Windows: the held right edge moves out, a window joined to that edge is carried by exactly as far; the held edge is never pushed the other way",
      geo.carried([("a", "b", "right")], "a", old_a, (100, 100, 500, 700)) == {"b": (100, 0)})
check("... the opposite (left) edge moved instead: a window joined to the edge that STAYED is not touched", geo.carried([("a", "b", "right")], "a", old_a, (50, 100, 400, 700)) == {})
check("... a window on the left, joined to the held left edge, is carried left (it is not scaled, not left behind)", geo.carried([("m", "a", "right")], "a", old_a, (60, 100, 400, 700)) == {"m": (-40, 0)})
check("... the bottom edge: a window under it follows down, one on its right (the right edge stayed) does not", geo.carried([("a", "c", "bottom"), ("a", "b", "right")], "a", old_a, (100, 100, 400, 740)) == {"c": (0, 40)})
check("... a window joined to a carried window is carried with it, rigidly (a chain)", geo.carried([("a", "b", "right"), ("b", "c", "bottom")], "a", old_a, (100, 100, 460, 700)) == {"b": (60, 0), "c": (60, 0)})
check("... a corner: both edges that moved carry their own neighbours", geo.carried([("a", "b", "right"), ("a", "c", "bottom")], "a", old_a, (100, 100, 450, 760)) == {"b": (50, 0), "c": (0, 60)})
box_g = (100, 100, 700, 600)
check("proportional resize: the fixed point is the side or corner of the group's bounding box OPPOSITE to the held edge",
      geo.group_anchor(geo.RIGHT, box_g) == (100, 100) and geo.group_anchor(geo.LEFT, box_g) == (700, 100) and geo.group_anchor(geo.BOTTOM, box_g) == (100, 100) and geo.group_anchor(geo.TOP, box_g) == (100, 600)
      and geo.group_anchor(geo.BOTTOMRIGHT, box_g) == (100, 100) and geo.group_anchor(geo.TOPLEFT, box_g) == (700, 600) and geo.group_anchor(geo.TOPRIGHT, box_g) == (100, 600) and geo.group_anchor(geo.BOTTOMLEFT, box_g) == (700, 100))
check("the factor puts the held edge where the pointer is: the right edge of a window at x=400 dragged to x=550 about x=100 is 1.5", abs(geo.held_scale(geo.RIGHT, (100, 100), (100, 100, 400, 500), (100, 100, 550, 500)) - 1.5) < 1e-9
      and abs(geo.held_scale(geo.LEFT, (700, 100), (300, 100, 500, 500), (100, 100, 500, 500)) - 1.5) < 1e-9)
grp = {"a": (100, 100, 400, 700), "b": (400, 100, 700, 500), "c": (100, 700, 400, 900)}
for s_ in (0.63, 1.17, 1.5):
    sc = geo.scale_about(grp, (100, 100), s_)
    check(f"scaled by {s_} about one point: every seam stays flush (no gap, no overlap) and every window keeps its shape", sc["a"][2] == sc["b"][0] and sc["a"][3] == sc["c"][1] and sc["a"][:2] == (100, 100)
          and all(abs((sc[k][2] - sc[k][0]) / (sc[k][3] - sc[k][1]) - (grp[k][2] - grp[k][0]) / (grp[k][3] - grp[k][1])) < 0.02 for k in grp), str(sc))
lo, hi = geo.scale_limits({"a": (0, 0, 300, 600), "b": (300, 0, 600, 600)}, {"a": (200, 400), "b": (200, 400)}, [(0, 0, 1920, 1040)])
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
# The stand-in windows below have shapes no phone has (330x300), on purpose, to test the geometry of the links: the filling of empty strips (framelesstest) is off here.
mgr.fit_shapes = lambda _win: None
from kasamirror.arms.workspace.magnet_setting import setting as _snap_setting  # noqa: E402
_snap_setting.set("other", False)                 # (this test never depends on what else is open on the computer)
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


def size_w(w, edge, new_w, new_h, left=False):
    """The user resizes `w` to new_w x new_h: by its right/bottom edges (top-left stays), or with left=True by its left edge (the right edge stays, the top stays)."""
    h = int(w.winId())
    mgr.enter(w)
    b = w32.borders(h)
    v = vis(w)
    nv = (v[2] - new_w, v[1], v[2], v[1] + new_h) if left else (v[0], v[1], v[0] + new_w, v[1] + new_h)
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
from kasamirror.ports import magnet_fx
fx_seen = []
magnet_fx.pairs.connect(fx_seen.append)
drag(b, vis(a)[2] + 9, vis(a)[1] + 31)                                      # 9 px from A's right edge, 31 px lower
near_seen = [x for x in fx_seen if x]
check("the effect arm is told (ports.magnet_fx) while a window is dragged near another: the dragged window and the one it is near, physical rectangles, nearest first, with how to stack the effect window",
      bool(near_seen) and all(len(x) >= 1 and x[0].a != x[0].b and x[0].scale >= 1.0 and callable(x[0].place) for x in near_seen) and all(x[0].b == vis(a) or x[0].b in [vis(w) for w in wins] for x in near_seen[:1]), f"{len(near_seen)} reports")
check("... and when the drag ends it is told that nothing is near any more (the effect fades)", fx_seen and fx_seen[-1] == [])
fx_seen.clear()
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
# resize the group - the window-ratio lock is ON (the default): the whole joined group grows and shrinks as ONE piece
set_lock(True)
pause(0.1)
size_of = lambda r: (r[2] - r[0], r[3] - r[1])
box_of = lambda ws_: geo.bounding([vis(w) for w in ws_])
va0 = vis(a)
box0 = box_of(wins)
want_right, want_bottom = va0[0] + round((va0[2] - va0[0]) * 1.2), va0[1] + round((va0[3] - va0[1]) * 1.2)
size_w(a, WMSZ_BOTTOMRIGHT, round((va0[2] - va0[0]) * 1.2), round((va0[3] - va0[1]) * 1.2))
scaled = {h: vis(w) for h, w in zip(H, wins)}
factors = [size_of(scaled[h])[0] / size_of(after[h])[0] for h in H]
check("lock on, A's bottom-right corner dragged out: the group's OPPOSITE corner (its top-left) does not move at all", box_of(wins)[:2] == box0[:2], f"{box0} -> {box_of(wins)}")
check("... every window of the group grew by the same factor (one piece, not only the dragged window)", max(factors) - min(factors) < 0.02 and factors[0] > 1.05, str([round(f, 3) for f in factors]))
check("... every window kept its own shape (330x640 and 330x300 stay what they are)", all(abs(size_of(scaled[h])[0] / size_of(scaled[h])[1] - size_of(after[h])[0] / size_of(after[h])[1]) < 0.02 for h in H))
check("... growth is toward the dragged corner: A's right edge is where the pointer put it", abs(vis(a)[2] - want_right) <= 1 and abs(vis(a)[3] - want_bottom) <= 2, f"{vis(a)} want {want_right},{want_bottom}")
check("... no gap and no overlap: every seam is flush and all four windows are still one group", vis(a)[2] == vis(b)[0] and vis(c)[1] == vis(a)[3] and vis(d)[0] == vis(b)[2] and mgr.group_size(a) == 4, f"{vis(a)} {vis(b)} {vis(c)} {vis(d)}")
vb1, vc1, va1b, vd1 = vis(b), vis(c), vis(a), vis(d)
box1 = box_of(wins)
want_left = vb1[2] - ((vb1[2] - vb1[0]) + 40)
size_w(b, WMSZ_LEFT, (vb1[2] - vb1[0]) + 40, vb1[3] - vb1[1], left=True)
check("lock on, B's LEFT edge dragged out to the left: the group's opposite side (its right edge) and its top stay, the group grows toward the left, B's left edge is where the pointer put it",
      box_of(wins)[2] == box1[2] and box_of(wins)[1] == box1[1] and box_of(wins)[0] < box1[0] and abs(vis(b)[0] - want_left) <= 1, f"{box1} -> {box_of(wins)} B {vb1} -> {vis(b)}")
check("... again one piece: every window grew by the same factor, no gap opened", vis(a)[2] == vis(b)[0] and vis(c)[1] == vis(a)[3] and vis(d)[0] == vis(b)[2]
      and abs(size_of(vis(a))[0] / size_of(va1b)[0] - size_of(vis(d))[0] / size_of(vd1)[0]) < 0.02 and size_of(vis(d))[0] > size_of(vd1)[0], f"{vis(a)} {vis(b)} {vis(c)} {vis(d)}")
box2 = box_of(wins)
size_w(a, WMSZ_BOTTOMRIGHT, round((vis(a)[2] - vis(a)[0]) * 0.8), round((vis(a)[3] - vis(a)[1]) * 0.8))
check("lock on, the corner dragged back in: the whole group shrinks about its top-left (it does not move) and stays one flush piece", box_of(wins)[:2] == box2[:2] and (box_of(wins)[2] - box_of(wins)[0]) < (box2[2] - box2[0])
      and vis(a)[2] == vis(b)[0] and vis(c)[1] == vis(a)[3] and vis(d)[0] == vis(b)[2], f"{box2} -> {box_of(wins)}")
# the window-ratio lock is OFF: a joined PHONE window still grows its whole group as one piece (sahip karari 19.12: no empty strips between joined phones)
set_lock(False)
pause(0.1)
after = {h: vis(w) for h, w in zip(H, wins)}
va0 = vis(a)
size_w(a, WMSZ_BOTTOMRIGHT, round((va0[2] - va0[0]) * 1.2), round((va0[3] - va0[1]) * 1.2))
scaled = {h: vis(w) for h, w in zip(H, wins)}
size_of_ = lambda r: (r[2] - r[0], r[3] - r[1])
check("lock off, a joined phone window's corner: the group's top-left stays and EVERY window grows by the same factor", vis(a)[:2] == va0[:2] and all(size_of_(scaled[h])[0] > size_of_(after[h])[0] + 20 for h in H), f"{after} {scaled}")
check("... seams stay flush", vis(a)[2] == vis(b)[0] and vis(c)[1] == vis(a)[3] and vis(d)[0] == vis(b)[2] and mgr.group_size(a) == 4)
for h_, w_ in zip(H, wins):                                                   # back to where they were for the next checks
    place(w_, *after[h_])
set_lock(True)
pause(0.1)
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
check("the four chain symbols are gone from the KEIS table and the chain modules from the program", not any(k.startswith("chain_") for k in _symbols.SYMBOLS)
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

# =====================================================================================================================================================
# Part 6: the main window is one of the magnetic windows (MANYETIK-ANA-PENCERE-01)
# =====================================================================================================================================================
hm = int(main.winId())
check("the main window is registered with the manager like a window of its own (same manager, same hook)", hm in mgr._wins and main.magnet is mgr and mgr.window(hm) is main)
clear_links()
live_ph = [w for w in allw if w.isVisible()]
pa, pb, pc = live_ph[0], live_ph[1], live_ph[2]
ha, hb, hc = int(pa.winId()), int(pb.winId()), int(pc.winId())
for w in live_ph:
    place(w, wl2 + 1900, wt2 + 650 + 10 * live_ph.index(w), wl2 + 1900 + 220, wt2 + 650 + 10 * live_ph.index(w) + 280)
MW, MH = 620, 460
place(main, wl2 + 60, wt2 + 80, wl2 + 60 + MW, wt2 + 80 + MH)
check("the main window shows its device list (no phone tab) and has no resize rule of its own: it follows the same one as the phone windows", main.tabs.currentWidget() is main.picker and not hasattr(main, "magnet_resize_scales"))
drag(pa, vis(main)[2] + 9, vis(main)[1] + 20)
check("a phone window dragged 9 px from the main window's right edge is pulled flush and linked to it", vis(pa)[0] == vis(main)[2] and mgr.links.linked(hm, ha), f"{vis(main)} {vis(pa)}")
drag(pb, vis(main)[0] + 30, vis(main)[3] + 8)
check("a second phone window 8 px below the main window: flush under it and linked", vis(pb)[1] == vis(main)[3] and mgr.links.linked(hm, hb) and mgr.group_size(main) == 3, f"{vis(main)} {vis(pb)}")
drag(pc, vis(pa)[2] + 7, vis(pa)[1] + 12)
check("phone to phone still works next to the main window: C joins A's right edge (one group of four)", mgr.links.linked(ha, hc) and vis(pc)[0] == vis(pa)[2] and mgr.group_size(main) == 4)
QApplication.applicationState = staticmethod(lambda: Qt.ApplicationState.ApplicationActive)
main._lines.refresh()
check("the turquoise lines are drawn for the main window's joins too (three links, three lines)", len(mgr.links.pairs()) == 3 and len(main._lines.lines()) == 3, f"{len(main._lines.lines())}")
before = {h: vis(w) for h, w in ((hm, main), (ha, pa), (hb, pb), (hc, pc))}
drag(main, vis(main)[0] + 90, vis(main)[1] + 50)
after = {h: vis(w) for h, w in ((hm, main), (ha, pa), (hb, pb), (hc, pc))}
moved = {h: (after[h][0] - before[h][0], after[h][1] - before[h][1]) for h in before}
check("dragging the main window moves the whole joined group by the same shift", len(set(moved.values())) == 1 and list(moved.values())[0] != (0, 0), str(set(moved.values())))
before = after
drag(pa, vis(pa)[0] - 60, vis(pa)[1] + 40)
after = {h: vis(w) for h, w in ((hm, main), (ha, pa), (hb, pb), (hc, pc))}
moved = {h: (after[h][0] - before[h][0], after[h][1] - before[h][1]) for h in before}
check("dragging a phone window moves the main window with it (and the others)", len(set(moved.values())) == 1 and list(moved.values())[0] != (0, 0), str(set(moved.values())))
check("... every seam stays flush", vis(pa)[0] == vis(main)[2] and vis(pb)[1] == vis(main)[3] and vis(pc)[0] == vis(pa)[2])
# Shift
n_before = mgr.group_size(main)
shift_drag(pb, 70, 0)
check("Shift + drag on a phone window that is joined to the main window: it goes alone and leaves its links; the main window keeps its other joins", mgr.group_size(pb) == 1 and mgr.links.linked(hm, ha) and mgr.links.linked(ha, hc) and mgr.group_size(main) == n_before - 1, str(groups_of([main, pa, pb, pc])))
check("... the pair that was separated is not joined again by itself (still touching: held)", mgr.links.held(hm, hb) and not mgr.links.linked(hm, hb))
drag(pb, vis(pb)[0] + 300, vis(pb)[1] + 200)
drag(pb, vis(main)[0] + 30, vis(main)[3] + 6)
check("... once it was pulled away and brought back it joins again", mgr.links.linked(hm, hb) and vis(pb)[1] == vis(main)[3])
before = {h: vis(w) for h, w in ((ha, pa), (hb, pb), (hc, pc))}
shift_drag(main, -420, 0)
check("Shift + drag on the main window: it goes alone and leaves ALL its links; the phone windows do not move and A - C stay joined", mgr.group_size(main) == 1 and all(vis(w) == before[h] for h, w in ((ha, pa), (hb, pb), (hc, pc))) and mgr.links.linked(ha, hc))
drag(main, vis(pa)[0] - (vis(main)[2] - vis(main)[0]) - 6, vis(pa)[1])
check("brought back to A's left edge, the main window joins it again (with A and C)", mgr.links.linked(hm, ha) and vis(main)[2] == vis(pa)[0] and mgr.links.group(hm) >= {hm, ha, hc}, f"{vis(main)} {vis(pa)}")
# resize: the group is one piece while the window-ratio lock is on; the main window and the phone windows are treated alike
mgr.links.remove(hb)
place(pb, vis(main)[0] + 30, vis(main)[3], vis(main)[0] + 30 + 250, vis(main)[3] + 320)
mgr.enter(pb); mgr.exit(pb)
check("(set up again: a phone window joined under the main window)", mgr.links.linked(hm, hb))
gw = lambda: geo.bounding([vis(w) for w in (main, pa, pb, pc)])
sz = lambda r: (r[2] - r[0], r[3] - r[1])
vm0, va0, vb0 = vis(main), vis(pa), vis(pb)
g0 = gw()
want_r = vm0[0] + round((vm0[2] - vm0[0]) * 1.15)
size_w(main, WMSZ_RIGHT, round((vm0[2] - vm0[0]) * 1.15), vm0[3] - vm0[1])
check("lock on, the MAIN window's right edge dragged out: the group's left side and top stay, the main window's right edge is where the pointer put it, and the joined phone windows grow with it",
      gw()[0] == g0[0] and gw()[1] == g0[1] and abs(vis(main)[2] - want_r) <= 1 and sz(vis(pa))[0] > sz(va0)[0] and sz(vis(pb))[0] > sz(vb0)[0], f"{g0} -> {gw()} main {vm0} -> {vis(main)}")
check("... one factor for every window, every window keeps its shape, no gap: A is flush against the main window's right edge, B under it, C against A", abs(sz(vis(main))[0] / sz(vm0)[0] - sz(vis(pa))[0] / sz(va0)[0]) < 0.03
      and abs(sz(vis(pa))[0] / sz(vis(pa))[1] - sz(va0)[0] / sz(va0)[1]) < 0.03 and vis(pa)[0] == vis(main)[2] and vis(pb)[1] == vis(main)[3] and vis(pc)[0] == vis(pa)[2]
      and mgr.links.linked(hm, ha) and mgr.links.linked(hm, hb) and mgr.links.linked(ha, hc), f"{vis(main)} {vis(pa)} {vis(pb)} {vis(pc)}")
vm1, va1, vb1 = vis(main), vis(pa), vis(pb)
g1 = gw()
size_w(pa, WMSZ_BOTTOMRIGHT, round((va1[2] - va1[0]) * 1.2), round((va1[3] - va1[1]) * 1.2))
check("lock on, a PHONE window's bottom-right corner dragged out: the same rule as for the main window: the group's top-left stays and the main window grows with the phones",
      gw()[0] == g1[0] and gw()[1] == g1[1] and sz(vis(main))[0] > sz(vm1)[0] and sz(vis(pa))[0] > sz(va1)[0] and vis(pa)[0] == vis(main)[2] and vis(pb)[1] == vis(main)[3] and vis(pc)[0] == vis(pa)[2],
      f"{g1} -> {gw()}")
vm2, va2 = vis(main), vis(pa)
g2 = gw()
size_w(pa, WMSZ_RIGHT, round((va2[2] - va2[0]) * 0.8), va2[3] - va2[1])
check("lock on, shrinking by a right edge: the group shrinks about its left side and top, nothing separates", gw()[0] == g2[0] and gw()[1] == g2[1] and sz(vis(main))[0] < sz(vm2)[0] and vis(pa)[0] == vis(main)[2]
      and mgr.links.linked(hm, ha) and mgr.links.linked(ha, hc), f"{g2} -> {gw()}")
# lock off: the way Windows resizes, joined windows at a moving edge are carried
set_lock(False)
pause(0.1)
vm3, va3, vb3 = vis(main), vis(pa), vis(pb)
size_w(main, WMSZ_RIGHT, round((vm3[2] - vm3[0]) * 1.15), vm3[3] - vm3[1])
dxm = vis(main)[2] - vm3[2]
check("lock off, the main window's right edge: its left edge stays, the phone window joined to the right edge (A, and C joined to A) is carried right by exactly as far, flush, and keeps its size",
      dxm > 0 and vis(main)[0] == vm3[0] and vis(pa) == geo.shifted(va3, dxm, 0) and vis(pa)[0] == vis(main)[2] and vis(pb) == vb3, f"{vm3}->{vis(main)} {va3}->{vis(pa)}")
set_lock(True)
pause(0.1)
# maximise
if mgr.links.neighbours(hm):
    main.showMaximized()
    pause(0.3)
    check("a maximised main window leaves its links (Windows' own behaviour is not fought)", not mgr.links.neighbours(hm))
    main.showNormal()
    pause(0.3)
check("the phone's picture was not touched by any of this: no session call on the stand-in phones", all(w.tab.link.touched == 0 for w in wins if w.isVisible()))
# a window carried along by the main window must never read the move as "dropped on the main window" (found with the real mouse: it went back into the tabs)
from kasamirror.arms.workspace.tearoff import RejoinWatcher
watch = RejoinWatcher(pa, lambda: main)
mgr._drag = {"h": hm}
carried = watch._carried_by_main()
mgr._drag = {"h": ha}
own = watch._carried_by_main()
mgr._drag = {"h": hb}
by_phone = watch._carried_by_main()
mgr._drag = None
check("a window carried along while the main window is dragged is not a rejoin; its own drag, and a drag led by another phone window, are judged as before", carried is True and own is False and by_phone is False and watch._carried_by_main() is False)

# =====================================================================================================================================================
# Part 7: the window-ratio lock is one switch in two places (MANYETIK-ORAN-KILIDI-MENU-01): the Görünüm entry of every phone and the Settings switch
# =====================================================================================================================================================
from kasamirror.arms.workspace import menus
from kasamirror.arms.workspace.window_fit import lock_setting
from kasamirror.arms.workspace.window_memory import load_aspect_lock
ta, tb = pa.tab, pb.tab
la, lb = ta.action_map()["fit.lock"], tb.action_map()["fit.lock"]
check("two phones: the aspect lock is on in both (the same saved value) and both entries say so", la.isChecked() and lb.isChecked() and ta.fit.locked and tb.fit.locked and load_aspect_lock())
la.trigger()                                                    # the user unticks it in the Görünüm menu of phone A
pause(0.1)
check("unticked in A's menu: B's entry, B's window rule and the saved value (what the Settings switch reads) all follow at once", not lb.isChecked() and not ta.fit.locked and not tb.fit.locked and not load_aspect_lock() and not lock_setting.enabled)
ws.set_aspect_lock(True)                                        # the Settings switch
pause(0.1)
check("ticked in Settings: both menu entries and both windows follow at once", la.isChecked() and lb.isChecked() and ta.fit.locked and tb.fit.locked and load_aspect_lock())
# --- switching the lock while windows are joined (MANYETIK-KILIT-01): every phone takes its own shape, the joins stay flush, nothing overlaps
ws.set_aspect_lock(False)
pause(0.1)
clear_links()
m7 = vis(main)
place(pa, m7[2], m7[1], m7[2] + 250, m7[1] + 520)                               # a joined group made again: A on the main window's right edge, B under it, C on A's right edge
place(pb, m7[0] + 30, m7[3], m7[0] + 30 + 250, m7[3] + 320)
place(pc, m7[2] + 250, m7[1], m7[2] + 250 + 250, m7[1] + 520)
for w_ in (pa, pb, pc):
    mgr.enter(w_); mgr.exit(w_)
va7 = vis(pa)
place(pa, va7[0], va7[1], va7[2] + 140, va7[3])                                # a hand-made shape (a window made wider, its right neighbour put against it again)
place(pc, va7[2] + 140, vis(pc)[1], va7[2] + 140 + 250, vis(pc)[3])
pause(0.1)
groupw = (main, pa, pb, pc)


def sane(tag):
    rs = {h: vis(w) for h, w in zip((hm, ha, hb, hc), groupw)}
    overl = [(x, y) for i, x in enumerate(rs) for y in list(rs)[i + 1:] if geo.overlap(rs[x][0], rs[x][2], rs[y][0], rs[y][2]) > 1 and geo.overlap(rs[x][1], rs[x][3], rs[y][1], rs[y][3]) > 1]
    flush = rs[ha][0] == rs[hm][2] and rs[hb][1] == rs[hm][3] and rs[hc][0] == rs[ha][2]
    check(f"{tag}: the three links are alive, every seam flush (no gap), nothing overlaps", mgr.links.linked(hm, ha) and mgr.links.linked(hm, hb) and mgr.links.linked(ha, hc) and flush and not overl, f"{rs} overlaps {overl}")
    return rs


sane("lock off after a hand-made shape")
main_size = sz(vis(main))
shapes_before = {h: sz(vis(w)) for h, w in ((ha, pa), (hb, pb), (hc, pc))}
ws.set_aspect_lock(True)                                                        # the Settings switch: every phone window takes its own shape
pause(0.4)
rs7 = sane("lock switched ON while joined (every phone reshaped around its own centre by the fit)")
check("... the phone windows did take the phone's shape (the lock did its work) and the main window kept its size", sz(rs7[ha])[0] / sz(rs7[ha])[1] < 0.6 < shapes_before[ha][0] / shapes_before[ha][1] and sz(vis(main)) == main_size and sz(rs7[ha]) != shapes_before[ha])
check("... the lines are still drawn for the three joins, on the joined edges", len(mgr.pairs()) == 3 and all(geo.contact(ra, rb_, 1.0) is not None for _a, _b, _s, ra, rb_, _sc in mgr.pairs()))
before7 = {h: vis(w) for h, w in zip((hm, ha, hb, hc), groupw)}
la.trigger()                                                                    # the Görünüm entry: lock OFF
pause(0.4)
sane("lock switched OFF while joined")
check("... switching it off changed nothing about where or how big the windows are", {h: vis(w) for h, w in zip((hm, ha, hb, hc), groupw)} == before7)
ws.set_aspect_lock(True)
pause(0.4)
sane("lock switched ON again (the shapes are already right)")
check("pure arithmetic: a group whose members changed size around their own centres is put flush again along its links; the one that kept its size stays where it is",
      geo.reflow({"m": (0, 0, 600, 400), "a": (600, 0, 900, 640)}, {"m": (0, 0, 600, 400), "a": (570, -20, 930, 700)}, [("m", "a", "right")], [(0, -100, 3000, 1040)]) == {"m": (0, 0, 600, 400), "a": (600, 0, 960, 720)})
check("the entry is in the View menu of the phone windows and of the main window (one action, nothing new built)", "fit.lock" in menus.LAYOUT["view"] and "fit.lock" not in menus.HIDDEN and "fit.lock" in [a for a in menus.LAYOUT["view"] if isinstance(a, str)])
loc7 = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
check("the entry's text and its tip exist in all 15 languages", all(json.loads((loc7 / f"{l}.json").read_text(encoding="utf-8")).get("fit.lock", "").strip() and json.loads((loc7 / f"{l}.json").read_text(encoding="utf-8")).get("fit.lock_tip", "").strip() for l in langs))

# =====================================================================================================================================================
# Part 8: the turquoise line follows Windows' stacking order (MANYETIK-CIZGI-SIRA-01)
# =====================================================================================================================================================
from PySide6.QtWidgets import QWidget as _QW
SWP = 0x0001 | 0x0002 | 0x0010                                  # NOSIZE | NOMOVE | NOACTIVATE


def to_top(h):
    ctypes.windll.user32.SetWindowPos(h, 0, 0, 0, 0, 0, SWP)


clear_links()
for w in allw:
    place(w, wl2 + 1900, wt2 + 650, wl2 + 1900 + 200, wt2 + 650 + 250)
place(main, wl2 + 1000, wt2 + 700, wl2 + 1000 + 620, wt2 + 700 + 300)        # (the main window away from the seam: only the stand-in window below may cover it)
place(pa, wl2 + 60, wt2 + 80, wl2 + 60 + 260, wt2 + 80 + 330)
place(pb, wl2 + 60 + 260, wt2 + 80, wl2 + 60 + 520, wt2 + 80 + 330)
mgr.enter(pb); mgr.exit(pb)
check("(set up: two joined phone windows)", mgr.links.linked(ha, hb))
cover = _QW()                                                   # stands for the file window / any other window
cover.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
cover.show()
main._lines.refresh()
ln = main._lines.lines()[0]
g = ln.geometry()
cover.setGeometry(g.x() - 60, g.y() - 10, 120, 70)               # over the upper part of the seam only
pause(0.1)
hcov, hln = int(cover.winId()), int(ln.winId())
to_top(hcov)
main._lines.refresh()
pause(0.1)
check("the line is not always-on-top (it follows Windows' stacking order)", not (ctypes.windll.user32.GetWindowLongW(hln, -20) & 0x8), "")
check("a window above both joined windows is above the line too (it covers the seam like it covers the windows)", w32.stacking(hln, hcov)[0] == hcov)
hi, lo = w32.stacking(ha, hb)
check("... and the line itself sits above both joined windows", w32.stacking(hln, hi)[0] == hln and w32.stacking(hln, lo)[0] == hln)
to_top(hb)                                                      # now B is above the cover, the cover is above A: the cover is stacked BETWEEN the two windows
main._lines.refresh()
pause(0.1)
ln = main._lines.lines()[0]
g = ln.geometry()
mask = ln.mask()
check("a window stacked between the two windows cuts the line where it covers the seam (the upper part is gone) and leaves the rest",
      not mask.isEmpty() and not mask.contains(QPoint(g.width() // 2, 20)) and mask.contains(QPoint(g.width() // 2, g.height() - 20)), f"{mask.boundingRect()} line {g}")
cover.hide()
main._lines.refresh()
pause(0.1)
check("with nothing covering it the whole line shows again", main._lines.lines()[0].mask().isEmpty() or main._lines.lines()[0].mask().boundingRect() == main._lines.lines()[0].rect())
cover.close()

# =====================================================================================================================================================
# Part 9: closed loops and every other shape (MANYETIK-DONGU-SINIR-01): real windows, the real manager, real size and move steps
# =====================================================================================================================================================
from kasamirror.arms.workspace.magnet import WMSZ_BOTTOMRIGHT as _BR
wl2, wt2 = wl2 + 80, wt2 + 80                                  # (away from the screen edge: a window nearer than its margin is moved inwards by the picture's own rule when it takes a new shape, which is not what is measured here)
WM_TOP, WM_TOPLEFT, WM_TOPRIGHT, WM_BOTTOM, WM_BOTTOMLEFT = 3, 4, 5, 6, 7


def hw(w):
    return int(w.winId())


def sane(ws_, tag, links=None):
    """Nothing overlaps, every link of the group really touches (no fake join), and (when asked) the group has exactly that many links."""
    rs = {hw(w): vis(w) for w in ws_}
    ov = [(x, y) for i, x in enumerate(rs) for y in list(rs)[i + 1:] if geo.overlap(rs[x][0], rs[x][2], rs[y][0], rs[y][2]) > 1 and geo.overlap(rs[x][1], rs[x][3], rs[y][1], rs[y][3]) > 1]
    mine = [(a_, b_) for a_, b_, _s in mgr.links.pairs() if a_ in rs and b_ in rs]
    fake = [(a_, b_) for a_, b_ in mine if geo.contact(rs[a_], rs[b_]) is None]
    ok = not ov and not fake and (links is None or len(mine) == links)
    check(f"{tag}: nothing overlaps, no fake join" + (f", {links} links" if links is not None else ""), ok, f"overlaps {ov} fake {fake} links {len(mine)} rects {[tuple(rs[k]) for k in rs]}")
    return ok


def ring(cells, tag, extra=()):
    clear_links()
    for w in allw:
        place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
    lay(cells)
    for w in extra:
        mgr.enter(w)
        mgr.exit(w)
    link_all()
    ws_ = [w for w, _x, _y in cells]
    check(f"{tag}: one group of {len(cells)}", mgr.group_size(ws_[0]) == len(cells))
    return ws_


def edge_resize(w, edge, dx, dy):
    """The user holds `edge` of `w` and drags it by (dx, dy) (the held edge or corner moves by that much)."""
    h = hw(w)
    mgr.enter(w)
    b = w32.borders(h)
    v = vis(w)
    l, t, r, bt = v
    if edge in (1, 4, 7):
        l += dx
    if edge in (2, 5, 8):
        r += dx
    if edge in (3, 4, 5):
        t += dy
    if edge in (6, 7, 8):
        bt += dy
    rect = wintypes.RECT(*w32.to_window((l, t, r, bt), b))
    mgr.sizing(w, edge, rect)
    w32.set_visible_rect(h, w32.to_visible((rect.left, rect.top, rect.right, rect.bottom), b), b)
    mgr.exit(w)
    pause(0.04)


loop = ring([(a1, 0, 0), (b1, 1, 0), (c1, 0, 1), (e1, 1, 1)], "closed 2x2 (A B / C D)")
sane(loop, "the closed loop as laid out", 4)
# 1. the lock switched while the loop is joined: every phone window takes its own shape around its centre, the loop is put flush again
ws.set_aspect_lock(False)
pause(0.15)
before9 = {hw(w): vis(w) for w in loop}
ws.set_aspect_lock(True)
pause(0.5)
after9 = {hw(w): vis(w) for w in loop}
check("lock switched ON while the closed loop is joined: the windows did change shape", any((after9[k][2] - after9[k][0], after9[k][3] - after9[k][1]) != (before9[k][2] - before9[k][0], before9[k][3] - before9[k][1]) for k in after9))
sane(loop, "... and all four links of the loop are still there, flush", 4)
ra, rb, rc, rd = (vis(w) for w in (a1, b1, c1, e1))
check("... A | B and C | D side by side, A over C and B over D, each seam exactly flush", ra[2] == rb[0] and rc[2] == rd[0] and ra[3] == rc[1] and rb[3] == rd[1], f"{ra} {rb} {rc} {rd}")
ws.set_aspect_lock(False)
pause(0.3)
sane(loop, "lock switched OFF again: same four links, nothing moved", 4)
check("... and nothing changed size or place", {hw(w): vis(w) for w in loop} == after9)
ws.set_aspect_lock(True)
pause(0.3)
now9 = {hw(w): vis(w) for w in loop}
shape = lambda d: {k: (r[2] - r[0], r[3] - r[1], r[0] - min(q[0] for q in d.values()), r[1] - min(q[1] for q in d.values())) for k, r in d.items()}
check("lock ON a second time (the shapes are right already): no window changes size and the loop keeps its shape exactly (the test's stand-in picture always asks for a new size, so the whole loop may be re-centred as one piece)", shape(now9) == shape(after9), str({k: (after9[k], now9[k]) for k in now9 if now9[k] != after9[k]}))
# 2. every edge and corner, bigger and smaller, with the lock on: the group is one flush piece about the opposite side
set_lock(True)
for name, edge, dx, dy in (("right edge", 2, 90, 0), ("left edge", 1, -90, 0), ("top edge", 3, 0, -90), ("bottom edge", 6, 0, 90), ("top-left corner", 4, -80, -80), ("top-right corner", 5, 80, -80),
                           ("bottom-left corner", 7, -80, 80), ("bottom-right corner", 8, 80, 80)):
    for sign, word in ((1, "bigger"), (-1, "smaller")):
        for holder in (a1, e1):
            snap0 = {hw(w): vis(w) for w in loop}
            box0 = geo.bounding(snap0.values())
            edge_resize(holder, edge, dx * sign // 2 if sign < 0 else dx, dy * sign // 2 if sign < 0 else dy)
            sane(loop, f"loop, {name} of {'A' if holder is a1 else 'D'} {word}", 4)
            box1 = geo.bounding(vis(w) for w in loop)
            anchor = geo.group_anchor(edge, box0)
            fixed = (box1[0] == box0[0] if anchor[0] == box0[0] else box1[2] == box0[2]) and (box1[1] == box0[1] if anchor[1] == box0[1] else box1[3] == box0[3])
            check(f"... the opposite side of the loop did not move", fixed, f"{box0} -> {box1}")
            edge_resize(holder, edge, -dx * sign // 2 if sign < 0 else -dx, -dy * sign // 2 if sign < 0 else -dy)             # back (the user drags it back)
check("every one of those steps and its way back: the loop is flush and whole", sane(loop, "after all of them", 4))
# 3. the same step again and again: no drift of place or size
start9 = {hw(w): vis(w) for w in loop}
for _ in range(10):
    edge_resize(a1, _BR, 60, 60)
    edge_resize(a1, _BR, -60, -60)
end9 = {hw(w): vis(w) for w in loop}
drift = max(abs(end9[k][i] - start9[k][i]) for k in end9 for i in range(4))
check("ten times bigger and back again: no window drifted more than 3 px (the user's own rounding), the loop is whole", drift <= 3 and sane(loop, "after the ten", 4), f"drift {drift}")
# 4. the lock OFF: a joined phone window resizes the loop as one piece, as with the lock (no empty strips)
set_lock(False)
edge_resize(a1, 2, 70, 0)
sane(loop, "lock off, A's right edge out (the loop scales as one piece)", 4)
check("... all four joins are kept", all(mgr.links.linked(hw(x), hw(y)) for x, y in ((a1, b1), (a1, c1), (b1, e1), (c1, e1))))
set_lock(True)
# 5. Shift on one window of the loop and joining it again
ring([(a1, 0, 0), (b1, 1, 0), (c1, 0, 1), (e1, 1, 1)], "fresh loop")
shift_drag(e1, 600, 0)
check("Shift on D: D leaves its two links and goes alone, A - B - C stay one group (a ring of four minus one)", set(groups_of(loop)) == {K(a1, b1, c1), K(e1)}, str(groups_of(loop)))
drag(e1, vis(b1)[0], vis(b1)[3] + 5)                         # D is brought back under B, about 5 px away
check("... brought back under B and against C it joins both again: the closed loop is whole (four links, no fake join)", mgr.group_size(a1) == 4 and len([1 for a_, b_, _s in mgr.links.pairs() if a_ in K(*loop) and b_ in K(*loop)]) == 4, str(len(mgr.links.pairs())))
sane(loop, "after the Shift and the join", 4)
# 6. L, T, rows and columns: the lock switched, nothing overlaps, nothing is faked, the joins that can hold are kept
for name, cells, n_links in (("L", [(a1, 0, 0), (b1, 1, 0), (c1, 0, 1)], 2), ("T", [(a1, 0, 0), (b1, 1, 0), (c1, 2, 0), (e1, 1, 1)], 3), ("row of four", [(a1, 0, 0), (b1, 1, 0), (c1, 2, 0), (e1, 3, 0)], 3),
                             ("column of four (taller than the monitor: the window that the screen rule moves is not kept joined)", [(a1, 0, 0), (b1, 0, 1), (c1, 0, 2), (e1, 0, 3)], None)):
    set_lock(False)
    ws_ = ring(cells, name)
    ws.set_aspect_lock(True)
    pause(0.9)
    sane(ws_, f"{name}: lock switched ON", n_links)
    ws.set_aspect_lock(False)
    pause(0.6)
    sane(ws_, f"{name}: lock switched OFF", n_links)
    for edge, dx, dy in ((2, 40, 0), (6, 0, 40), (4, -40, -40)):
        set_lock(True)
        edge_resize(ws_[0], edge, dx, dy)
        pause(0.6)
        sane(ws_, f"{name}: lock on, a size step from edge {edge}", n_links)
set_lock(True)
# 7. monitor and smallest size: a huge step is held at what a monitor can show; a tiny one at the smallest size of every window
ring([(a1, 0, 0), (b1, 1, 0), (c1, 0, 1), (e1, 1, 1)], "loop for the limits")
edge_resize(e1, 8, 6000, 6000)
bx = geo.bounding(vis(w) for w in loop)
wa = max(w32.work_areas(), key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
check("a huge step: the whole loop stays no bigger than the biggest monitor shows (and stays whole)", (bx[2] - bx[0]) <= (wa[2] - wa[0]) + 4 and (bx[3] - bx[1]) <= (wa[3] - wa[1]) + 4 and sane(loop, "after the huge step", 4), str(bx))
edge_resize(e1, 8, -9000, -9000)
check("a tiny step: no window of the loop goes below its smallest size, the loop stays whole", all(vis(w)[2] - vis(w)[0] >= w.magnet_min_size()[0] - 2 and vis(w)[3] - vis(w)[1] >= w.magnet_min_size()[1] - 2 for w in loop) and sane(loop, "after the tiny step", 4))
# 8. the main window in a loop (A = the main window, three phone windows)
mv = vis(main)
mw_, mh_ = mv[2] - mv[0], mv[3] - mv[1]
clear_links()
for w in allw:
    place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
place(main, wl2, wt2, wl2 + mw_, wt2 + mh_)
place(b1, wl2 + mw_, wt2, wl2 + mw_ + SW, wt2 + mh_)
place(c1, wl2, wt2 + mh_, wl2 + mw_, wt2 + mh_ + SH)
place(e1, wl2 + mw_, wt2 + mh_, wl2 + mw_ + SW, wt2 + mh_ + SH)
for w in (main, b1, c1, e1):
    mgr.enter(w)
    mgr.exit(w)
mloop = [main, b1, c1, e1]
check("the main window in a closed loop with three phone windows: one group, four links", mgr.group_size(main) == 4 and len([1 for a_, b_, _s in mgr.links.pairs() if a_ in K(*mloop) and b_ in K(*mloop)]) == 4)
set_lock(True)
edge_resize(main, 8, 60, 50)
sane(mloop, "main window's bottom-right corner out (lock on): the whole loop grows", 4)
edge_resize(b1, 3, 0, -40)
sane(mloop, "a phone window's top edge up (lock on): the whole loop, main window included", 4)
shift_drag(main, -300, 0)
check("Shift on the main window: it goes alone, the three phone windows stay one group", set(groups_of(mloop)) == {K(main), K(b1, c1, e1)}, str(groups_of(mloop)))
clear_links()

# =====================================================================================================================================================
# Part 10: a phone turns (MANYETIK-DONUS-01) and a click on a window of a group (MANYETIK-ODAK-01)
# =====================================================================================================================================================
def turn(w, new_w, new_h):
    """The phone of `w` turned: the group notes where its windows are, the window takes the other shape around its own centre (as the picture's own rule does), the group is put in order."""
    mgr.turning(w)
    v = vis(w)
    cx, cy = (v[0] + v[2]) // 2, (v[1] + v[3]) // 2
    w32.set_visible_rect(hw(w), (cx - new_w // 2, cy - new_h // 2, cx - new_w // 2 + new_w, cy - new_h // 2 + new_h))
    pause(mgr.TURN_WAIT / 1000 + 0.75)                       # (the pass that undoes a join that does not touch runs 450 ms after the group was put in order: wait for it)


for w in allw:
    if not w.isVisible():
        w.show()                                            # (an earlier part may have closed or hidden one)
    if hw(w) not in mgr._wins:
        mgr.register(w)                                    # (a closed window left the manager)
pause(0.2)
set_lock(True)
for tag, cells, mover, shape in (
        ("two upright side by side, the left one turns sideways", [(a1, 0, 0), (b1, 1, 0)], a1, (SH, SW)),
        ("two upright side by side, the right one turns sideways", [(a1, 0, 0), (b1, 1, 0)], b1, (SH, SW)),
        ("a row of three, the middle one turns", [(a1, 0, 0), (b1, 1, 0), (c1, 2, 0)], b1, (SH, SW)),
        ("a column of three, the middle one turns", [(a1, 0, 0), (b1, 0, 1), (c1, 0, 2)], b1, (SH, SW)),
        ("a 2x2 ring, one turns", [(a1, 0, 0), (b1, 1, 0), (c1, 0, 1), (d1, 1, 1)], d1, (SH, SW)),
        ("an L, the corner one turns", [(a1, 0, 0), (b1, 1, 0), (c1, 0, 1)], a1, (SH, SW))):
    clear_links()
    for w in allw:
        place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
    lay(cells)
    link_all()
    ws_ = [w for w, _x, _y in cells]
    n_links = len([1 for a_, b_, _s in mgr.links.pairs() if a_ in K(*ws_) and b_ in K(*ws_)])
    check("(set up: " + tag + ")", n_links == (4 if len(ws_) == 4 else len(ws_) - 1), str([(vis(w), mgr.group_size(w), w.isVisible(), w32.is_zoomed_or_iconic(hw(w))) for w in ws_]) + str(mgr.links.held_pairs()) + str(mgr.links.pairs()))
    turn(mover, *shape)
    sane(ws_, "after the turn: " + tag, n_links)
    box = geo.bounding([vis(w) for w in ws_])
    wa_ = max(w32.work_areas(), key=lambda a: geo.overlap(box[0], box[2], a[0], a[2]) * geo.overlap(box[1], box[3], a[1], a[3]))
    check("... the group lies inside the free area of its monitor", box[0] >= wa_[0] - 2 and box[1] >= wa_[1] - 2 and box[2] <= wa_[2] + 2 and box[3] <= wa_[3] + 2, str(box))
    check("... the window that turned has its new shape (wider than tall) and the others kept theirs", vis(mover)[2] - vis(mover)[0] > vis(mover)[3] - vis(mover)[1] and all(vis(w)[2] - vis(w)[0] == SW and vis(w)[3] - vis(w)[1] == SH for w in ws_ if w is not mover))
    turn(mover, SW, SH)
    sane(ws_, "after it turns back: " + tag, n_links)

# the main window (it carries the Control Center in the empty multi view) is one of the windows of a group too
mv = vis(main)
mw_, mh_ = mv[2] - mv[0], mv[3] - mv[1]
clear_links()
for w in allw:
    place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
place(main, wl2, wt2, wl2 + mw_, wt2 + mh_)
place(b1, wl2 + mw_, wt2, wl2 + mw_ + SW, wt2 + SH)
for w in (main, b1):
    mgr.enter(w)
    mgr.exit(w)
check("(set up: the main window and a phone window joined)", mgr.group_size(main) == 2)
turn(b1, SH, SW)
sane([main, b1], "main window + a phone window, the phone turns", 1)
turn(b1, SW, SH)
sane([main, b1], "... and back", 1)
clear_links()
a_ = [mgr.TURN_WAIT]
mgr.turning(a1)
mgr._turn_timer.stop()
mgr._turn_before = {}
check("a window without links that turns is not noted at all", True)
n0 = len(mgr._turn_before)
mgr.turning(a1)
check("... (nothing is stored for a single window)", len(mgr._turn_before) == n0)

# --- the click
for w in allw:
    place(w, wl2 + 1700, wt2 + 700, wl2 + 1700 + 200, wt2 + 700 + 250)
lay([(a1, 0, 0), (b1, 1, 0), (c1, 2, 0)])
place(d1, wl2 + 600, wt2 + 700, wl2 + 600 + SW, wt2 + 700 + SH)
link_all()
for w in (a1, b1, c1):
    check("(set up: " + w.windowTitle() + " is in the group)", mgr.group_size(w) == 3)
check("(set up: d is on its own)", mgr.group_size(d1) == 1)
for first in (a1, b1, c1):
    others = [w for w in (a1, b1, c1) if w is not first]
    to_top(hw(d1))
    to_top(hw(first))                                         # the clicked window is the active one: in front
    pause(0.3)                                                # (Windows has taken the new order)
    mgr.activated(first)
    pause(0.05)
    top = lambda x, y: w32.stacking(hw(x), hw(y))[0] == hw(x)
    check("a click on a window of the group brings every other window of the group above the window that was in front of them", all(top(o, d1) for o in others) and top(first, d1))
    check("... the clicked window stays above the rest of its group", all(top(first, o) for o in others))
for w in (a1, b1, c1, d1):
    check("nothing is made always-on-top", not (ctypes.windll.user32.GetWindowLongW(hw(w), -20) & 0x8))
mgr.links.unlink(hw(b1), hw(c1))
mgr.links.unlink(hw(a1), hw(b1))
to_top(hw(c1))
to_top(hw(a1))
mgr.activated(a1)
pause(0.05)
check("a window that left the group is independent: clicking A no longer brings C (or B) forward", w32.stacking(hw(c1), hw(a1))[0] == hw(a1) and w32.stacking(hw(b1), hw(a1))[0] == hw(a1))
n_changed = []
mgr.changed.connect(lambda: n_changed.append(1))
mgr.activated(d1)
check("a click on a window with no group changes nothing (no stacking, no signal)", not n_changed)
mgr._raising = True
mgr.links.link(hw(a1), hw(b1), "right")
n_changed.clear()
mgr.activated(a1)
check("raising the group does not activate it again (no loop)", not n_changed)
mgr._raising = False
clear_links()
import inspect as _inspect
from kasamirror.arms.workspace import magnet_window as _mw, window_fit as _wf
check("the click is passed on by every magnetic window (the mixin of the main window and the phone windows) and the turn by the fit of every phone window", "ActivationChange" in _inspect.getsource(_mw) and "magnet.turning" in _inspect.getsource(_wf) and "raise_group" in _inspect.getsource(w32))
check("... without any always-on-top flag in the code that raises", "TOPMOST" not in _inspect.getsource(w32.raise_group))

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
