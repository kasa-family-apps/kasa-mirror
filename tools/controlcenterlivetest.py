# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Control Center inside the real workspace (KONTROL-MERKEZI-01), without phones:  python tools/nophone.py controlcenterlivetest
The real main window, real tabs, the real multi view and real windows of their own, the real WorkspaceControl and the real Control Center; the phones are stand-ins (a canvas and a link that
only count what is done to them). It checks that the Control Center takes the empty multi view when every phone has a window of its own, that its keys run the SAME actions as the phone's
toolbar on the RIGHT phone only, that "move to multi view" and "stop mirroring" are the workspace's own paths (the same tab widget moves; nothing is reconnected), that the live numbers and
the result follow, and that a phone coming back to the grid makes it give way."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QObject, QRect, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()
from kasamirror.arms.controlcenter import ControlCenterArm
from kasamirror.arms.language import LanguageArm
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace.multi_setting import setting as multi_setting
from kasamirror.ports import Action, Device, SettingsHooks, tr

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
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
    def thumbnail(self, side):
        from PySide6.QtGui import QImage
        img = QImage(round(side * 0.45), side, QImage.Format.Format_RGB32)
        img.fill(0x2266aa)
        return img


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



log = []


def actions_for(serial):
    return [Action("capture.shot", callback=lambda s=serial: log.append((s, "shot")), where="both"),
            Action("nav.power", callback=lambda s=serial: log.append((s, "power")), where="both"),
            Action("audio.toggle", checkable=True, checked=True, on_toggle=lambda on, s=serial: log.append((s, f"audio:{on}")), where="both")]


language = LanguageArm(None)
ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
hooks = SettingsHooks(language=language, theme_choices=(("walnut", "theme.walnut"),), theme_get=lambda: "walnut", theme_set=lambda m: None, control_auto_get=ws.control_auto, control_auto_set=ws.set_control_auto)
arm = ControlCenterArm(ws.control, hooks)
ws.set_control_center(arm.create)
closed = []
win.phone_closed.connect(closed.append)
win.resize(560, 900)
win.show()
tabs, links = {}, {}
for s in ("S1", "S2"):
    links[s] = Link(s)
    tabs[s] = ws.add_phone(Device(s, "device", "M", "Phone " + s, 36, "phone"), links[s], Canvas(), actions_for(s))
pause(0.2)
win.set_multi(True)
pause(0.15)
check("two phones in the grid: the grid, no Control Center", win.multi.count() == 2 and not win.multi.center_shown())
for s in ("S1", "S2"):
    win.multi.take_tab(s)
    win._open_floating(tabs[s], None, origin="multi")
pause(0.2)
win.tabs.setCurrentWidget(win.multi)
pause(0.15)
check("every phone has a window of its own and the grid is empty: the Control Center is shown", win.multi.count() == 0 and len(win._floating) == 2 and win.multi.center_shown())
center = win.multi._center
check("it lists the two phones (the first one is the target by default)", [p.serial for p in ws.control.phones()] == ["S1", "S2"] and center.targets() == ["S1"])

log.clear()
center._run("shot")
center._run("power")
check("a key runs the phone's own action, on the first phone only", log == [("S1", "shot"), ("S1", "power")], str(log))
log.clear()
center._pick_phone("S2")
center._run("shot")
check("pick the other phone: its action runs, not the first one's", log == [("S2", "shot")], str(log))
log.clear()
center._pick_mode("all")
center._run("sound")
check("all devices + sound: both phones' switches change (each its own QAction, the same as the toolbar button)", sorted(log) == [("S1", "audio:False"), ("S2", "audio:False")], str(log))
center._pick_mode("one")

links["S2"].stats.emit(42.0, 7.0)
pause(0.05)
center._read_phones()
p2 = [p for p in ws.control.phones() if p.serial == "S2"][0]
check("the live numbers of the phone follow (fps and lag)", round(p2.fps) == 42 and round(p2.lag_ms) == 7 and (p2.width, p2.height) == (1080, 2400), str(p2))
tabs["S2"].flash("Screenshot saved")
check("what a phone says in its status line is the result shown here", center.result.isVisibleTo(center) and center.result.text.text() == "Screenshot saved" and center.result.who.text() == "Phone S2")

# ---- back to the multi view: the same tab widget, nothing reconnected
center._pick_phone("S1")
win._rejoin(next(w for w in win._floating if w.tab is tabs["S1"])) if (setattr(next(w for w in win._floating if w.tab is tabs["S1"]), "origin", "multi") is None) else None
pause(0.25)
check("'move to multi view' puts that phone's own tab widget into the grid (same widget, nothing released, no phone_closed, still running)",
      win.multi.has("S1") and tabs["S1"].parent() is not None and win.multi.isAncestorOf(tabs["S1"]) and not closed and links["S1"].is_running and win._tabs_by_serial["S1"] is tabs["S1"])
check("the grid has a phone again: the Control Center gives way; the other phone keeps its window", not win.multi.center_shown() and len(win._floating) == 1 and win._floating[0].tab is tabs["S2"])
win.multi.take_tab("S1")
win._open_floating(tabs["S1"], None, origin="multi")
win.multi.set_empty_note(True)
pause(0.15)
check("the phone goes back to its window: the Control Center is back", win.multi.center_shown())

# ---- the user turns the automatic display off in Settings (the same value as the menu)
ws.set_control_auto(False)
pause(0.1)
check("turned off: the plain note shows instead (and the value is the one Settings and the menu read)", not win.multi.center_shown() and win.multi._note.isVisible() and ws.control_auto() is False)
ws.set_control_auto(True)
pause(0.1)
check("turned on again: the Control Center returns", win.multi.center_shown())

# ---- the console in its own tab, always there; stop mirroring
tab_center = win.center_tab
check("KASA Control Center has a permanent tab beside the device list", tab_center is not None and win.tabs.indexOf(tab_center) == 1 and win.tabs.tabText(1) == tr("tab.cc"))
center._pick_phone("S2")
center.devices.close_asked.emit(center.targets()[0])
pause(0.25)
check("'stop mirroring' closes that phone's view the ordinary way (phone_closed for it only); the other phone stays", closed == ["S2"] and "S2" not in win._tabs_by_serial and "S1" in win._tabs_by_serial, str(closed))
check("the list follows: one phone left, no mode choice", [p.serial for p in ws.control.phones()] == ["S1"])
center.devices.close_asked.emit(center.targets()[0])
pause(0.25)
check("the last phone stopped: the Control Center gives way to the plain note (no phone is mirrored)", closed == ["S2", "S1"] and not win.multi.center_shown())

# ================================================================================================ phones mirrored one by one (no multi view button): the Control Center's tab comes to the front by itself
ws2 = WorkspaceArm(app)
w2 = ws2.window
arm2 = ControlCenterArm(ws2.control, hooks)
ws2.set_control_center(arm2.create)
closed2 = []
w2.phone_closed.connect(closed2.append)
w2.resize(560, 900)
w2.show()
check("the tab is there before any phone is mirrored", w2.tabs.indexOf(w2.center_tab) == 1)
t2, l2 = {}, {}
for s in ("A1", "A2"):
    l2[s] = Link(s)
    t2[s] = ws2.add_phone(Device(s, "device", "M", "Phone " + s, 36, "phone"), l2[s], Canvas(), actions_for(s))
pause(0.2)
w2._detach(w2.tabs.indexOf(t2["A1"]))
pause(0.2)
check("one phone is still in a tab: nothing jumps to the front", w2.tabs.currentWidget() is not w2.center_tab)
w2._detach(w2.tabs.indexOf(t2["A2"]))
pause(0.3)
check("every phone has a window of its own: the Control Center's tab comes to the front", w2.tabs.currentWidget() is w2.center_tab and w2.center_tab.isVisible())
check("the phones' windows and connections are untouched", len(w2._floating) == 2 and not closed2 and l2["A1"].is_running and l2["A2"].is_running)
w2.tabs.setCurrentWidget(w2.picker)
pause(0.1)
w2._sync_center()
check("the person goes elsewhere: it does not jump back", w2.tabs.currentWidget() is w2.picker)
ws2.set_control_auto(False)
pause(0.1)
l2["A3"] = Link("A3")
t2["A3"] = ws2.add_phone(Device("A3", "device", "M", "Phone A3", 36, "phone"), l2["A3"], Canvas(), actions_for("A3"))
pause(0.2)
w2.tabs.setCurrentWidget(w2.picker)
w2._detach(w2.tabs.indexOf(t2["A3"]))
pause(0.3)
check("turned off in Settings: the tab stays, it just does not come by itself", w2.tabs.indexOf(w2.center_tab) == 1 and w2.tabs.currentWidget() is not w2.center_tab)
ws2.set_control_auto(True)
for s in ("A1", "A2", "A3"):
    w2._close_phone_view(s)
    pause(0.25)
check("every window closed: the tab is still there", w2.tabs.indexOf(w2.center_tab) == 1 and closed2 == ["A1", "A2", "A3"], str(closed2))

# ---- ending every mirroring at once was cancelled by the owner: no menu offers it (a phone is ended from its own card)
check("no menu command ends all mirroring", not [k for k in w2._menus._globals if "stop_all" in k] and not hasattr(w2, "stop_all"))

print("\nfailed:", fails if fails else "none")
sys.exit(1 if fails else 0)
