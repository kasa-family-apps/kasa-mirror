# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Two real phones at once: tabs, a window of its own, and that their sessions never mix (GORUNUM-PENCERE-SIMGE-USB-01):
python tools/twophonetest.py <serial A> <serial B>
In the real program's own code path with its settings in a temporary folder. Nothing is sent to either phone: the touch and key calls are
replaced by recorders, so what the click and the key would have done is read from the recorders (each phone has its own).
  1. both phones show their own picture (their own shape and size), in their own tabs
  2. a click or a key in one tab reaches only that phone
  3. one phone moved to a window of its own: its picture lives there, the other tab keeps running, clicks still reach only their own phone
  4. closing that window ends only that phone's session; the other keeps its picture; the phone can be opened again
  5. both phones in windows of their own at the same time"""
import dataclasses
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if REAL_ADB:
    os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.devices import capability  # noqa: E402
from kasamirror.host import adb  # noqa: E402

sa, sb = sys.argv[1], sys.argv[2]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win = rig.app, rig.window
rig.brain.workspace.apply_look(app)


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def wait_picture(tab, secs=40):
    end = time.time() + secs
    while time.time() < end and not tab.canvas.native_size()[0]:
        pause(0.3)
    pause(1.0)


devs = {d.serial: d for d in adb.list_devices()}
da = dataclasses.replace(devs[sa], **capability.probe(sa))
db = dataclasses.replace(devs[sb], **capability.probe(sb))
win.set_devices([da, db])
tabA = rig.open(da)
wait_picture(tabA)
tabB = rig.open(db)
wait_picture(tabB)
na, nb = tabA.canvas.native_size(), tabB.canvas.native_size()
print(f"      A {da.title} {na}   B {db.title} {nb}")
check("both phones have a picture of their own shape", na[0] > 0 and nb[0] > 0 and na != nb, f"{na} / {nb}")
check("two separate sessions (own link, own serial)", tabA.link is not tabB.link and tabA.link.serial == sa and tabB.link.serial == sb)
check("each tab is for its own phone", win.tab_for(sa) is tabA and win.tab_for(sb) is tabB)

sent = {sa: [], sb: []}
for tab in (tabA, tabB):
    s = tab.link.serial
    tab.link.send_touch = lambda *a, s=s: sent[s].append(("touch",) + a)
    tab.link.tap_key = lambda code, meta=0, s=s: sent[s].append(("key", code))
    tab.link.send_text = lambda text, s=s: sent[s].append(("text", len(text)))


def counted(tab):
    n = [0]
    tab.link.frame_ready.connect(lambda: n.__setitem__(0, n[0] + 1))
    return n


fa, fb = counted(tabA), counted(tabB)


def clicks(tab):
    QTest.mouseClick(tab.canvas, Qt.MouseButton.LeftButton, pos=tab.canvas.rect().center())
    pause(0.3)


win.tabs.setCurrentWidget(tabA)
pause(0.8)
sent[sa].clear(); sent[sb].clear()
clicks(tabA)
check("a click in A's tab reaches A only", len(sent[sa]) == 2 and not sent[sb], f"A {sent[sa]} B {sent[sb]}")
win.tabs.setCurrentWidget(tabB)
pause(0.8)
sent[sa].clear(); sent[sb].clear()
clicks(tabB)
QTest.keyClick(tabB.canvas, Qt.Key.Key_Escape)
check("a click and Esc in B's tab reach B only", len(sent[sb]) == 3 and not sent[sa], f"A {sent[sa]} B {sent[sb]}")

# --- A moves to a window of its own
win.tabs.setCurrentWidget(tabA)
pause(0.5)
win._detach_current()
pause(2.0)
fwA = win._floating[0]
check("A is in a window of its own and shows its picture", tabA.window() is fwA and tabA.isVisible() and tabA.canvas.isVisible() and tabA.canvas._frame is not None)
check("A's picture in its window has exactly the phone's shape (aspect lock on by default)", abs(tabA.canvas.width() / tabA.canvas.height() - na[0] / na[1]) < 0.004,
      f"{tabA.canvas.width()}x{tabA.canvas.height()}")
check("B stays a tab of the main window", tabB.window() is win and win.has_phone(sb))
a0, b0 = fa[0], fb[0]
pause(2.5)
check("both pictures keep moving (A in its window, B in its tab)", fa[0] > a0 and fb[0] > b0, f"A +{fa[0] - a0}, B +{fb[0] - b0} frames in 2.5 s")
check("each picture still has its own phone's shape", tabA.canvas.native_size() == na and tabB.canvas.native_size() == nb)
sent[sa].clear(); sent[sb].clear()
clicks(tabA)
check("a click in A's window reaches A only", len(sent[sa]) == 2 and not sent[sb], f"A {sent[sa]} B {sent[sb]}")
sent[sa].clear(); sent[sb].clear()
win.tabs.setCurrentWidget(tabB)
clicks(tabB)
check("a click in B's tab reaches B only", len(sent[sb]) == 2 and not sent[sa], f"A {sent[sa]} B {sent[sb]}")

# --- closing A's window ends only A
closed = []
rig.brain.workspace.phone_closed.connect(lambda s: closed.append(s))
fwA.close()
pause(1.5)
check("closing A's window ends A's session only", closed.count(sa) == 1 and sb not in closed and not win.has_phone(sa) and win.has_phone(sb), f"closed {closed}")
b0 = fb[0]
pause(2.0)
check("B keeps running after that", fb[0] > b0 and tabB.link.is_running, f"+{fb[0] - b0} frames")
tabA2 = rig.open(da)
wait_picture(tabA2)
same_shape = abs(tabA2.canvas.native_size()[0] / tabA2.canvas.native_size()[1] - na[0] / na[1]) < 0.01          # (the size itself follows the resolution choice, which Otomatik may lower under load: the shape stays)
check("A can be opened again, a new session, and B is still its own", tabA2.link is not tabA.link and same_shape and win.tab_for(sb) is tabB)

# --- both in windows of their own
win.tabs.setCurrentWidget(tabA2)
win._detach_current()
pause(1.5)
win.tabs.setCurrentWidget(tabB)
win._detach_current()
pause(2.0)
check("both phones in windows of their own, two different windows", len(win._floating) == 2 and win._floating[0] is not win._floating[1]
      and tabA2.window() is not tabB.window())
for fw in win._floating:
    check(f"window of {fw.tab.device.title}: shows its picture", fw.isVisible() and fw.tab.canvas.isVisible() and fw.tab.canvas._frame is not None)
tabA2.link.send_touch = lambda *a: sent[sa].append(("touch",) + a)
sent[sa].clear(); sent[sb].clear()
clicks(tabA2)
clicks(tabB)
check("clicks in the two windows reach their own phones", len(sent[sa]) == 2 and len(sent[sb]) == 2, f"A {sent[sa]} B {sent[sb]}")
for fw in list(win._floating):
    fw.close()
pause(1.0)
check("everything closed cleanly", not win.has_phone(sa) and not win.has_phone(sb))

print("\nALL OK" if not fails else f"\nFAILED: {fails}")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
