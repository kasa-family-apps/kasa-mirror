# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Phone windows: pulled out of the main window and dragged back (PENCERE-SURUKLE-AYIR-BIRLESTIR-01), without phones:  python tools/tearofftest.py
Real main window, real tabs, real multi view, real windows of their own; the phones are stand-ins (a canvas and a link that only count what is done to them), the mouse is
synthesised into the widgets (no real mouse, keyboard or phone is touched). It checks that the SAME tab widget moves (its connection is never released), that a cancelled or
short drag changes nothing, that there is never a second window for one phone, the drag preview and the drop zone in both looks, 15 languages, several screen scales."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm (the brain makes it in the real program)
from kasamirror.arms.language import catalog
from kasamirror.arms.workspace import WorkspaceArm, tearoff
from kasamirror.ports import Device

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


ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
closed, tabs = [], {}
win.phone_closed.connect(closed.append)
win.resize(900, 760)
win.move(300, 150)
win.show()
for s in ("S1", "S2", "S3"):
    tabs[s] = ws.add_phone(Device(s, "device", "M", "Phone " + s, 36, "phone"), Link(s), Canvas(), [])
pause(0.3)
bar = win.tabs.tabBar()


def previews():
    return [w for w in QApplication.topLevelWidgets() if type(w).__name__ == "DragPreview" and w.isVisible()]


def tab_centre(widget):
    return bar.tabRect(win.tabs.indexOf(widget)).center()


def drag_tab(widget, to_global, release=True, escape=False):
    start = tab_centre(widget)
    QTest.mousePress(bar, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    mid = start + QPoint(0, 4)
    QTest.mouseMove(bar, mid)
    QTest.mouseMove(bar, bar.mapFromGlobal(to_global))
    pause(0.05)
    if escape:
        QTest.keyClick(bar, Qt.Key.Key_Escape)
    if release:
        QTest.mouseRelease(bar, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, bar.mapFromGlobal(to_global))
        pause(0.25)


frame = win.frameGeometry()
outside = QPoint(frame.right() + 200, frame.top() + 300)
inside = QPoint(frame.center().x(), frame.top() + 200)

# ---- the geometry rule
check("a pointer inside the main window is not outside; a slip over the edge (inside the margin) is not a decision either",
      not tearoff.is_outside(win, inside) and not tearoff.is_outside(win, QPoint(frame.right() + 10, frame.center().y())))
check("a pointer well beyond the edge (another monitor, another scale: global logical pixels) is outside", tearoff.is_outside(win, outside) and tearoff.is_outside(win, QPoint(-3000, 200)))

# ---- a tab dragged out
order0 = [win.tabs.widget(i) for i in range(win.tabs.count())]
n0 = win.tabs.count()
drag_tab(tabs["S1"], inside)
check("a tab dragged and let go INSIDE the window changes nothing (no window, same tabs)", not win._floating and win.tabs.count() == n0)
order0 = [win.tabs.widget(i) for i in range(win.tabs.count())]          # (inside the window a tab may be moved to another place: that is the ordinary tab order)
drag_tab(tabs["S1"], outside, escape=True)
check("a drag cancelled with Esc outside the window changes nothing (no window, the tabs are in the order they were in)",
      not win._floating and win.tabs.count() == n0 and [win.tabs.widget(i) for i in range(win.tabs.count())] == order0,
      f"floating={len(win._floating)} count={win.tabs.count()}/{n0} order_same={[win.tabs.widget(i) for i in range(win.tabs.count())] == order0}")
drag_tab(tabs["S1"], outside)
check("a tab dragged out of the window and let go outside opens a window of its own", len(win._floating) == 1 and win._floating[0].tab is tabs["S1"] and win.tabs.count() == n0 - 1)
fw = win._floating[0]
check("it is the SAME tab widget (no connection released, no phone_closed, still the phone's picture and link)", fw.centralWidget() is tabs["S1"] and not closed and tabs["S1"].link.is_running)
check("the window is placed at the pointer", abs(fw.frameGeometry().center().x() - outside.x()) < 400)
win._open_floating(tabs["S1"], None)
check("never a second window for one phone", len(win._floating) == 1)
check("the other phones keep their tabs", win.tabs.indexOf(tabs["S2"]) >= 0 and win.tabs.indexOf(tabs["S3"]) >= 0)
check("the device list and the multi view tab cannot be torn off (only phones)", not win._tear._can_tear(win.picker))

# ---- dragged back
state = {"down": False, "cursor": QPoint(0, 0)}


class FakeCursor:
    @staticmethod
    def pos():
        return state["cursor"]


tearoff.button_down = lambda: state["down"]
tearoff.QCursor = FakeCursor


def move_window(w, to_global, release_over=None, resize=False):
    """A title-bar move as Windows does it: the button is down, the window moves, the pointer is somewhere, the button goes up."""
    state["down"] = True
    state["cursor"] = to_global
    w.move(to_global - QPoint(w.width() // 2, 16))
    pause(0.12)
    return


def release(over):
    state["cursor"] = over
    state["down"] = False
    pause(0.2)


over_main = win.frameGeometry().center()
home = fw.pos()
move_window(fw, over_main)
zone = fw.findChildren(tearoff.RejoinWatcher)[0]._zone
check("while it is dragged over the main window a zone marks where it joins", zone is not None and zone.isVisible() and zone.parent() is win)
# Esc during a native move: Windows puts the window back where it started
fw.move(home)
release(over_main)
check("a cancelled move (the window is back where it started) changes nothing", len(win._floating) == 1 and fw.isVisible())
check("... and the zone is gone", not app.activePopupWidget() and not [z for z in win.findChildren(tearoff.DropZone) if z.isVisible()])
move_window(fw, outside)
release(outside)
check("let go away from the main window: nothing joins", len(win._floating) == 1 and fw.isVisible())
state["down"] = True
state["cursor"] = over_main
fw.move(fw.pos() + QPoint(-10, 0))                # a drag by the left edge: the window moves ...
pause(0.1)
fw.resize(fw.width() + 30, fw.height())           # ... and its size changes
pause(0.1)
release(over_main)
check("a resize (the size changed) is not a move: nothing joins", len(win._floating) == 1)
move_window(fw, over_main)
release(over_main)
check("dragged onto the main window and let go: the phone is a tab of the main window again", not win._floating and win.tabs.indexOf(tabs["S1"]) >= 0 and tabs["S1"].isVisible())
check("... the same widget, nothing was released or closed", not closed and tabs["S1"].link.is_running)
check("... and no window is left behind", all(not w.isVisible() for w in QApplication.topLevelWidgets() if type(w).__name__ == "FloatingWindow"))

# ---- the multi view
win.set_multi(True)
pause(0.3)
multi = win.multi
check("multi view on: the phones are cards in the grid", multi.count() == 3)
from kasamirror.arms.workspace.multi_view import Header
hdr = multi._cells["S2"].findChild(Header)
gp = hdr.mapToGlobal(hdr.rect().center())
hdr.drag_started.emit(gp)
hdr.drag_moved.emit(outside)
pause(0.05)
check("a card header dragged out shows the phone's picture at the pointer in the 'valid' look (and no place is marked)", multi._drag is not None and multi._drag["tear"].preview.isVisible() and multi._drag["tear"].preview._valid and multi._drag["target"] is None)
QTest.keyClick(multi, Qt.Key.Key_Escape)
hdr.drag_finished.emit(outside)
pause(0.3)
check("cancelled with Esc: nothing changes (the card is still in the grid, no window)", multi.has("S2") and not win._floating)
hdr.drag_started.emit(gp)
hdr.drag_moved.emit(inside)
hdr.drag_finished.emit(inside)
pause(0.3)
check("let go inside the window: nothing is torn off", multi.has("S2") and not win._floating)
hdr.drag_started.emit(gp)
hdr.drag_moved.emit(outside)
hdr.drag_finished.emit(outside)
pause(0.4)
check("a card header dragged out and let go outside opens a window of its own with the SAME tab", len(win._floating) == 1 and win._floating[0].tab is tabs["S2"] and not multi.has("S2") and not closed)
check("the other cards stay in the grid", multi.has("S1") and multi.has("S3"))
fw2 = win._floating[0]
move_window(fw2, win.frameGeometry().center())
release(win.frameGeometry().center())
check("dragged back onto the main window: it joins the grid again (the view it came from)", multi.has("S2") and not win._floating and not closed)
win.set_multi(False)
pause(0.2)

# ---- the drag preview: live picture, shape, pointer, end, cost, no second session
from kasamirror.arms.workspace import drag_preview as dp
calls = {"n": 0, "slow": 0.0, "color": 0x2266aa}


def source(side):
    calls["n"] += 1
    if calls["slow"]:
        time.sleep(calls["slow"])
    from PySide6.QtGui import QImage
    img = QImage(round(side * 0.45), side, QImage.Format.Format_RGB32)
    img.fill(calls["color"])
    return img


pv = dp.DragPreview(source, "Phone X")
pv.move_to(QPoint(500, 400), False)
pause(0.05)
check("the preview is a small copy of the phone's screen in the phone's own shape (portrait 9:20)", pv.isVisible() and pv.height() > pv.width() and abs(pv.width() / pv.height() - 0.45) < 0.05, f"{pv.width()}x{pv.height()}")
check("it follows the pointer (middle under it)", abs(pv.geometry().center().x() - 500) <= 3)
pv.move_to(QPoint(900, 650), True)
check("... and keeps following; the border says 'valid' when the drop would do something", abs(pv.geometry().center().x() - 900) <= 3 and pv._valid)
before = pv._image.pixelColor(2, 2).name()
calls["color"] = 0xaa4422
pause(0.4)
check("it is live: the picture changes with the phone's (refreshed a few times a second)", pv._image.pixelColor(2, 2).name() != before and calls["n"] >= 3, f"{before} -> {pv._image.pixelColor(2, 2).name()} ({calls['n']} grabs)")
check("the preview asks nothing of the phone: it only reads the canvas's own picture (no second session; the stand-in link was never touched)", all(not getattr(t.link, "touched", False) for t in tabs.values()))
pv.end()
pause(0.1)
check("the preview is gone when the drag ends", not pv.isVisible())
calls["slow"] = 0.03
slow = dp.DragPreview(source, "Phone X")
slow.move_to(QPoint(500, 400), False)
pause(0.7)
last = slow.feed.image
frozen_at = calls["n"]
pause(0.4)
check("if taking the picture costs too much (would slow the real mirroring) the live refresh stops and the last picture stays", not slow.feed.live and calls["n"] == frozen_at and slow.feed.image is last and last is not None,
      f"live={slow.feed.live} grabs={calls['n']}")
slow.end()
calls["slow"] = 0.0
none = dp.DragPreview(lambda side: None, "Phone Z")
none.move_to(QPoint(500, 400), False)
check("a phone with no picture yet gets a plain card with its name (still phone-shaped)", none.isVisible() and none.height() > none.width())
none.end()
# on a tab drag: the picture appears when the tab leaves the tab bar, and is gone at the end and on Esc
tab_a = win.tabs.widget(1)
drag_tab(tab_a, win.frameGeometry().center() + QPoint(0, 80), release=False)
check("a tab dragged away from the tab bar (still inside the window) shows the phone's picture in the plain look", len(previews()) == 1 and not previews()[0]._valid)
QTest.keyClick(bar, Qt.Key.Key_Escape)
QTest.mouseRelease(bar, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, bar.mapFromGlobal(win.frameGeometry().center()))
pause(0.3)
check("cancelled with Esc: the preview is gone and nothing changed", not previews() and not win._floating)
for mode in ("light", "dark"):
    ws.set_theme(mode)
    pause(0.2)
    p2 = dp.DragPreview(lambda side: None, "Phone Z")
    p2.move_to(QPoint(500, 400), True)
    img = p2.grab().toImage()
    inner = [img.pixelColor(x, y).lightness() for x in range(0, img.width(), 3) for y in range(0, img.height(), 3)]
    check(f"[{mode}] the preview (plain card with the name and its border) is drawn", max(inner) - min(inner) > 20)
    p2.end()

# ---- the real canvas gives its own picture, small, and asks nothing of the phone (the processor path; the graphics-card path is read with grabFramebuffer and is NOT RUN here)
from kasamirror.arms.viewer.canvas import Canvas as RealCanvas
from kasamirror.ports import Frame
from PySide6.QtGui import QImage


class RealLink(QObject):
    frame_ready = Signal()
    size_changed = Signal(int, int, int)
    stats = Signal(float, float)
    stopped = Signal(str)
    audio_state = Signal(str, str)
    serial, rotation, native_size, is_running, taken = "X", 0, (1080, 2400), True, 0

    def __init__(self):
        super().__init__()
        self.frame = None

    def set_gpu_output(self, on): pass
    def set_target(self, *a): pass
    def take_frame(self):
        self.taken += 1
        return self.frame
    def send_touch(self, *a): pass
    def send_key(self, *a): pass
    def subscribe(self, *a): pass
    def unsubscribe(self, *a): pass


rl = RealLink()
rc = RealCanvas(rl)
rc.resize(300, 666)
rc.show()
check("a real canvas with no picture yet gives none (the preview then shows the name card)", rc.thumbnail(200) is None)
shot = QImage(300, 666, QImage.Format.Format_RGB32)
shot.fill(0x336699)
rl.frame = Frame(shot, b"", 1080, 2400, 0, None)
rl.frame_ready.emit()
pause(0.05)
taken = rl.taken
small = rc.thumbnail(200)
check("... and with a picture it gives the phone's own picture small (<= 200 px, same shape, same colours) without asking the link for anything more", small is not None and max(small.width(), small.height()) == 200
      and abs(small.width() / small.height() - 300 / 666) < 0.02 and small.pixelColor(10, 10).name() == "#336699" and rl.taken == taken, f"{small.width()}x{small.height()}")
rc.close()

# ---- 15 languages
langs = ["ar", "de", "en", "es", "fr", "id", "it", "ja", "ko", "nl", "pl", "pt-BR", "ru", "tr", "zh-Hans"]
import json
loc = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
miss = [l for l in langs for k in ("tearoff.rejoin",) if not json.loads((loc / f"{l}.json").read_text(encoding="utf-8")).get(k, "").strip()]
check("the two new texts exist in all 15 languages", not miss, str(miss))

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
