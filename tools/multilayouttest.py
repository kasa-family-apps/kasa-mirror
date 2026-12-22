# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The five layouts of the multi view (COKLU-YERLESIM-01), without phones:  python tools/nophone.py multilayouttest
Automatic (the old rule, unchanged), single row, single column, equal grid and custom columns, with 1, 2, 3, 5, 7 and 10 stand-in phones; the switches between them; scrolling and the
minimum cell size; the order and the layout remembered; nothing re-created or re-parented when the layout changes (a layout change touches no connection: the phones' widgets stay
exactly where they are in the widget tree and only get another place). THIS IS A SIMULATION: the pictures' own shape is kept by each phone's canvas, which a layout never touches."""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-mlt-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QEvent, QRect, Qt
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.workspace import multi_layout as ml
from kasamirror.arms.workspace import multi_view as mv
from kasamirror.arms.workspace.multi_setting import setting
from kasamirror.ports import Device

fails = []
COUNTS = (1, 2, 3, 5, 7, 10)


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.04):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.004)


# ================================================================================================ 1: the arithmetic
check("the five layouts exist and automatic is the first (the default)", ml.MODES == ("auto", "row", "column", "grid", "custom"))
same = True
for n in COUNTS:
    for w, h in ((1600, 900), (900, 1200), (640, 760)):
        rects, cw, ch, sh, sv = ml.layout(n, w, h, "auto", 0, 16)
        same &= rects == ml.arrange(n, w, h) and (cw, ch, sh, sv) == (w, h, False, False)
check("automatic is the old rule, cell for cell, and never scrolls (1, 2, 3, 5, 7, 10 phones; wide, tall and narrow rooms)", same)
shapes = {m: {n: ml.shape_for(m, n, 3, 1600, 900) for n in COUNTS} for m in ml.MODES}
check("single row: n columns, 1 row; single column: 1 column, n rows", all(shapes["row"][n] == (n if n > 1 else 1, 1) and shapes["column"][n] == (1, n) for n in COUNTS))
check("equal grid: the squarest grid (7 -> 3x3, 10 -> 4x3, 5 -> 3x2, 3 -> 2x2)", shapes["grid"][7] == (3, 3) and shapes["grid"][10] == (4, 3) and shapes["grid"][5] == (3, 2) and shapes["grid"][3] == (2, 2), str(shapes["grid"]))
check("custom: the chosen number of columns, never more than there are phones (3 columns: 7 -> 3x3, 2 -> 2x1)", shapes["custom"][7] == (3, 3) and shapes["custom"][2] == (2, 1) and shapes["custom"][1] == (1, 1) and ml.shape_for("custom", 7, 12, 1600, 900) == (7, 1))
ok = True
for mode in ml.MODES:
    for n in COUNTS:
        for columns in (1, 2, 3, 5, 12):
            for w, h in ((1600, 900), (800, 500), (1200, 1000)):
                rects, cw, ch, sh, sv = ml.layout(n, w, h, mode, columns, 16)
                inside = all(QRect(0, 0, cw, ch).contains(r) for r in rects)
                overlap = any(a.intersects(b) for i, a in enumerate(rects) for b in rects[i + 1:])
                if len(rects) != n or not inside or overlap:
                    ok = False
                    print("      broken:", mode, n, columns, w, h, len(rects), inside, overlap)
check("every layout, 1-10 phones, 1-12 columns, three rooms: one cell per phone, all inside the content, no overlap", ok)
ok = True
for mode in ("row", "column", "grid", "custom"):
    for n in COUNTS:
        rects, cw, ch, sh, sv = ml.layout(n, 1600, 900, mode, 3, 16)
        ok &= len({(r.width(), r.height()) for r in rects}) <= 2 and all(r.width() >= ml.MIN_CELL_W - 1 and r.height() >= ml.MIN_CELL_H - 1 for r in rects)     # (equal cells; one pixel of rounding)
check("the other four: equal cells (rounding only) and never below the minimum cell size", ok)
r7 = ml.layout(7, 1600, 900, "row", 3, 16)
r5 = ml.layout(5, 1600, 900, "row", 3, 16)
check("7 phones in a single row do not fit a 1600 px room (7 x 280 + gaps): the room scrolls sideways, cells stay 280 wide; 5 phones fit and do not scroll", r7[3] and not r7[4] and r7[1] == 7 * 280 + 6 * ml.GAP and all(r.width() == 280 for r in r7[0]) and not r5[3] and not r5[4], str((r7[1:], r5[1:])))
c7 = ml.layout(7, 1600, 900, "column", 3, 16)
check("7 phones in a single column do not fit 900 px (7 x 260 + gaps): the room scrolls up and down", c7[4] and not c7[3] and c7[2] == 7 * 260 + 6 * ml.GAP, str(c7[1:]))
g = ml.layout(7, 1600, 900, "grid", 3, 16)
check("equal grid with a short last row: the last cell keeps the size of the others and stands at the left", g[0][6].width() == g[0][0].width() and g[0][6].height() == g[0][0].height() and g[0][6].x() == 0, str(g[0][6]))
w, h = ml.wanted_size(7, 330, 760, 1920, 1032, 0.46, "row")
check("the window the multi view asks for follows the layout (7 in a row: as wide as the screen allows, one phone high)", h <= 800 and w >= 1500, f"{w}x{h}")

# ================================================================================================ 2: the widget with stand-in phones
class StubCanvas(QWidget):
    def thumbnail(self, side):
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
        self.touched = 0                                           # what could restart a phone: being embedded or taken out
        self.reparented = 0
        self.fit = type("F", (), {"embedded": False})()

    def set_embedded(self, embedded, rule=None):
        self.touched += 1
        self.embedded = embedded
        self.rule = rule if embedded else None

    def event(self, e):
        if e.type() == QEvent.Type.ParentChange:
            self.reparented += 1
        return super().event(e)

    def in_front(self):
        return bool(self.rule()) if self.rule else self.isVisible()


def build(n, w=1600, h=900):
    view = mv.MultiView()
    view.resize(w, h)
    view.show()
    tabs = [StubTab(f"S{i}") for i in range(n)]
    for t in tabs:
        view.add_tab(t)
    pause(0.08)
    return view, tabs


def state_ok(view, tabs, mode, columns):
    """Every invariant of one state of the view."""
    cells = [view._cells[s] for s in view.serials()]
    rects = [c.geometry() for c in cells]
    surface = view._surface.rect()
    n = len(tabs)
    inside = all(surface.contains(r) for r in rects)
    overlap = any(a.intersects(b) for i, a in enumerate(rects) for b in rects[i + 1:])
    visible = all(c.isVisible() for c in cells)
    kept = all(t.parent() is view._cells[t.device.serial] and t.embedded for t in tabs)
    return len(rects) == n and inside and not overlap and visible and kept


for n in COUNTS:
    view, tabs = build(n)
    base_touch = [t.touched for t in tabs]
    base_parent = [t.reparented for t in tabs]
    bad = []
    for mode in ml.MODES:
        for columns in ((2, 3) if mode == "custom" else (2,)):
            setting.set_columns(columns)
            setting.set_mode(mode)
            pause(0.03)
            if mode == "custom":
                setting.set_columns(columns)
            pause(0.03)
            if not state_ok(view, tabs, mode, columns):
                bad.append((mode, columns))
            cols, rows = ml.shape_for(mode, n, columns, view.width(), view.height(), view._aspect())
            xs = len({view._cells[s].geometry().x() for s in view.serials()})
            ys = len({view._cells[s].geometry().y() for s in view.serials()})
            if mode != "auto" and (xs, ys) != (min(cols, n), rows):
                bad.append((mode, columns, "shape", (xs, ys), (cols, rows)))
            sh = view._scroll.horizontalScrollBar().isVisible()
            sv = view._scroll.verticalScrollBar().isVisible()
            want = ml.layout(n, view.width(), view.height(), mode, columns, view._scroll.verticalScrollBar().sizeHint().width())[3:]
            if (sh, sv) != want:
                bad.append((mode, columns, "bars", (sh, sv), want))
    check(f"{n} phone(s): all five layouts in turn: one cell each, inside the surface, no overlap, the shape the layout says, the scroll bars exactly when the layout needs them", not bad, str(bad[:3]))
    check(f"{n} phone(s): the layout changes touched no phone (nobody was re-embedded or re-parented: no connection is restarted)", [t.touched for t in tabs] == base_touch and [t.reparented for t in tabs] == base_parent)
    setting.set_mode("auto")
    view.hide()
    view.deleteLater()

# random walks between layouts, focus and back, resizes
random.seed(7)
view, tabs = build(7)
base = [(t.touched, t.reparented) for t in tabs]
bad = 0
for step in range(60):
    action = random.choice(("mode", "mode", "columns", "focus", "unfocus", "resize"))
    if action == "mode":
        setting.set_mode(random.choice(ml.MODES))
    elif action == "columns":
        setting.set_columns(random.randint(1, 12))
    elif action == "focus":
        view.focus(random.choice(view.serials()))
    elif action == "unfocus":
        view.focus(None)
    else:
        view.resize(random.choice((900, 1200, 1600)), random.choice((500, 800, 1000)))
    pause(0.015)
    if view.focused is None:
        cells = [view._cells[s].geometry() for s in view.serials()]
        if len(cells) != 7 or any(a.intersects(b) for i, a in enumerate(cells) for b in cells[i + 1:]) or not all(view._surface.rect().contains(c) for c in cells):
            bad += 1
    else:
        only = [c for c in view._cells.values() if c.isVisible()]
        if len(only) != 1 or only[0].geometry() != view._surface.rect():
            bad += 1
check("60 random steps (layout, columns, focus a phone and back, resize the room): every state sound (no overlap, inside the surface; a focused phone fills the area alone)", bad == 0, f"{bad} bad")
check("... and still not one phone was re-embedded or re-parented", [(t.touched, t.reparented) for t in tabs] == base)
view.hide()
view.deleteLater()
setting.reset()

# scrolling: a phone selected beyond the room is brought into view; automatic never scrolls
view, tabs = build(10)
setting.set_mode("auto")
pause(0.05)
check("automatic with 10 phones: no scroll bar (as before)", not view._scroll.horizontalScrollBar().isVisible() and not view._scroll.verticalScrollBar().isVisible())
setting.set_mode("row")
pause(0.05)
bar = view._scroll.horizontalScrollBar()
check("single row with 10 phones in 1600 px: a sideways scroll bar, content 10 x 280 wide", bar.isVisible() and bar.maximum() >= 10 * 280 + 9 * ml.GAP - 1600, f"max {bar.maximum()}")
view.select("S9")
pause(0.05)
vis = view._scroll.viewport().rect()
cell = view._cells["S9"]
placed = cell.mapTo(view._scroll.viewport(), cell.rect().topLeft())
check("selecting the last phone scrolls it into view", bar.value() > 0 and vis.contains(placed) and placed.x() + cell.width() <= vis.width() + 2, f"value {bar.value()} at {placed}")
view.resize(2200, 900)
pause(0.05)
check("a bigger room (2200 px) still needs the bar (10 x 280 + gaps = 2854 px)", bar.isVisible())
view.resize(3000, 900)
pause(0.05)
check("... 3000 px: all ten fit, no bar, the scroll position is back at the start", not bar.isVisible() and bar.value() == 0)
view.resize(1600, 900)
setting.set_mode("column")
pause(0.05)
check("single column with 10 phones: an up-and-down scroll bar, and no sideways one", view._scroll.verticalScrollBar().isVisible() and not view._scroll.horizontalScrollBar().isVisible())
view.hide()
view.deleteLater()

# the order and the layout are remembered (a new view, the settings read again from the file)
setting.reset()
view, tabs = build(5)
setting.set_mode("grid")
view.swap("S0", "S3")
view.swap("S1", "S4")
order = view.serials()
setting.set_mode("custom")
setting.set_columns(4)
check("the order the user made stays through layout changes", view.serials() == order == ["S3", "S4", "S2", "S0", "S1"], str(view.serials()))
view.hide()
view.deleteLater()
setting.forget()
view2, tabs2 = build(5)
check("a new multi view (the settings read again from the file) comes back with the same layout, the same columns and the same order", setting.mode == "custom" and setting.columns == 4 and view2.serials() == order, f"{setting.mode} {setting.columns} {view2.serials()}")
view2.reset_order()
check("'reset layout to automatic' (the order) still works", view2.serials() == ["S0", "S1", "S2", "S3", "S4"])
view2.hide()
view2.deleteLater()
setting.reset()
check("reset: automatic and the default number of columns", setting.mode == "auto" and setting.columns == ml.DEFAULT_COLUMNS)
setting.set_mode("nonsense")
setting.set_columns(99)
check("a wrong value is refused (a layout that does not exist, 99 columns)", setting.mode == "auto" and setting.columns == ml.DEFAULT_COLUMNS)

# themes: the view keeps working when the palette changes (the separators and the cells follow)
from PySide6.QtGui import QColor, QPalette
view, tabs = build(3)
setting.set_mode("row")
for dark in (True, False):
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(30, 30, 34) if dark else QColor(240, 240, 244))
    app.setPalette(pal)
    pause(0.08)
    check(f"{'dark' if dark else 'light'} palette: still sound, the separators are drawn in a colour that stands out", state_ok(view, tabs, "row", 2) and view.separators() and mv.separator_colour().lightness() != QColor(pal.color(QPalette.ColorRole.Window)).lightness())
view.hide()
view.deleteLater()
print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
