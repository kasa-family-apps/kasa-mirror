# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The PC's mouse and keyboard always control the phone whose tab is in front, and only that one (MENU-DUZENI-01: the Kontrol switch is gone).
python tools/inputtest.py <serial A> <serial B>      (two connected devices, for example the S22 and the emulator)
What each phone's link is asked to do is counted at the link (touch, scroll, keys, text), so the check does not depend on how fast a phone is:
  left click / drag, wheel, typed text, Ctrl+V paste, Esc and right click (Back), middle click (Home) reach the phone in front and no other."""
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if REAL_ADB:
    os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.host import adb, android_keys as ak  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win = rig.app, rig.window
win.resize(500, 900)
win.show()


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


devs = {d.serial: d for d in adb.list_devices() if d.serial in sys.argv[1:3]}
serials = sys.argv[1:3]
import threading  # noqa: E402
from _load import keep_moving  # noqa: E402

stop_moving = threading.Event()
tabs = {s: rig.open(devs[s]) for s in serials}
for s in serials:
    keep_moving(s, stop_moving)                          # the emulator's software encoder sends nothing for a screen that does not change
deadline = time.time() + 60
while time.time() < deadline and not all(t.canvas.native_size()[0] > 0 for t in tabs.values()):      # a slow phone (the emulator) needs longer for its first picture
    pause(0.5)
pause(1)
counts = {s: Counter() for s in serials}
for s in serials:
    link = tabs[s].link
    for name in ("send_touch", "send_scroll", "send_text", "tap_key"):
        real = getattr(link, name)

        def wrap(*a, _n=name, _s=s, _real=real, **k):
            counts[_s][_n] += 1
            if _n == "tap_key":
                counts[_s][f"key{a[0]}"] += 1
            return None                       # nothing is sent: only the routing is checked
        setattr(link, name, wrap)
    check(f"{s}: the picture is there (so clicks map to the phone)", tabs[s].canvas.native_size()[0] > 0, str(tabs[s].canvas.native_size()))
    check(f"{s}: the canvas has no control switch", not hasattr(tabs[s].canvas, "control_enabled"))

QGuiApplication.clipboard().setText("kasa")
for first, second in ((serials[0], serials[1]), (serials[1], serials[0])):
    win.tabs.setCurrentWidget(tabs[first])
    pause(0.6)
    for c in counts.values():
        c.clear()
    cv = tabs[first].canvas
    cv.setFocus()
    mid = QPoint(cv.width() // 2, cv.height() // 3)
    QTest.mouseClick(cv, Qt.MouseButton.LeftButton, pos=mid)
    QTest.mousePress(cv, Qt.MouseButton.LeftButton, pos=mid)
    QTest.mouseMove(cv, QPoint(mid.x(), mid.y() + 60))
    QTest.mouseRelease(cv, Qt.MouseButton.LeftButton, pos=QPoint(mid.x(), mid.y() + 60))
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QWheelEvent
    app.sendEvent(cv, QWheelEvent(QPointF(mid), QPointF(cv.mapToGlobal(mid)), QPoint(0, 0), QPoint(0, -120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    QTest.keyClicks(cv, "ab")
    QTest.keyClick(cv, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    QTest.keyClick(cv, Qt.Key.Key_Escape)
    QTest.mouseClick(cv, Qt.MouseButton.RightButton, pos=mid)
    QTest.mouseClick(cv, Qt.MouseButton.MiddleButton, pos=mid)
    pause(0.4)
    got, other = counts[first], counts[second]
    check(f"{first}: touch (click and drag), wheel, typing, paste, Esc/right click = Back, middle click = Home all arrive",
          got["send_touch"] >= 5 and got["send_scroll"] >= 1 and got["send_text"] >= 3 and got[f"key{ak.KEYCODE_BACK}"] >= 2 and got[f"key{ak.KEYCODE_HOME}"] >= 1, str(dict(got)))
    check(f"{second}: receives nothing of it", sum(other.values()) == 0, str(dict(other)))

print("\nALL OK" if not fails else f"\nFAILED: {fails}")
stop_moving.set()
rig.brain.shutdown()
sys.exit(1 if fails else 0)
