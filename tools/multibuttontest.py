# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The "Çoklu görünüm" button of the device list (COKLU-EKRAN-GORUNUMU-01 usage fix):  python tools/multibuttontest.py   (no phone)
  * the two buttons ("Hepsini yansıt", "Çoklu görünüm" with a grid icon) show only with two or more ready phones
  * "Hepsini yansıt" opens every ready phone as a tab; "Çoklu görünüm" opens every ready phone straight into the grid (nothing mirrored first); the menu
    entry does the same; a phone that is already mirrored is not opened again
  * no phone at all: the grid shows a short note
  * the buttons never get cut off: 15 languages x three window widths"""
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import os

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from _rig import Rig  # noqa: E402

from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.ports import Device, tr  # noqa: E402

rig = Rig()
app, win = rig.app, rig.window
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.1):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


asked = []
win.open_requested.disconnect()                       # the test only listens: no phone is really opened
win.open_requested.connect(lambda d: asked.append(d.serial))
picker = win.picker


def devs(n):
    return [Device(f"T{i}", "device", f"M{i}", f"Phone {i}", 36, "phone") for i in range(n)]


def show(n, w=640):
    win.resize(w, 760)
    win.set_devices(devs(n))
    pause(0.15)


for n in (0, 1):
    show(n)
    check(f"{n} ready phone(s): neither button is shown", not picker.open_all.isVisibleTo(picker) and not picker.open_multi.isVisibleTo(picker))
show(2)
check("2 ready phones: both buttons are shown", picker.open_all.isVisibleTo(picker) and picker.open_multi.isVisibleTo(picker))
check("the second button says Çoklu görünüm, has the grid icon, and a balloon", picker.open_multi.text() == "Çoklu görünüm" and not picker.open_multi.icon().isNull() and picker.open_multi.toolTip() != "picker.multi_tip" and picker.open_multi.toolTip())
check("both buttons have the same height and the same look", picker.open_all.height() == picker.open_multi.height() and picker.open_all.objectName() == picker.open_multi.objectName() == "secondary")

# Hepsini yansit
asked.clear()
picker.open_all.click()
pause(0.2)
check("Hepsini yansıt: every ready phone is asked for, the multi view stays off", sorted(asked) == ["T0", "T1"] and not win._multi_on)

# Çoklu görünüm
asked.clear()
picker.open_multi.click()
pause(0.3)
check("Çoklu görünüm: the multi view is on, every ready phone is asked for, with nothing mirrored first", win._multi_on and sorted(asked) == ["T0", "T1"] and win.tabs.currentWidget() is win.multi, str(asked))

# a phone that is already mirrored is not opened again
win.set_multi(False)
picker.mark_open("T0", True)
show(3)
asked.clear()
picker.open_multi.click()
pause(0.3)
check("an already mirrored phone is not opened again (its connection is not touched)", sorted(asked) == ["T1", "T2"], str(asked))
win.set_multi(False)
picker.mark_open("T0", False)

# the menu entry
asked.clear()
show(2)
win._menus._globals["multi.toggle"].trigger()
pause(0.3)
check("Görünüm > Çoklu görünüm: switched on, it also mirrors the ready phones straight into the grid", win._multi_on and sorted(asked) == ["T0", "T1"], str(asked))
win._menus._globals["multi.toggle"].trigger()
pause(0.2)
check("switching it off again is the plain way back (nothing is asked for)", not win._multi_on and len(asked) == 2)

# nothing connected
asked.clear()
show(0)
win._menus._globals["multi.toggle"].trigger()
pause(0.3)
note = win.multi._note
check("no phone at all: the grid shows a short note, nothing is asked for", win._multi_on and note.isVisibleTo(win.multi) and note.state.text() == tr("multi.state_none") and not asked, note.state.text())
win.set_multi(False)

# fit: 15 languages x 3 widths
bad = []
tr_code = "tr"
for code in catalog.CODES:
    rig.brain.language.choose(code)
    for width in (299, 420, 640):
        show(2, width)
        pause(0.1)
        b = picker.buttons
        top = b.mapTo(picker, b.rect().topLeft())
        inside = top.x() >= 0 and top.x() + b.width() <= picker.width() + 1
        fits = all(btn.width() >= btn.sizeHint().width() - 2 or picker.open_all.parentWidget().layout().direction() == picker._buttons_layout.Direction.TopToBottom for btn in (picker.open_all, picker.open_multi))
        title_ok = picker.title.isVisible()
        if not (inside and fits and title_ok):
            bad.append((code, width, inside, fits))
check("the buttons stay inside the window and are not cut off: 15 languages x widths 299 / 420 / 640", not bad, str(bad[:6]))
rig.brain.language.choose("tr")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
