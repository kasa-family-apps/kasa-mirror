# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The multi view on two real phones (COKLU-EKRAN-GORUNUMU-01):  python tools/multirealtest.py <serial A> <serial B>
Both phones are opened in tabs, moved into the grid, out of it, into a window of their own, and one is closed: the connections must never restart, both
pictures must keep moving, the keyboard and the mouse must reach the phone that was clicked, only the selected phone is heard, and closing one phone must not
touch the other."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()      # the remembered order and window memory go into a throw-away settings folder, never the user's own

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from kasamirror.arms.workspace import multi_view as mv  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

serials = sys.argv[1:3]
rig = Rig()
app, win, brain = rig.app, rig.window, rig.brain
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def device(serial):
    from kasamirror.arms.devices import capability
    facts = capability.probe(serial)
    model = adb.run(["shell", "getprop", "ro.product.model"], serial, timeout=6).stdout.strip() or serial
    return Device(serial, "device", model, model, facts.get("api_level", 0), facts.get("kind", "phone"), facts.get("unsupported", ""), "", facts.get("panels", ()))


devices = [device(s) for s in serials]
tabs = [rig.open(d) for d in devices]
links = [brain._phones[d.serial][0] for d in devices]
frames = {d.serial: 0 for d in devices}
stopped = []
for d, link in zip(devices, links):
    link.frame_ready.connect(lambda s=d.serial: frames.__setitem__(s, frames[s] + 1))
    link.stopped.connect(lambda reason, s=d.serial: stopped.append((s, reason)))
t_end = time.time() + 30
while time.time() < t_end and not all(l.native_size[0] for l in links):
    pause(0.2)
check("both phones are mirrored in their tabs", all(l.native_size[0] for l in links), str([l.native_size for l in links]))
pause(2.0)


def moving(seconds=2.5):
    before = dict(frames)
    pause(seconds)
    return {s: frames[s] - before[s] for s in frames}


m0 = moving()
check("tabs: both pictures move", all(v > 0 for v in m0.values()), str(m0))

# ---- into the grid
win.resize(1500, 900)                                    # a wide room: two phones side by side (a tall room stacks them)
pause(0.5)
win.set_multi(True)
pause(2.0)
multi = win.multi
_g = [multi._cells[s].geometry() for s in serials] if multi is not None else []
check("grid: both phones are in the one window, side by side", multi is not None and multi.count() == 2 and multi.serials() == [d.serial for d in devices]
      and abs(_g[0].y() - _g[1].y()) < 3 and win.tabs.currentWidget() is multi, str(_g) + f" window {win.width()}x{win.height()} multi {multi.width()}x{multi.height()}")
check("grid: the very same tab widgets (nothing re-created) and the connections still run", all(multi.tab_for(d.serial) is t for d, t in zip(devices, tabs)) and all(l.is_running for l in links) and not stopped, str(stopped))
m1 = moving()
check("grid: both live pictures keep moving at the same time", all(v > 0 for v in m1.values()), str(m1))
for d, t, l in zip(devices, tabs, links):
    pw, ph = t.canvas.picture_size()
    nw, nh = l.native_size
    check(f"grid: {d.title}: the picture keeps the phone's own shape", pw > 0 and abs(pw / ph - nw / nh) < 0.03, f"{pw:.0f}x{ph:.0f} vs {nw}x{nh}")
check("grid: the cells are not narrower than a toolbar, the window did not follow a phone's shape", all(multi._cells[s].width() > 200 for s in serials))

# ---- who is selected, who is heard
multi.select(serials[0])
check("grid: only the selected phone is heard", tabs[0].in_front() and not tabs[1].in_front())
sent = {s: [] for s in serials}
for s, l in zip(serials, links):
    real = l.tap_key
    l.tap_key = (lambda code, meta=0, s=s, real=real: (sent[s].append(code), real(code, meta)))
cb = tabs[1].canvas
QTest.mouseClick(cb, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(cb.width() // 2, cb.height() // 2))      # right click = Back
pause(0.6)
check("grid: a click on the second phone selects it and the Back goes to THAT phone only", multi.selected == serials[1] and len(sent[serials[1]]) >= 1 and not sent[serials[0]], str(sent))
check("grid: now the second phone is the one that is heard", tabs[1].in_front() and not tabs[0].in_front())
cur = win.current_phone_tab()
check("the menus and shortcuts act on the selected phone", cur is tabs[1])

# ---- drag and drop (the header; the picture is the phone's own touch surface)
before_order = multi.serials()
multi.swap(serials[1], serials[0], animate=True)
pause(1.0)
check("grid: dragging swaps the two phones' places, both keep running and moving", multi.serials() == before_order[::-1] and all(l.is_running for l in links) and all(v > 0 for v in moving().values()))
touches = {s: 0 for s in serials}
check("grid: the layout drag did not touch the phones (no key or tap was sent)", not sent[serials[0]], str(sent))

# ---- zoom in the grid: the zoom row reaches every phone shown (alone: only that one)
multi.select(serials[0])
win_size = (win.width(), win.height())
tabs[0].fit.fit_window()
pause(0.5)
pics_fit = [t.canvas.picture_size() for t in tabs]
tabs[0].fit.zoom_reset()
pause(0.6)
pics_100 = [t.canvas.picture_size() for t in tabs]
refs = [t.fit.reference() for t in tabs]
check("grid zoom: Sifirla puts BOTH phones at their real size (the window did not change)", all(r is not None and abs(max(p) - max(r[0].width(), r[0].height())) < 3 for r, p in zip(refs, pics_100)) and (win.width(), win.height()) == win_size, f"{pics_100} {[r[0] for r in refs]}")
tabs[0].fit.zoom_in()
pause(0.5)
check("grid zoom: + makes BOTH pictures bigger", all(max(t.canvas.picture_size()) > max(p) + 3 for t, p in zip(tabs, pics_100)), str([t.canvas.picture_size() for t in tabs]))
tabs[0].fit.zoom_out()
tabs[0].fit.zoom_out()
pause(0.5)
check("grid zoom: - makes BOTH smaller", all(max(t.canvas.picture_size()) < max(p) - 3 for t, p in zip(tabs, pics_100)), str([t.canvas.picture_size() for t in tabs]))
tabs[0].fit.zoom_to(200)
pause(0.5)
check("grid zoom: a picture bigger than its cell can be moved", tabs[0].canvas.can_scroll())
tabs[0].fit.zoom_reset()
pause(0.4)
check("grid zoom: reset = 100 % on both", all(abs(t.fit.percent() - 100) < 1.5 for t in tabs), str([t.fit.percent() for t in tabs]))
tabs[1].fit.fit_window()
pause(0.5)
check("grid zoom: Ekrana sigdir fills the cells again on both", [t.canvas.picture_size() for t in tabs] == pics_fit, str([t.canvas.picture_size() for t in tabs]))
# ---- focus and back
multi.focus(serials[0])
pause(1.0)
check("focus: one phone fills the area, the other keeps its connection", multi._cells[serials[0]].geometry() == multi.rect() and all(l.is_running for l in links) and not stopped)
multi.focus(None)
pause(1.0)
check("focus: back to the grid", multi._cells[serials[1]].isVisible() and all(v > 0 for v in moving().values()))

# ---- out of the grid into tabs
win.set_multi(False)
pause(2.0)
check("tabs again: both phones are tabs, the connections never restarted, both move", win.tabs.indexOf(tabs[0]) >= 0 and win.tabs.indexOf(tabs[1]) >= 0 and all(l.is_running for l in links)
      and not stopped and all(v > 0 for v in moving().values()), str(stopped))

# ---- grid -> window of its own -> close one
win.set_multi(True)
pause(1.5)
multi.select(serials[0])
win._detach_current()
pause(2.0)
check("a phone taken out of the grid into a window of its own keeps running; the other stays in the grid", len(win._floating) == 1 and multi.count() == 1 and all(l.is_running for l in links) and all(v > 0 for v in moving().values()))
win._floating[0].close()
pause(1.5)
check("closing that window does not touch the phone left in the grid", multi.count() == 1 and links[1].is_running and moving()[serials[1]] > 0, str(moving()))
check("no connection was lost during the whole run, except the one phone whose window the test closed itself", all(x[0] == serials[0] for x in stopped) and stopped.count(stopped[0]) <= 1 if stopped else True, str(stopped))
check("the phone left in the grid never stopped", not [x for x in stopped if x[0] == serials[1]])

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
