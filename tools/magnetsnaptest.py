# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""MANYETIK-ODAK-02 and MANYETIK-GENISLETME-01 (no phone):  python tools/nophone.py magnetsnaptest
The pure arithmetic of other programs' visible edges; then real windows: the three snapping switches on their own, another program's window (a real second process) pulled to but never
moved, sized, activated or joined, and a join with a window behind bringing the whole group forward without anything becoming always-on-top."""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()
from kasamirror.arms.language import LanguageArm
from kasamirror.arms.workspace import WorkspaceArm, magnet_geometry as geo, magnet_win32 as w32
from kasamirror.arms.workspace.magnet_setting import setting as snap
from kasamirror.ports import Device

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.15):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


# ---- arithmetic
edges = geo.visible_edges([((100, 100, 300, 400), False), ((200, 200, 600, 600), True)])
check("an edge covered by a window above is not offered; the part that shows is", ("left", 200, 400, 600) in edges and ("top", 200, 300, 600) in edges and ("right", 600, 200, 600) in edges, str(edges))
check("a window wholly behind another offers nothing", geo.visible_edges([((0, 0, 900, 900), False), ((100, 100, 500, 500), True)]) == [])
m = [(0, 250, 95, 450)]
check("a window is put against another program's edge from outside", geo.snap(m, [], [], 1.0, None, [("left", 100, 200, 600)]) == (5, 0))
check("an edge far up or down does not pull sideways", geo.snap(m, [], [], 1.0, None, [("left", 100, 900, 1200)]) == (0, 0))


# ---- real windows
class Canvas(QWidget):
    native_changed = Signal()
    view_rotation = 0

    def native_size(self): return (1080, 2400)
    def rotated_native_size(self): return (1080, 2400)
    def rotate_view(self, d): pass
    def set_zoom_size(self, s): pass
    def picture_size(self): return (float(self.width()), float(self.height()))
    def picture_rect(self): return self.rect()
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

    def subscribe(self, *a): pass
    def unsubscribe(self, *a): pass


other = subprocess.Popen([sys.executable, "-c", "import sys\nfrom PySide6.QtWidgets import QApplication, QWidget\nfrom PySide6.QtCore import QTimer\napp = QApplication([])\nw = QWidget()\nw.setWindowTitle('km-snap-other')\nw.setGeometry(900, 120, 300, 500)\nw.show()\nw.raise_()\nprint(int(w.winId()), flush=True)\nQTimer.singleShot(120000, app.quit)\napp.exec()"],
                         stdout=subprocess.PIPE, text=True, env={**os.environ, "QT_QPA_PLATFORM": "windows"})
try:
    foreign = int(other.stdout.readline())
    time.sleep(0.8)
    LanguageArm(None)
    ws = WorkspaceArm(app)
    ws.apply_look(app)
    win = ws.window
    win.resize(400, 500)
    win.move(40, 700)
    win.show()
    tabs = [ws.add_phone(Device(s, "device", "M", "Phone " + s, 36, "phone"), Link(), Canvas(), []) for s in ("S1", "S2")]
    pause(0.3)
    for t in tabs:
        win._detach(win.tabs.indexOf(t))
        pause(0.3)
    a, b = (next(w for w in win._floating if w.tab is t) for t in tabs)
    mgr = win._magnet
    mgr.fit_shapes = lambda _w: None
    ha, hb = mgr.key(a), mgr.key(b)
    u = ctypes.windll.user32
    u.SetWindowPos(foreign, -1, 0, 0, 0, 0, 0x0013)          # the other program's window on top for this test, so its edges can be seen
    pause(0.3)
    theirs = w32.visible_rect(foreign)
    active_before = u.GetForegroundWindow()

    def drag_to(window, left, top):
        h = mgr.key(window)
        mgr.enter(window)
        bd = w32.borders(h)
        v = w32.visible_rect(h)
        rect = wintypes.RECT(*w32.to_window((left, top, left + v[2] - v[0], top + v[3] - v[1]), bd))
        mgr.moving(window, rect)
        w32.set_visible_rect(h, w32.to_visible((rect.left, rect.top, rect.right, rect.bottom), bd), bd)
        mgr.exit(window)
        pause(0.1)
        return w32.visible_rect(h)

    def near_foreign():
        v = w32.visible_rect(ha)
        w = v[2] - v[0]
        w32.set_visible_rect(ha, (100, 40, 100 + w, 40 + v[3] - v[1]))
        pause(0.1)
        return drag_to(a, theirs[0] - w - 8, theirs[1] + 60)

    for name in ("kasa", "screen", "other"):
        check(f"snapping to '{name}' is on by default", snap.get(name))
    at = near_foreign()
    check("pulled flush to another program's window", at[2] == theirs[0], f"{at} {theirs}")
    check("that program's window was not moved or resized, took no focus and joined no group", w32.visible_rect(foreign) == theirs and u.GetForegroundWindow() == active_before and mgr.links.group(ha) == {ha} and foreign not in mgr._wins)
    snap.set("other", False)
    at = near_foreign()
    check("switched off: it is not pulled to other programs", at[2] == theirs[0] - 8, f"{at} {theirs}")

    work = w32.work_areas()[0]
    va = w32.visible_rect(ha)
    w32.set_visible_rect(ha, (work[0] + 300, work[1] + 40, work[0] + 300 + va[2] - va[0], work[1] + 40 + va[3] - va[1]))
    at = drag_to(a, work[0] + 8, work[1] + 40)
    check("pulled to the monitor's edge", at[0] == work[0], f"{at} {work}")
    snap.set("screen", False)
    at = drag_to(a, work[0] + 8, work[1] + 40)
    check("monitor edges switched off: it stays where it was put", at[0] == work[0] + 8, f"{at}")
    snap.set("screen", True)

    vb = w32.visible_rect(hb)
    w32.set_visible_rect(hb, (work[0] + 500, work[1] + 40, work[0] + 500 + vb[2] - vb[0], work[1] + 40 + vb[3] - vb[1]))
    pause(0.1)
    snap.set("kasa", False)
    vb = w32.visible_rect(hb)
    at = drag_to(a, vb[0] - (w32.visible_rect(ha)[2] - w32.visible_rect(ha)[0]) - 1, vb[1])
    check("KASA Mirror windows switched off: no pull and no join", at[2] == vb[0] - 1 and mgr.links.group(ha) == {ha}, f"{at} {vb}")
    snap.set("kasa", True)

    # ---- a join with a window behind brings the group forward
    u.SetWindowPos(foreign, -2, 0, 0, 0, 0, 0x0013)          # no longer always on top ...
    u.SetWindowPos(hb, 1, 0, 0, 0, 0, 0x0013)                # ... and B at the bottom, behind it
    a.raise_()
    pause(0.3)
    check("(set up) the other window is behind the other program", w32.stacking(foreign, hb)[0] == foreign)
    w32.set_visible_rect(ha, (work[0] + 40, work[1] + 40, work[0] + 40 + va[2] - va[0], work[1] + 40 + va[3] - va[1]))
    vb = w32.visible_rect(hb)
    a.activateWindow()
    pause(0.2)
    drag_to(a, vb[0] - (va[2] - va[0]) - 5, vb[1])
    pause(0.3)
    topmost = lambda h: bool(u.GetWindowLongW(h, -20) & 0x8)
    check("joined with a window behind: the whole group comes in front of the other program", mgr.links.group(ha) == {ha, hb} and w32.stacking(foreign, hb)[0] == hb and w32.stacking(foreign, ha)[0] == ha, str(mgr.links.group(ha)))
    check("nothing is made always-on-top", not topmost(ha) and not topmost(hb))
    # ---- the effects are told about a monitor edge and another program's edge too (never a window of ours, nothing of theirs is changed)
    from kasamirror.ports import magnet_fx  # noqa: E402

    mgr.links.__init__()                                     # (the two windows are apart again: only A is moved)
    told: list = []
    magnet_fx.pairs.connect(lambda pairs: told.append(list(pairs or [])))
    wa = w32.visible_rect(ha)
    wide, high = wa[2] - wa[0], wa[3] - wa[1]

    def near(start_left, to_left, top):
        w32.set_visible_rect(ha, (start_left, top, start_left + wide, top + high))
        pause(0.1)
        told.clear()
        mgr.enter(a)
        bd = w32.borders(ha)
        rect = wintypes.RECT(*w32.to_window((to_left, top, to_left + wide, top + high), bd))
        mgr.moving(a, rect)
        seen = [p for batch in told for p in batch]
        mgr.exit(a)
        pause(0.1)
        return seen

    edge = near(work[0] + 300, work[0] + 40, work[1] + 40)
    check("near a monitor edge: the effects are told (a thin strip just outside the edge)", any(p.b[2] == work[0] and p.b[2] - p.b[0] < 12 for p in edge), str([p.b for p in edge]))
    thin = lambda pairs: [p.b for p in pairs if min(p.b[2] - p.b[0], p.b[3] - p.b[1]) < 12]      # (an edge; a whole window of ours near by is told as before)
    far = thin(near(work[0] + 700, work[0] + 600, work[1] + 200))
    check("far from every edge: no edge is told", far == [], str(far))
    snap.set("other", True)
    theirs_now = w32.visible_rect(foreign)
    u.SetWindowPos(foreign, -1, 0, 0, 0, 0, 0x0013)
    pause(0.2)
    seen = near(theirs_now[0] - wide - 200, theirs_now[0] - wide - 30, theirs_now[1] + 40)
    check("near another program's window: the effects are told, and that window is not touched", any(p.b[0] == theirs_now[0] for p in seen) and w32.visible_rect(foreign) == theirs_now, str([p.b for p in seen]))
    u.SetWindowPos(foreign, -2, 0, 0, 0, 0, 0x0013)
finally:
    other.kill()

print("\nfailed:", fails if fails else "none")
sys.exit(1 if fails else 0)
