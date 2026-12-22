# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The size of the device list and the names of the tabs' crosses:  python tools/listsizetest.py   (stand-in phones, no phone)
A phone's tab makes the window as narrow as the phone. Back on the device list the window has the size the person gave the list, and only that size is remembered for the next start.
The cross of a tab says what it does in the language of the program."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-listsize-")
from PySide6.QtCore import QObject, QRect, QSize, Signal
from PySide6.QtWidgets import QApplication, QTabBar, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.language import catalog
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace.window_memory import WindowMemory
from kasamirror.ports import Device, texts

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


state = {"lang": "tr"}
texts.install(lambda key, **v: catalog.load(state["lang"]).get(key, key).format(**v))
ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
win.show()
pause(0.3)
win.resize(620, 700)
pause(0.9)
LIST = QSize(win.size())
check("the size the person gave the device list is remembered", WindowMemory.load_main()["size"] == LIST, str(WindowMemory.load_main()["size"]))
tab = ws.add_phone(Device("S1", "device", "M", "Phone 1", 36, "phone"), Link("S1"), Canvas(), [])
win.tabs.setCurrentWidget(tab)
pause(0.4)
win.resize(310, 640)                                         # as narrow as a phone (what fitting the picture does)
pause(0.9)
check("a phone's tab leaves the remembered list size alone", WindowMemory.load_main()["size"] == LIST and win.width() < LIST.width(), f"{win.size()}")
win.tabs.setCurrentWidget(win.picker)
pause(0.9)
check("back on the list: its own size again, and that is what is remembered", win.size() == LIST and WindowMemory.load_main()["size"] == LIST, f"{win.size()} {WindowMemory.load_main()['size']}")
win.resize(700, 720)
pause(0.9)
check("a new size of the list is taken over", WindowMemory.load_main()["size"] == QSize(700, 720))
win.tabs.setCurrentWidget(tab)
pause(0.3)
win.resize(310, 640)
pause(0.3)
win._close_tab(win.tabs.indexOf(tab))
pause(0.9)
check("the phone is closed: the list comes back in its new size", win.tabs.currentWidget() is win.picker and win.size() == QSize(700, 720), str(win.size()))

tab = ws.add_phone(Device("S2", "device", "M", "Phone 2", 36, "phone"), Link("S2"), Canvas(), [])
pause(0.2)


def cross():
    bar, i = win.tabs.tabBar(), win.tabs.indexOf(tab)
    return next(b for b in (bar.tabButton(i, s) for s in (QTabBar.ButtonPosition.RightSide, QTabBar.ButtonPosition.LeftSide)) if b is not None)


check("the cross of a tab is named in Turkish", cross().accessibleName() == cross().toolTip() == "Sekmeyi kapat", cross().accessibleName())
for code in ("ar", "ja", "en"):
    state["lang"] = code
    texts.changed.emit()
    pause(0.1)
    check(f"... and follows the language ({code})", cross().accessibleName() == catalog.load(code)["tab.close"], cross().accessibleName())
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
