# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The frameless look of a phone's own window (CERCEVESIZ-GORUNUM-01), with real windows and stand-in phones (no phone):  python tools/nophone.py framelesstest
Bars hidden and a 2 px frame; the same native window and no connection touched; the picture keeps its place and size; per phone; moving and resizing through Windows' own loop with the
aspect ratio kept; magnetic joins kept through the change; the way back (menu action, shortcut, Control Center, return to the main window, full screen)."""
import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()
from kasamirror.arms.controlcenter import ControlCenterArm
from kasamirror.arms.language import LanguageArm
from kasamirror.arms.workspace import WorkspaceArm, frameless, magnet_win32 as w32
from kasamirror.ports import Device, SettingsHooks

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


from kasamirror.arms.workspace.magnet_setting import setting as snap_setting  # noqa: E402

snap_setting.set("other", False)                 # (nothing here depends on what else is open on the computer)
language = LanguageArm(None)
ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
hooks = SettingsHooks(language=language, control_auto_get=ws.control_auto, control_auto_set=ws.set_control_auto)
ws.set_control_center(ControlCenterArm(ws.control, hooks).create)
closed = []
win.phone_closed.connect(closed.append)
win.resize(560, 900)
win.show()
tabs, links = {}, {}
for s in ("S1", "S2"):
    links[s] = Link()
    tabs[s] = ws.add_phone(Device(s, "device", "M", "Phone " + s, 36, "phone"), links[s], Canvas(), [])
pause(0.3)
act = {s: tabs[s].action_map()["window.bare"] for s in tabs}
check("a phone in a tab does not offer the frameless look", not act["S1"].isEnabled() and ws.bare_window("S1") is None)
check("its shortcut is Alt+B", act["S1"].shortcut() == QKeySequence("Alt+B"))
win._detach(win.tabs.indexOf(tabs["S1"]))
win._detach(win.tabs.indexOf(tabs["S2"]))
pause(1.2)
a, b = (next(w for w in win._floating if w.tab is tabs[s]) for s in ("S1", "S2"))
for w, x in ((a, 120), (b, 900)):
    w.move(x, 80)
    w.resize(380, 800)
pause(1.0)
for w in (a, b):
    w.tab.fit.fit_to_aspect()                  # the window has the phone's shape first, as it has with a real picture
pause(1.0)
check("in a window of its own the look is offered", act["S1"].isEnabled() and ws.bare_window("S1") is False)


def picture(w):
    return QRect(w.tab.canvas.mapToGlobal(QPoint(0, 0)), w.tab.canvas.size())


def near(r, s, by=1):
    return all(abs(x - y) <= by for x, y in zip(r.getRect(), s.getRect()))


before, normal, hwnd = picture(a), a.geometry(), int(a.winId())
act["S1"].trigger()
pause(0.8)
check("frameless: menu, tool and status bars are hidden", a.bare and not a.menuBar().isVisible() and not a.tab._bar.isVisible() and not a.tab.status.isVisible())
check("the same native window (nothing is made again) and the connection is not touched", int(a.winId()) == hwnd and links["S1"].is_running and not closed)
check("the picture stays where it was at its size", near(picture(a), before), f"{picture(a)} {before}")
check("only the picture and a 2 px frame", a.geometry().width() - a.tab.canvas.width() == 4 and a.geometry().height() - a.tab.canvas.height() == 4 and a.frameGeometry() == a.geometry(),
      f"{a.geometry()} {a.tab.canvas.size()} {a.frameGeometry()}")
dpr = a.devicePixelRatioF()
v = w32.visible_rect(hwnd)
check("Windows sees no border around it (magnetic windows lie flush)", abs((v[2] - v[0]) - round(a.width() * dpr)) <= 1 and abs((v[3] - v[1]) - round(a.height() * dpr)) <= 1, f"{v} {a.size()} {dpr}")
check("each phone has its own switch: the other window is unchanged", not b.bare and b.menuBar().isVisible() and ws.bare_window("S2") is False)
frame = a._frame
image = frame.grab().toImage()
check("the frame is painted in the theme's accent, 2 px", image.pixelColor(0, image.height() // 2).name() == a.palette().highlight().color().name())
mask = frame.mask()
check("the middle of the window belongs to the phone (the frame takes only its edge)", mask.contains(QPoint(1, 300)) and mask.contains(QPoint(5, 300)) and not mask.contains(QPoint(9, 300)) and not mask.contains(QPoint(9, 9)) and mask.contains(QPoint(3, 3)))
E = Qt.Edge
check("zones: the outer edge and corners resize, just inside moves",
      frameless.zone(1, 300, 380, 800) == E.LeftEdge and frameless.zone(379, 300, 380, 800) == E.RightEdge and frameless.zone(200, 799, 380, 800) == E.BottomEdge
      and frameless.zone(5, 300, 380, 800) is None and frameless.zone(200, 5, 380, 800) is None and frameless.zone(3, 3, 380, 800) == (E.LeftEdge | E.TopEdge)
      and frameless.zone(377, 797, 380, 800) == (E.RightEdge | E.BottomEdge))

# ---- Windows' own move and size loop (driven with posted arrow keys, ended with Enter)
u = ctypes.windll.user32


def drag(window, at, dx, dy):
    """A real press on the frame, a move and a release (only when this very window is the one under the pointer): Windows' own loop then moves or resizes it."""
    handle = int(window.winId())
    window.raise_()
    window.activateWindow()
    pause(0.3)
    ratio = window.devicePixelRatioF()
    origin = w32.window_rect(handle)
    x, y = origin[0] + round(at[0] * ratio), origin[1] + round(at[1] * ratio)
    u.SetCursorPos(x, y)
    pause(0.2)
    under = u.WindowFromPoint(wintypes.POINT(x, y))
    if u.GetAncestor(under, 2) != handle:
        title = ctypes.create_unicode_buffer(120); u.GetWindowTextW(u.GetAncestor(under, 2), title, 120); print('      (another window is under the pointer:', repr(title.value), x, y, ')')
        return False
    for n in range(1, 9):
        QTimer.singleShot(80 * n, lambda n=n: u.SetCursorPos(x + dx * n // 8, y + dy * n // 8))
    QTimer.singleShot(900, lambda: u.mouse_event(0x0004, 0, 0, 0, 0))
    u.mouse_event(0x0002, 0, 0, 0, 0)
    pause(1.6)
    return True


cursor = wintypes.POINT()
u.GetCursorPos(ctypes.byref(cursor))
a.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0003)            # on top for the two real presses
start = a.geometry()
done = drag(a, (5, a.height() // 2), 60, 20)
check("dragging the frame moves the window", done and a.geometry().x() > start.x() + 30 and a.geometry().size() == start.size(), f"{done} {start} {a.geometry()}")
start = a.geometry()
done = drag(a, (a.width() - 2, a.height() // 2), 60, 0)
now = a.geometry()
ratio = a.tab.canvas.width() / a.tab.canvas.height()
check("dragging an edge resizes it, and the picture keeps the phone's shape", done and now.width() > start.width() + 30 and abs(ratio - 1080 / 2400) < 0.01, f"{done} {start} {now} {ratio:.4f}")
start = a.geometry()
done = drag(a, (a.width() - 3, a.height() - 3), -50, -100)
ratio = a.tab.canvas.width() / a.tab.canvas.height()
check("and a corner too, with the same shape", done and a.geometry().width() < start.width() - 20 and abs(ratio - 1080 / 2400) < 0.01, f"{done} {start} {a.geometry()} {ratio:.4f}")
u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0003)
u.SetCursorPos(cursor.x, cursor.y)

# ---- on and off again and again: the picture never moves or changes its size
pause(0.8)
first = picture(a)
steps = []
for _n in range(4):
    for _on in (True, False):
        act["S1"].trigger()
        pause(0.9)
        steps.append(picture(a))
check("switched on and off four times: the picture keeps its place and size", all(near(r, first) for r in steps), f"{first} {[r.getRect() for r in steps]}")
# ---- magnetic: joined windows stay joined through the change
act["S1"].trigger()
pause(0.8)
check("back to normal: the bars return and the picture stays", not a.bare and a.menuBar().isVisible() and a.tab._bar.isVisible() and a.tab.status.isVisible())
mgr = win._magnet
ha, hb = mgr.key(a), mgr.key(b)
a.move(100, 80)
pause(0.5)
va = w32.visible_rect(ha)
vb = w32.visible_rect(hb)
w32.set_visible_rect(hb, (va[2], va[1], va[2] + vb[2] - vb[0], va[1] + vb[3] - vb[1]))
pause(0.5)
mgr.links.link(ha, hb, "right")
check("(set up) the two windows are joined", len(mgr.links.group(ha)) == 2)
for on in (True, False):
    act["S1"].trigger()
    pause(1.5)
    va, vb = w32.visible_rect(ha), w32.visible_rect(hb)
    check(f"joined, frameless {'on' if on else 'off'}: still joined, flush, not on top of each other", a.bare == on and len(mgr.links.group(ha)) == 2 and abs(vb[0] - va[2]) <= 2, f"{va} {vb}")

# ---- a joined window wider than its phone (it never reshapes itself in a group): no black strips once frameless, still joined
va = w32.visible_rect(ha)
w32.set_visible_rect(ha, (va[0] - 120, va[1], va[2], va[3]))
pause(0.8)
shape = lambda w: w.tab.canvas.width() / w.tab.canvas.height()
check("(set up) the joined window is wider than the phone", shape(a) > 0.52, f"{shape(a):.3f}")
act["S1"].trigger()
pause(1.5)
va, vb = w32.visible_rect(ha), w32.visible_rect(hb)
check("frameless: the window takes the phone's shape (no empty strips), still joined and flush", abs(shape(a) - 1080 / 2400) < 0.006 and len(mgr.links.group(ha)) == 2 and abs(vb[0] - va[2]) <= 2, f"{shape(a):.3f} {va} {vb}")
act["S1"].trigger()
pause(1.5)

# ---- and framed: the normal window can be no narrower than its tool bar, so the group takes the phones' shapes by growing
for w, x in ((a, 0), (b, 1)):
    va = w32.visible_rect(mgr.key(w))
va = w32.visible_rect(ha)
w32.set_visible_rect(ha, (va[0] - 120, va[1], va[2], va[3]))
pause(0.8)
mgr.fit_shapes(a)
pause(1.5)
va, vb = w32.visible_rect(ha), w32.visible_rect(hb)
check("framed and joined: no empty strips, still joined and flush", not a.bare and abs(shape(a) - 1080 / 2400) < 0.006 and abs(shape(b) - 1080 / 2400) < 0.006 and len(mgr.links.group(ha)) == 2 and abs(vb[0] - va[2]) <= 2, f"{shape(a):.3f} {shape(b):.3f} {va} {vb}")

# ---- switching while the mouse button is still held (a button asked for it) is never taken for a drag back into the main window
from kasamirror.arms.workspace import tearoff  # noqa: E402

held = tearoff.button_down
tearoff.button_down = lambda: True
seen = []
for _on in (True, False):
    act["S1"].trigger()
    pause(0.8)
    seen += [w_._moving for w_ in a.findChildren(tearoff.RejoinWatcher) + b.findChildren(tearoff.RejoinWatcher)]
tearoff.button_down = held
pause(0.4)
check("switched under a held button: no window is taken as dragged; both keep their own windows", bool(seen) and not any(seen) and a in win._floating and b in win._floating, str(seen))

# ---- joined with the window-ratio lock OFF: resizing one still keeps every picture filled, smaller and bigger (real presses on the frame)
from kasamirror.arms.workspace.window_fit import lock_setting  # noqa: E402

for w in (a, b):
    tabs[w.tab.device.serial].action_map()["window.bare"].setChecked(True)
pause(1.5)
lock_setting.set(False)
pause(1.0)
va, vb = w32.visible_rect(ha), w32.visible_rect(hb)
w32.set_visible_rect(hb, (va[2], va[1], va[2] + vb[2] - vb[0], va[1] + vb[3] - vb[1]))
mgr.links.link(ha, hb, "right")
pause(1.0)
u.GetCursorPos(ctypes.byref(cursor))


def filled():
    va, vb = w32.visible_rect(ha), w32.visible_rect(hb)
    return abs(shape(a) - 0.45) < 0.01 and abs(shape(b) - 0.45) < 0.01 and len(mgr.links.group(ha)) == 2 and abs(vb[0] - va[2]) <= 2


for w in (a, b):
    u.SetWindowPos(int(w.winId()), -1, 0, 0, 0, 0, 0x0013)
for name, window, at, dx, dy in (("bottom edge, smaller", a, lambda: (a.width() // 2, a.height() - 2), 0, -110), ("outer corner, smaller", b, lambda: (b.width() - 3, b.height() - 3), -40, -90),
                                 ("outer right edge, smaller", b, lambda: (b.width() - 2, b.height() // 2), -30, 0), ("outer right edge, bigger", b, lambda: (b.width() - 2, b.height() // 2), 50, 0)):
    before = (a.tab.canvas.height(), a.pos())
    done = drag(window, at(), dx, dy)
    pause(1.2)
    now = a.tab.canvas.height()
    moved_right = now < before[0] - 10 if "smaller" in name else now > before[0] + 10
    check(f"lock off, joined, {name}: the group changes size and stays filled and flush", done and moved_right and filled(), f"{done} height {before[0]} -> {now}, shapes {shape(a):.3f} {shape(b):.3f} {w32.visible_rect(ha)} {w32.visible_rect(hb)}")
for w in (a, b):
    u.SetWindowPos(int(w.winId()), -2, 0, 0, 0, 0, 0x0013)
u.SetCursorPos(cursor.x, cursor.y)
lock_setting.set(True)
for w in (a, b):
    tabs[w.tab.device.serial].action_map()["window.bare"].setChecked(False)
pause(1.2)

# ---- the Control Center and Settings show the same switch; leaving the window restores the bars
act["S1"].trigger()
pause(0.6)
win.tabs.setCurrentWidget(win.center_tab)
pause(0.3)
cc = win.center_tab
cc.refresh()
check("the Control Center shows the phone's look", cc.phone.look.value() == "bare" and cc.phone.look.isEnabled())
cc.phone.look.chosen.emit("normal")
pause(0.6)
check("and brings the normal look back", not a.bare and not act["S1"].isChecked())
ws.set_bare_window("S1", True)
pause(0.6)
check("Settings' switch is the same one", a.bare and ws.bare_window("S1") is True)
a.tab.set_indicator("● REC")
check("recording in the frameless look: the frame turns red, no bar", a._frame.recording and not a.tab.badge.isVisible())
a.tab.set_indicator("")
a.tab.fit.toggle_fullscreen()
pause(0.8)
check("full screen leaves the frameless look first", not a.bare and a.isFullScreen())
a.showNormal()
pause(0.8)
act["S1"].trigger()
pause(0.6)
win._rejoin(a)
pause(0.8)
check("returned to the main window: the bars are back and the look is off and not offered", not tabs["S1"].bare and tabs["S1"]._bar.isVisible() and not act["S1"].isEnabled() and not act["S1"].isChecked() and not closed)

print("\nfailed:", fails if fails else "none")
sys.exit(1 if fails else 0)
