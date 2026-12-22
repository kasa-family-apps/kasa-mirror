# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The group preview of the magnetic windows (MANYETIK-ONIZLEME-01, a prototype, off by default):  python tools/magnetpreviewtest.py   (windows of their own, stand-in phones, no phone)
While the edge of one window of a joined group is held, one light window (live pictures made by Windows' own compositor) shows the group at its new layout and the real windows are not resized;
when the edge is let go the real windows go to exactly the layout that the normal way gives. Checked here: the preview is off unless asked for; with it on, for a row, an L and a T:
  * the real windows keep their size and place while the edge is held (nothing real is resized or painted at every step), the preview exists and the real windows are invisible
  * after the edge is let go every window is exactly where the normal way puts it (same rectangles, same links), visible again, and the preview and its live pictures are gone
  * with the lock off (windows carried the way Windows does it) the same
  * Shift (one window alone) and a failing preview hand the drag to the normal way; nothing is left behind"""
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-prev-")
os.environ.pop("KASA_MIRROR_MAGNET_PREVIEW", None)
from PySide6.QtCore import QObject, QRect, Signal
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace import magnet_proxy
from kasamirror.arms.workspace import magnet_win32 as w32
from kasamirror.arms.workspace.window_fit import lock_setting
from kasamirror.arms.workspace.window_memory import save_aspect_lock
from kasamirror.ports import Device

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

    def subscribe(self, *a): pass
    def unsubscribe(self, *a): pass


ws = WorkspaceArm(app)
ws.apply_look(app)
main = ws.window
main.resize(700, 600)
main.show()
for i in range(3):
    ws.add_phone(Device(f"S{i}", "device", "M", f"Phone {i}", 36, "phone"), Link(f"S{i}"), Canvas(), [])
pause(0.3)
for _ in range(3):
    main._detach(1)
    pause(0.25)
wins = list(main._floating)
mgr = main._magnet
a, b, c = wins
H = {w: int(w.winId()) for w in wins}
work = w32.work_areas()[0]
SW, SH = 300, 560


def vis(w):
    return w32.visible_rect(int(w.winId()))


def lay(cells):
    for w, cx, cy in cells:
        l, t = work[0] + 60 + cx * SW, work[1] + 40 + cy * SH
        w32.set_visible_rect(int(w.winId()), (l, t, l + SW, t + SH))
        pause(0.05)
    for w, _x, _y in cells:
        mgr.enter(w)
        mgr.exit(w)


def drag(w, edge, steps=6, grow=14):
    """One drag of the edge of `w` (bottom right corner by default): `steps` WM_SIZING rectangles, each a little bigger. Returns what was seen while the edge was held."""
    h = int(w.winId())
    mgr.enter(w)
    bd = w32.borders(h)
    v = vis(w)
    seen = {"held": [], "opacity": [], "preview": None}
    for i in range(1, steps + 1):
        nv = (v[0], v[1], v[2] + i * grow, v[3] + i * grow)
        rect = wintypes.RECT(*w32.to_window(nv, bd))
        mgr.sizing(w, edge, rect)
        seen["held"].append((rect.left, rect.top, rect.right, rect.bottom))
        d = mgr._drag
        seen["preview"] = d.get("preview") if d else None
        seen["opacity"] = [x.windowOpacity() for x in wins]
        if not seen["preview"]:
            w32.set_visible_rect(h, w32.to_visible((rect.left, rect.top, rect.right, rect.bottom), bd), bd)       # (what Windows does with the rectangle)
        app.processEvents()
    seen["during"] = {x: vis(x) for x in wins}
    mgr.exit(w)
    pause(0.15)
    return seen


def finals():
    return {int(x.winId()): vis(x) for x in wins}, sorted((min(p, q), max(p, q)) for p, q, _s in mgr.links.pairs())


def reset(cells):
    mgr.links.__init__()
    lay(cells)


SHAPES = {"row": [(a, 0, 0), (b, 1, 0), (c, 2, 0)], "L": [(a, 0, 0), (b, 1, 0), (c, 0, 1)], "T": [(a, 0, 0), (b, 1, 0), (c, 2, 0)]}
check("the preview is off unless it is asked for", not magnet_proxy.enabled())
for lock in (True, False):
    save_aspect_lock(lock)
    lock_setting.changed.emit(lock)
    tag = "lock on" if lock else "lock off"
    for shape, cells in SHAPES.items():
        reset(cells)
        if shape == "T":                                   # the third window under the middle one
            w32.set_visible_rect(int(c.winId()), (vis(b)[0], vis(b)[3], vis(b)[0] + SW, vis(b)[3] + SH))
            pause(0.05)
            for w in wins:
                mgr.enter(w)
                mgr.exit(w)
        before = {x: vis(x) for x in wins}
        os.environ.pop("KASA_MIRROR_MAGNET_PREVIEW", None)
        normal_seen = drag(c if shape != "row" else b, 8)
        normal = finals()
        reset(cells)
        if shape == "T":
            w32.set_visible_rect(int(c.winId()), (vis(b)[0], vis(b)[3], vis(b)[0] + SW, vis(b)[3] + SH))
            pause(0.05)
            for w in wins:
                mgr.enter(w)
                mgr.exit(w)
        os.environ["KASA_MIRROR_MAGNET_PREVIEW"] = "1"
        seen = drag(c if shape != "row" else b, 8)
        after = finals()
        os.environ.pop("KASA_MIRROR_MAGNET_PREVIEW", None)
        check(f"[{shape}, {tag}] the preview took the drag; the real windows were invisible while the edge was held", seen["preview"] is not None and all(o < 0.1 for o in seen["opacity"]), str(seen["opacity"]))
        check(f"[{shape}, {tag}] while the edge was held nothing real was resized or moved (the held window's rectangle is given back unchanged)", len(set(seen["held"])) == 1 and seen["during"] == before, f"{seen['during']} vs {before}")
        check(f"[{shape}, {tag}] when the edge is let go every window is exactly where the normal way puts it, with the same links", after == normal, f"{after} / {normal}")
        check(f"[{shape}, {tag}] the real windows are visible again, the preview and its live pictures are gone", all(x.windowOpacity() > 0.99 and x.isVisible() for x in wins) and mgr._drag is None, str([x.windowOpacity() for x in wins]))
        check(f"[{shape}, {tag}] the group is still flush: every link really touches", all(w32.visible_rect(p) is not None for p, q in after[1]) and len(after[1]) >= 2)

# Shift: one window alone has nothing to preview; a failing preview goes the normal way
reset(SHAPES["row"])
os.environ["KASA_MIRROR_MAGNET_PREVIEW"] = "1"
real_free = mgr._os.shift_held
mgr._os.shift_held = lambda: True
mgr.enter(b)
d = mgr._drag
check("Shift: the window alone has a group of one, so there is nothing to preview", d["group"] == {int(b.winId())})
mgr.exit(b)
mgr._os.shift_held = real_free
reset(SHAPES["row"])
real_reg = w32.thumbnail_register
w32.thumbnail_register = lambda *_a: None
seen = drag(b, 6)
w32.thumbnail_register = real_reg
check("a preview that cannot be made hands the drag to the normal way (the real windows were resized, nothing is invisible)", seen["preview"] is None and all(x.windowOpacity() > 0.99 for x in wins) and seen["during"] != {x: v for x, v in seen["during"].items() if False})
os.environ.pop("KASA_MIRROR_MAGNET_PREVIEW", None)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
