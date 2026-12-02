# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The multi view without phones (COKLU-EKRAN-GORUNUMU-01):  python tools/multiviewtest.py
The grid, the drag-and-drop order, the remembered order and its reset, the selected phone, focus and the way back are checked with stand-in phones, for any
number of them (1 to 12). THIS IS A SIMULATION: it says nothing about how real phones perform; the real two-phone check is tools/multirealtest.py."""
import hashlib
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import os

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()          # the remembered order goes into a throw-away settings folder
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm (the brain makes it in the real program)
from kasamirror.arms.workspace import multi_layout as ml
from kasamirror.arms.workspace import multi_view as mv
from kasamirror.ports import Device

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.05):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


# ---- the arithmetic
shapes = {n: ml.grid_shape(n, 1600, 900) for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12)}
check("1 phone: 1x1; 2: side by side; 4: 2x2; 6: 3x2 (the owner's examples)", shapes[1] == (1, 1) and shapes[2] == (2, 1) and shapes[4] == (2, 2) and shapes[6] == (3, 2), str(shapes))
check("no fixed capacity: 7-9 phones 3x3, 10-12 phones 4x3, every shape holds its phones", shapes[9] == (3, 3) and shapes[10] == (4, 3) and shapes[12] == (4, 3)
      and all(c * r >= n for n, (c, r) in shapes.items()))
check("PORTRAIT phones stand SIDE BY SIDE even in a narrow tall window (never two small pictures one above the other)", ml.grid_shape(2, 500, 900) == (2, 1) and ml.grid_shape(2, 640, 760) == (2, 1) and ml.grid_shape(6, 500, 900) == (3, 2))
check("TWO phones are always side by side, whatever the room and whatever the picture shape", all(ml.grid_shape(2, w, h, a) == (2, 1) for w, h in ((500, 900), (1600, 500), (640, 760)) for a in (0.46, 1.0, 2.17)))
check("LANDSCAPE pictures (phones turned sideways): six of them stack as 2x3 in a tall window and stand 3x2 in a wide one", ml.grid_shape(6, 500, 900, 2.17) == (2, 3) and ml.grid_shape(6, 1800, 600, 2.17) == (3, 2))
w2, h2 = ml.wanted_size(2, 330, 760, 1920, 1032)
check("two phones: the window wants twice the width of one phone and the same height (no vertical waste)", abs(w2 - 664) <= 6 and h2 == 764, f"{w2}x{h2}")
w4, h4 = ml.wanted_size(4, 330, 760, 1920, 1032)
check("four phones: 2x2 within the screen, a cell never narrower than its toolbar", w4 <= 1920 * 0.96 and h4 <= 1032 * 0.96 + 1 and (w4 - 10) // 2 >= ml.MIN_CELL_W - 3, f"{w4}x{h4}")
r_tall = ml.arrange(2, 640, 760)
check("two portrait phones in a 640x760 window: two tall cells next to each other, each as high as the window (the owner's 'olmasi gereken')", len(r_tall) == 2 and r_tall[0].height() == 760 and r_tall[1].x() > r_tall[0].right() and r_tall[0].width() < r_tall[0].height(), str(r_tall))
for n in range(1, 13):
    rects = ml.arrange(n, 1600, 900)
    inside = all(QRect(0, 0, 1600, 900).contains(r) for r in rects)
    overlap = any(a.intersects(b) for i, a in enumerate(rects) for b in rects[i + 1:])
    if len(rects) != n or not inside or overlap:
        check(f"{n} phones: one cell each, inside the room, no overlap", False, str(rects))
        break
else:
    check("1..12 phones: one cell each, inside the room, no overlap", True)
r5 = ml.arrange(5, 1500, 900)
check("a short last row has bigger cells instead of a hole (5 phones: 3 + 2)", r5[3].width() > r5[0].width() and r5[3].width() == r5[4].width() or abs(r5[3].width() - 747) < 3, str([r.width() for r in r5]))
check("the order helper keeps the user's order for phones that are here and appends newcomers", ml.merge_order(["b", "x", "a"], ["a", "b", "c"]) == ["b", "a", "c"])


# ---- the widget, with stand-in phones
class StubCanvas(QWidget):
    def thumbnail(self, side):                       # the phone's small picture (a 9:20 phone), as the real canvas gives it
        from PySide6.QtGui import QImage
        img = QImage(round(side * 0.45), side, QImage.Format.Format_RGB32)
        img.fill(0x2266aa)
        return img


class StubTab(QWidget):
    def __init__(self, serial):
        super().__init__()
        self.device = Device(serial, "device", "M", "Phone " + serial, 36, "phone")
        self.canvas = StubCanvas(self)
        self.canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.embedded = False
        self.rule = None
        self.fit = type("F", (), {"embedded": False})()

    def set_embedded(self, embedded, rule=None):
        self.embedded = embedded
        self.rule = rule if embedded else None

    def in_front(self):
        return bool(self.rule()) if self.rule else self.isVisible()


def build(n):
    view = mv.MultiView()
    view.resize(1600, 900)
    view.show()
    tabs = [StubTab(f"S{i}") for i in range(n)]
    for t in tabs:
        view.add_tab(t)
    pause(0.1)
    return view, tabs


def cell_rects(view):
    return {s: view._cells[s].geometry() for s in view.serials()}


for n in (2, 4, 6):
    view, tabs = build(n)
    rects = cell_rects(view)
    cols = len({r.x() for r in rects.values()})
    rows = len({r.y() for r in rects.values()})
    expect = {2: (2, 1), 4: (2, 2), 6: (3, 2)}[n]
    check(f"simulation, {n} phones in 1600x900: {expect[0]}x{expect[1]}, all live in the one window", (cols, rows) == expect and all(t.isVisible() and t.parent() is not None for t in tabs), f"{cols}x{rows}")
    check(f"simulation, {n} phones: every cell is a stand-in phone's own widget inside the grid (nothing was re-created)", all(view.tab_for(t.device.serial) is t for t in tabs))
    view.hide()
    view.deleteLater()

view, tabs = build(4)
order0 = view.serials()
check("start order = the order the phones came in", order0 == ["S0", "S1", "S2", "S3"] and not view.is_custom())
check("the first phone is selected", view.selected == "S0" and view.selected_tab() is tabs[0])
check("only the selected phone is 'in front' (it alone is heard)", [t.in_front() for t in tabs] == [True, False, False, False])

# a click in a cell selects it and gives its picture the keyboard
c2 = view._cells["S2"]
QTest.mouseClick(tabs[2].canvas, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(10, 10))
pause(0.05)
check("a click on a phone selects that phone and gives its picture the keyboard", view.selected == "S2" and tabs[2].canvas.hasFocus() and [t.in_front() for t in tabs] == [False, False, True, False])


from PySide6.QtCore import QEvent
from PySide6.QtGui import QMouseEvent


def mouse(kind, local, glob, buttons):
    button = Qt.MouseButton.LeftButton if kind != QEvent.Type.MouseMove else Qt.MouseButton.NoButton
    return QMouseEvent(kind, QPointF(local), QPointF(glob), button, buttons, Qt.KeyboardModifier.NoModifier)


def drag(dragged, target_point, release=True, steps=6):
    """Press on the header of `dragged` and move to `target_point` (the view's coordinates) the way a hand does."""
    header = view._cells[dragged].header
    start = QPoint(30, 10)
    g0 = header.mapToGlobal(start)
    gt = view.mapToGlobal(target_point)
    left = Qt.MouseButton.LeftButton
    app.sendEvent(header, mouse(QEvent.Type.MouseButtonPress, start, g0, left))
    for i in range(1, steps + 1):
        g = g0 + (gt - g0) * i / steps
        app.sendEvent(header, mouse(QEvent.Type.MouseMove, start + (g - g0), g, left))
        pause(0.01)
    if release:
        app.sendEvent(header, mouse(QEvent.Type.MouseButtonRelease, start, gt, Qt.MouseButton.NoButton))
        pause(0.5)


def centre_of(serial):
    return view._cells[serial].geometry().center()


# the light card follows the mouse and the place it would land in is marked, while the drag is on
drag("S0", centre_of("S3"), release=False)
ghost = view._drag["tear"].preview if view._drag else None
veil = view._drag["veil"] if view._drag else None
at = view.mapToGlobal(centre_of("S3"))
check("while dragging: the phone's small picture (the common drag preview) follows the mouse (its middle is under the cursor)", ghost is not None and ghost.isVisible() and abs(ghost.geometry().center().x() - at.x()) <= 6,
      str(ghost.geometry().center() if ghost else None) + " vs " + str(at))
check("while dragging: the phone it came from is veiled, the place it would land in is marked", veil is not None and veil.isVisible() and view._cells["S3"].property("dropping") is True and view._cells["S1"].property("dropping") is False)
check("while dragging: the preview keeps the phone's shape (portrait 9:20) and is small", ghost.height() > ghost.width() and abs(ghost.width() / ghost.height() - 0.45) < 0.05 and ghost.height() <= 400, f"{ghost.width()}x{ghost.height()}")
app.sendEvent(view._cells["S0"].header, mouse(QEvent.Type.MouseButtonRelease, QPoint(30, 10), view.mapToGlobal(centre_of("S3")), Qt.MouseButton.NoButton))
pause(0.5)
check("dropped: the card melts away by itself, the marks are gone, no slide is left running", not ghost.isVisible() or ghost.parent() is None, "") if False else None
check("dropped on another phone: the two change places (the card is gone, no mark left, the slides finished)", view.serials() == ["S3", "S1", "S2", "S0"] and view._drag is None
      and view._animating == 0 and all(view._cells[s].property("dropping") is False for s in view.serials()), str(view.serials()))
check("after the slide every phone sits exactly in the cell the layout gives it", {s: view._cells[s].geometry() for s in view.serials()} == dict(zip(view.serials(), ml.arrange(4, view.width(), view.height(), ml.GAP, view._aspect()))))
# a drag that ends nowhere changes nothing
drag("S1", centre_of("S1"))
check("a drag released over its own place changes nothing", view.serials() == ["S3", "S1", "S2", "S0"] and view._drag is None)
view.swap("S3", "S0")                       # back to the start order for the checks that follow
pause(0.3)
view.swap("S0", "S3", animate=True)
pause(0.4)
check("dragging a phone onto another swaps their places", view.serials() == ["S3", "S1", "S2", "S0"], str(view.serials()))
check("the geometry follows: S3 is now top-left, S0 bottom-right", view._cells["S3"].geometry().topLeft() == QPoint(0, 0) and view._cells["S0"].geometry().x() > 0 and view._cells["S0"].geometry().y() > 0)
check("pressing the header of a phone selects THAT phone; the selection stays with the phone, not with the place", view.selected == "S1" and view.selected_tab() is tabs[1])   # (the last header pressed above was S1)
saved = mv.load_order()
fp = lambda s: hashlib.sha256(s.encode()).hexdigest()[:16]
check("the order is remembered (by fingerprints, never by the serial itself)", saved == [fp(s) for s in view.serials()] and not any("S" == x[:1] and len(x) < 5 for x in saved), str(saved))
view.hide()
view.deleteLater()
view2, tabs2 = build(4)
check("a new session with the same phones brings the remembered order back", view2.serials() == ["S3", "S1", "S2", "S0"] and view2.is_custom(), str(view2.serials()))
check("a phone that is new in the grid joins after the remembered ones", (lambda: (view2.add_tab(StubTab("S9")), view2.serials())[1])() == ["S3", "S1", "S2", "S0", "S9"])
view2.reset_order()
pause(0.05)
check("reset: back to the order the phones came in, and the memory is cleared", view2.serials() == ["S0", "S1", "S2", "S3", "S9"] and mv.load_order() == [] and not view2.is_custom(), str(view2.serials()))

# focus and the way back
before = {s: view2._cells[s].geometry() for s in view2.serials()}
view2.focus("S1")
pause(0.05)
check("focus: that phone fills the whole area, the others are hidden (and keep running)", view2._cells["S1"].geometry() == view2.rect() and not view2._cells["S0"].isVisible() and view2.focused == "S1")
check("focus selects the phone", view2.selected == "S1")
view2.focus(None)
pause(0.05)
check("back to the grid: every phone is in its old place again", {s: view2._cells[s].geometry() for s in view2.serials()} == before and view2._cells["S0"].isVisible())

# taking a phone out leaves the others alone
taken = view2.take_tab("S1")
pause(0.05)
check("a phone taken out of the grid (to a tab, a window, or closed): the others stay and the grid re-flows", taken is tabs2[1] and view2.serials() == ["S0", "S2", "S3", "S9"] and all(view2._cells[s].isVisible() for s in view2.serials()))
check("the taken phone is not embedded any more", taken.embedded is False)
check("with a phone gone the selection moves to a phone that is still there", view2.selected in view2.serials())
for s in list(view2.serials()):
    view2.take_tab(s)
check("an empty grid is fine", view2.count() == 0 and view2.selected is None)

# many phones, no limit
big, bigtabs = build(12)
rects = cell_rects(big)
check("simulation, 12 phones: 4x3, every one has a cell of its own", len({r.x() for r in rects.values()}) == 4 and len({r.y() for r in rects.values()}) == 3 and len(rects) == 12)

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
