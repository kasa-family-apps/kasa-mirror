# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Every window stays on its screen (window_place), without phones:  python tools/windowfittest.py
Two stand-in screens that no real monitor is needed for: a large one (1920 x 1080) and, to its left, a small one with the room a 1080p screen has at 175 % (1097 x 569).
The program's real windows (main, Settings, file window, privacy, about, notices, conflict and ADB dialogs, a phone's own window with a stand-in picture) are opened, moved
between the two and checked; the user's own placement and sizes must survive."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
work = Path(tempfile.mkdtemp(prefix="kasa-test-windows-"))
(work / "screens.json").write_text(json.dumps({"screens": [{"name": "big", "x": 0, "y": 0, "width": 1920, "height": 1080},
                                                           {"name": "small", "x": -1097, "y": 0, "width": 1097, "height": 569}]}), encoding="ascii")
os.chdir(work)                                      # (the screen list is named without a path: ':' separates the plugin's options)
os.environ["QT_QPA_PLATFORM"] = "offscreen:configfile=screens.json"
os.environ["LOCALAPPDATA"] = str(work)

from PySide6.QtCore import QObject, QRect, QSize, Qt, Signal  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QWidget  # noqa: E402

sys.path.insert(0, str(ROOT / "tools"))
from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import window_place as place  # noqa: E402
from kasamirror.arms.workspace.window_memory import WindowMemory  # noqa: E402
from kasamirror.host import windows as host_windows  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

fails = []
held = {"down": False}
host_windows.mouse_button_down = lambda: held["down"]


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("de")                                      # German: the longest words
app, main, ws = rig.app, rig.window, rig.brain.workspace
screens = {s.name(): s for s in QGuiApplication.screens()}
assert set(screens) == {"big", "small"}, screens
BIG, SMALL = screens["big"].availableGeometry(), screens["small"].availableGeometry()


def pause(s=0.15):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


def settle():
    pause(place.SETTLE_MS / 1000 + 0.3)


def inside(w, area):
    f = w.frameGeometry()
    return area.contains(f)


def put(w, x, y):
    """As a drag by the user ends: the window is somewhere else."""
    w.move(x, y)
    settle()


ws.apply_look(app)
pause(0.6)
check("the main window opens inside the large screen", inside(main, BIG), str(main.frameGeometry()))

# ---- Settings, centred on a main window that stands at the left edge (the reported fault)
main.resize(642, 760)
put(main, BIG.left() + 4, 40)
rig.brain.settings.open("general")
pause(0.5)
sw = rig.brain.settings._window
check("Settings opened from a main window at the left edge lies wholly inside the screen", inside(sw, BIG), f"{sw.frameGeometry()} in {BIG}")
check("... on the main window's screen and in its own design size", sw.screen().name() == "big" and sw.size() == QSize(860, 580), f"{sw.screen().name()} {sw.size()}")
# the user's own place: partly off the edge, but easy to take hold of
put(sw, BIG.right() - 500, 200)
check("a window the user pushed partly over an edge stays where it was put", sw.frameGeometry().left() == BIG.right() - 500, str(sw.frameGeometry()))
sw.move(300, BIG.bottom() + 200)
place.fit(sw, place.MOVED)
check("a window whose title bar cannot be reached is brought back", inside(sw, BIG), str(sw.frameGeometry()))

# ---- to the small screen and back: shrink, then the earlier size again
sw.resize(900, 800)
put(sw, 200, 60)
held["down"] = True
sw.move(SMALL.left() + 60, 10)
settle()
check("while the mouse is held nothing changes under the user's hand", sw.size() == QSize(900, 800), str(sw.size()))
held["down"] = False
settle()
check("let go on the small screen: the window fits it", inside(sw, SMALL) and sw.height() < 800, f"{sw.frameGeometry()} in {SMALL}")
check("... width kept, only what did not fit was made smaller", sw.width() == 900, str(sw.size()))
put(sw, 300, 60)
check("back on the large screen it has its earlier size again", sw.size() == QSize(900, 800) and inside(sw, BIG), f"{sw.size()} {sw.frameGeometry()}")
put(sw, SMALL.left() + 60, 10)
sw.resize(700, 420)                                   # the user's own choice on the small screen
pause(0.3)
put(sw, 300, 60)
check("a size the user chose on the small screen is kept afterwards", sw.size() == QSize(700, 420), str(sw.size()))
sw.close()
sw.move(SMALL.left() - 300, 100)
sw.show()
pause(0.4)
check("a window shown again from outside every screen comes back", any(inside(sw, s) for s in (BIG, SMALL)), str(sw.frameGeometry()))
sw.close()

# ---- the main window itself: opening and saved size
put(main, 400, 100)
main.resize(700, 900)
pause(0.3)
put(main, SMALL.left() + 100, 5)
check("the main window dragged to the small screen fits it", inside(main, SMALL), f"{main.frameGeometry()}")
check("the size to remember stays the user's (700 x 900), not the small screen's", place.preferred_size(main) == QSize(700, 900), str(place.preferred_size(main)))
main._save_place()
check("... and that is what is saved", WindowMemory.load_main()["size"] == QSize(700, 900), str(WindowMemory.load_main()["size"]))
put(main, 500, 80)
check("back on the large screen it is 700 x 900 again", main.size() == QSize(700, 900), str(main.size()))
main.resize(640, 700)
put(main, SMALL.left() + 8, 5)

# ---- every other window of the program, opened while the main window is on the small screen
from kasamirror.arms.devices.adb_setup_dialog import AdbSetupDialog  # noqa: E402
from kasamirror.arms.legal.about import AboutDialog, NoticesDialog  # noqa: E402
from kasamirror.arms.transfer.window import ConflictDialog  # noqa: E402

made = []


def opened(label, w, at=None):
    if at is not None:
        w.move(*at)
    w.show()
    pause(0.4)
    f = w.frameGeometry()
    area = SMALL if SMALL.contains(f.center()) else BIG
    fits = area.contains(f)
    least = w.minimumSize().expandedTo(w.minimumSizeHint())
    check(f"{label}: opens wholly inside its screen", fits, f"{f} in {area}, minimum {least.width()}x{least.height()}")
    made.append(w)
    return w


rig.brain.settings.open("general")
pause(0.4)
check("Settings asked for again while the main window is on the small screen: wholly on a screen", inside(rig.brain.settings._window, SMALL) or inside(rig.brain.settings._window, BIG), str(rig.brain.settings._window.frameGeometry()))
rig.brain.settings._window.close()
sw.resize(860, 580)
sw.move(SMALL.left() - 200, -50)
opened("Settings over the corner of the small screen", sw)
rig.brain.legal.show_privacy(main)
pause(0.4)
privacy = next(w for w in QApplication.topLevelWidgets() if type(w).__name__ == "PrivacyDialog" and w.isVisible())
check("privacy window: inside its screen", inside(privacy, SMALL) or inside(privacy, BIG), str(privacy.frameGeometry()))
made.append(privacy)
rig.brain.transfer.show()
pause(0.5)
files = rig.brain.transfer._window
check("file window: inside its screen", inside(files, SMALL) or inside(files, BIG), str(files.frameGeometry()))
put(files, SMALL.left() + 40, 8)
check("file window moved to the small screen: inside it", inside(files, SMALL), str(files.frameGeometry()))
made.append(files)
opened("an empty dialog shown from beyond the right edge", QDialog(main), (BIG.right() - 40, 300))
opened("about window", AboutDialog(main), (BIG.right() - 60, BIG.bottom() - 40))
opened("licence notices window", NoticesDialog(main), (SMALL.left() + 700, 400))
opened("file conflict question", ConflictDialog(files, "a-rather-long-file-name-of-a-holiday-picture.jpg"), (SMALL.left() - 100, 500))
opened("ADB preparation window", AdbSetupDialog(main), (BIG.right() - 100, BIG.bottom() - 100))
check("no window was grown past what it was designed to need", files.width() <= 984, str(files.size()))
for w in made:
    w.close()

# ---- windows that are not touched
loose = QWidget(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
loose.resize(200, 100)
loose.move(BIG.right() - 20, 300)
loose.show()
pause(0.3)
check("balloons and frameless helpers are left where they are", loose.pos().x() == BIG.right() - 20, str(loose.pos()))
loose.close()
sw.show()
sw.showMaximized()
settle()
check("a maximized window is Windows' business", sw.isMaximized())
sw.showNormal()
sw.close()


# ---- a phone's own window: the picture keeps its shape and the zoom, nothing is saved as the user's size
class Canvas(QWidget):
    native_changed = Signal()
    view_rotation = 0
    zoom = None

    def native_size(self): return (1080, 2400)
    def rotated_native_size(self): return (1080, 2400)
    def rotate_view(self, d): pass
    def set_zoom_size(self, s): self.zoom = s
    def picture_size(self): return (float(self.width()), float(self.height()))
    def picture_rect(self): return QRect(0, 0, self.width(), self.height())
    def set_message(self, t): pass
    def dispose(self): pass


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
    def send(self, *a): pass


put(main, 300, 100)
tab = ws.add_phone(Device("W1", "device", "M", "Phone W1", 36, "phone"), Link("W1"), Canvas(), [])
pause(0.4)
main._open_floating(tab, None)
pause(0.8)
phone = main._floating[0]
put(phone, 500, 20)
if not tab.fit.ready:
    tab.fit.place_first()
tab.fit.size_picture(QSize(405, 900))
pause(1.2)
held_size = tab.canvas.size()
saved = WindowMemory.load_view("W1", True)
ratio = held_size.width() / held_size.height()
check("phone window on the large screen: ready, picture in the phone's shape", tab.fit.ready and abs(ratio - 0.45) < 0.01 and inside(phone, BIG), f"{held_size} {phone.frameGeometry()}")
real = QSize(tab.fit._zoom_size) if tab.fit._zoom_size is not None else None
put(phone, SMALL.left() + 200, 4)
pause(1.2)
now = tab.canvas.size()
check("moved to the small screen: it fits", inside(phone, SMALL), f"{phone.frameGeometry()} in {SMALL}")
check("... only the picture area was made smaller; the picture keeps its zoom (drawn at its size, never stretched)", now.height() < held_size.height() and now.width() <= held_size.width() and tab.fit._zoom_size == real and tab.canvas.zoom == real, f"{now} zoom {tab.canvas.zoom} / {real}")
check("... and the small size is not remembered as the user's", WindowMemory.load_view("W1", True) == saved, f"{WindowMemory.load_view('W1', True)} / {saved}")
put(phone, 500, 20)
pause(0.6)
check("back on the large screen the picture has its earlier size", abs(tab.canvas.width() - held_size.width()) <= 1 and abs(tab.canvas.height() - held_size.height()) <= 1, f"{tab.canvas.size()} / {held_size}")
tab.fit._zoom_size = None                              # a picture that fills its window (the window was resized by hand)
tab.fit._apply_display()
put(phone, SMALL.left() + 200, 4)
pause(1.2)
check("a picture that fills its window still fills the smaller one, in its own shape", inside(phone, SMALL) and tab.fit._zoom_size is None and tab.canvas.zoom is None, f"{tab.canvas.size()} {tab.canvas.zoom}")
put(phone, 500, 20)
pause(0.6)
tab.fit.set_picture(QSize(486, 1080))                  # a zoom larger than the small screen can show
zoom = QSize(tab.fit._zoom_size)
pause(1.2)
put(phone, SMALL.left() + 200, 4)
check("a zoomed picture keeps its zoom on the small screen (it is moved inside the window)", inside(phone, SMALL) and tab.fit._zoom_size == zoom and tab.canvas.zoom == zoom, f"{tab.fit._zoom_size} {tab.canvas.zoom} {phone.frameGeometry()}")
put(phone, SMALL.left() - 200, 200)
check("dragged where its title bar is lost, it comes back inside", place.title_reachable(phone.frameGeometry(), QGuiApplication.screens()), str(phone.frameGeometry()))
phone.close()

# ---- no needless black edges: with the aspect lock on the window takes the picture's shape by itself, whatever changed it
from kasamirror.arms.workspace.window_fit import lock_setting  # noqa: E402


def shape_of(c):
    return c.width() / c.height()


WindowMemory.save_view("W2", True, QSize(500, 700))                   # a remembered window of another shape (an old, hand-made one)
put(main, 300, 40)
tab2 = ws.add_phone(Device("W2", "device", "M", "Phone W2", 36, "phone"), Link("W2"), Canvas(), [])
pause(0.4)
if not tab2.fit.ready:
    tab2.fit.place_first()
pause(1.2)
check("first picture with a remembered window: the picture fills it, in the phone's shape", abs(shape_of(tab2.canvas) - 0.45) < 0.005 and tab2.fit._zoom_size is None, f"{tab2.canvas.size()} {tab2.fit._zoom_size}")
before_bar = tab2.canvas.size()
tab2.status.setMinimumHeight(tab2.status.height() + 90)                # a bar around the picture grows: the window stays, the picture area shrinks
pause(1.2)
check("a bar that grows is part of the sum: the window is reshaped around the picture", abs(shape_of(tab2.canvas) - 0.45) < 0.005 and tab2.canvas.height() < before_bar.height(), f"{before_bar} -> {tab2.canvas.size()}")
tab2.status.setMinimumHeight(0)
pause(1.2)
check("... and when it shrinks again", abs(shape_of(tab2.canvas) - 0.45) < 0.005, str(tab2.canvas.size()))
tab2.fit.zoom_to(125)
pause(1.0)
zoomed = tab2.fit._zoom_size
check("a zoom keeps its size and the window is around it", zoomed is not None and (tab2.canvas.size() == zoomed or zoomed.height() > tab2.fit.viewport().height()), f"{tab2.canvas.size()} {zoomed}")
lock_setting.set(False)
tab2.fit.locked = False
tab2.fit.zoom_reset()
pause(0.6)
main.resize(main.width() + 200, main.height())
pause(1.2)
check("lock off: a hand-made shape is left alone", abs(shape_of(tab2.canvas) - 0.45) > 0.05, str(tab2.canvas.size()))
lock_setting.set(True)
tab2.fit.set_locked(True)
pause(1.2)
check("lock on again: the window takes the shape at once", abs(shape_of(tab2.canvas) - 0.45) < 0.005 or tab2.fit._zoom_size is not None, f"{tab2.canvas.size()} {tab2.fit._zoom_size}")
tab2.fit.zoom_to(25)
pause(1.2)
check("a zoom smaller than a window can be: the smallest window in the phone's shape", abs(shape_of(tab2.canvas) - 0.45) < 0.01 and tab2.canvas.width() <= tab2.fit.limits()[1].width() + 1, f"{tab2.canvas.size()} {tab2.fit.limits()}")
main.showMaximized()
pause(1.0)
big = tab2.canvas.size()
pause(0.6)
check("a maximized window is not reshaped", main.isMaximized() and tab2.canvas.size() == big)
main.showNormal()
pause(1.0)
ws.close_view("W2") if hasattr(ws, "close_view") else main._close_phone_view("W2")
pause(0.4)

# ---- after a screen change: mostly out of sight comes back, mostly visible stays
rig.brain.settings.open("general")
pause(0.3)
sw = rig.brain.settings._window
sw.resize(700, 400)
put(sw, 300, 100)
sw.move(BIG.right() - 650, 100)
pause(0.1)
place.fit(sw, place.SCREENS)
check("after a screen change a window that is mostly visible stays", sw.frameGeometry().left() == BIG.right() - 650, str(sw.frameGeometry()))
sw.move(BIG.right() - 300, 100)
place.fit(sw, place.SCREENS)
check("... one mostly out of sight comes back", inside(sw, BIG), str(sw.frameGeometry()))
keeper = place.watch_windows()
check("there is one watcher for the whole program", keeper is place.watch_windows() and len([c for c in app.children() if isinstance(c, place.ScreenKeeper)]) == 1)
rig.brain.shutdown()
check("the end of the program lets go of the whole application: no watcher is left on it", place._keeper is None)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.exit(1 if fails else 0)          # an ordinary end, as the program's own: a fault while Qt and Python are taken apart fails the test
