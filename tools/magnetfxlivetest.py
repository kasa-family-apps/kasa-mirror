# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The effects of magnetic windows on REAL windows (MANYETIK-EFEKT-01):  python tools/magnetfxlivetest.py
Two phone windows of their own (stand-in phones), the real magnetic manager and the real effect arm, a drag with the same rectangles Windows would send and a running event loop: the effect
window shows while the windows approach, sits directly above the pair in Windows' stacking order (and below a window that is above the pair), never takes the focus, lets the mouse through, the
join marks the wave and the sound, and everything fades and hides afterwards. The magnetic snapping itself is checked by magnettest (untouched). Plays very quietly (volume 10)."""
import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-fxlive-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QObject, QRect, Signal
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.magnetfx import MagnetFxArm
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace import magnet_win32 as w32
from kasamirror.ports import Device

fails = []
user32 = ctypes.WinDLL("user32")
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.WindowFromPoint.restype = ctypes.c_void_p


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.05):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.004)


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
arm = MagnetFxArm()
arm.set("volume", 10)
stage = arm.stage
main = ws.window
main.resize(700, 600)
main.show()
for i in range(2):
    ws.add_phone(Device(f"S{i}", "device", "M", f"Phone {i}", 36, "phone"), Link(f"S{i}"), Canvas(), [])
pause(0.3)
for _ in range(2):
    main._detach(1)
    pause(0.25)
a, b = list(main._floating)
mgr = main._magnet
ha, hb = int(a.winId()), int(b.winId())
work = w32.work_areas()[0]
wl, wt = work[0] + 80, work[1] + 60
w32.set_visible_rect(ha, (wl, wt, wl + 330, wt + 640))
w32.set_visible_rect(hb, (wl + 330 + 200, wt + 40, wl + 330 + 200 + 330, wt + 40 + 600))
pause(0.2)
scale = w32.scale_of(ha)


def vis(w):
    return w32.visible_rect(int(w.winId()))


def drag_b(gaps, pump_s=0.03):
    """The user drags B along these gaps (physical px) to A's right edge, the event loop running between the steps as it does while a mouse is moved."""
    mgr.enter(b)
    bd = w32.borders(hb)
    v0 = vis(b)
    seen = {"shown": False, "above": False, "foreground_kept": True, "click_through": True, "busy": False}
    fg0 = user32.GetForegroundWindow()
    for gap in gaps:
        x = vis(a)[2] + gap
        wr = w32.to_window((x, v0[1], x + (v0[2] - v0[0]), v0[3]), bd)
        rect = wintypes.RECT(*wr)
        mgr.moving(b, rect)
        w32.set_visible_rect(hb, w32.to_visible((rect.left, rect.top, rect.right, rect.bottom), bd), bd)
        pause(pump_s)
        if stage.overlay.isVisible():
            seen["shown"] = True
            ho = int(stage.overlay.winId())
            hi1, _ = w32.stacking(ho, ha)
            hi2, _ = w32.stacking(ho, hb)
            seen["above"] |= hi1 == ho and hi2 == ho
            seen["foreground_kept"] &= user32.GetForegroundWindow() == fg0
            g = stage.overlay.geometry()
            pt = wintypes.POINT(int(g.center().x() * scale), int(g.center().y() * scale))
            seen["click_through"] &= user32.WindowFromPoint(pt) != ho
        seen["busy"] |= stage.synth.busy()
    mgr.exit(b)
    return seen


first = drag_b([int(g * scale) for g in (150, 130, 110, 90, 70, 55, 40, 28, 18, 8, 0)])
pause(0.25)
check("approaching: the effect window is shown, sits directly above BOTH windows in Windows' order, and the sound is on", first["shown"] and first["above"] and first["busy"], str(first))
check("... it never took the focus (the foreground window stayed) and the mouse goes through it", first["foreground_kept"] and first["click_through"], str(first))
check("the windows joined exactly as before (flush, linked)", vis(a)[2] == vis(b)[0] and mgr.links.linked(ha, hb), f"{vis(a)} {vis(b)}")
check("the join started the wave once (it is the wave that sounds)", any(getattr(w, "sounded", False) for w in stage.field.waves) or stage.synth.busy())
pause(1.8)
check("everything faded: the clock stopped, the effect window hidden, the sound device given back", not stage.timer.isActive() and not stage.overlay.isVisible() and not stage.audio.open)

# a window that is ABOVE the pair covers the effect like it covers the windows: the effect window is never always-on-top
mgr.links.drop(ha, hb)                                                   # (joined windows move as one group: separate them for a new approach)
w32.set_visible_rect(hb, (vis(a)[2] + 230, vis(b)[1], vis(a)[2] + 230 + 330, vis(b)[3]))
pause(0.2)
main.raise_()
main.activateWindow()
pause(0.4)
second = drag_b([int(g * scale) for g in (120, 100, 80, 60, 40, 25, 12, 4, 0)], 0.05)
ho = int(stage.overlay.winId())
pause(0.1)
check("with another window above the pair, the effect window is shown and is BELOW that window (Windows' own order, not always on top)", second["shown"] and w32.stacking(ho, int(main.winId()))[0] == int(main.winId()), str(second))
pause(1.8)

# Shift: a window moved on its own is not pulled, so there is nothing to show
class ShiftAdapter:
    def __getattr__(self, name):
        return getattr(w32, name)

    @staticmethod
    def shift_held():
        return True


real = mgr._os
mgr._os = ShiftAdapter()
mgr.links.drop(ha, hb)
w32.set_visible_rect(hb, (vis(a)[2] + 230, vis(b)[1], vis(a)[2] + 230 + 330, vis(b)[3]))
pause(0.1)
shown_shift = drag_b([int(g * scale) for g in (120, 80, 40, 10)], 0.04)
mgr._os = real
check("Shift while dragging: no pull, so no effect window and no sound", not shown_shift["shown"] and not stage.synth.busy(), str(shown_shift))

arm.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
