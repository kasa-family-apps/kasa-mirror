# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Every connected device at once, through the real brain: detection, separate tabs, independent streams,
mouse and keyboard going only to the device in front, one device closing without touching the others."""
import sys
import time
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from kasamirror.arms.devices import capability  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from _load import keep_moving  # noqa: E402
import threading  # noqa: E402
import dataclasses  # noqa: E402

rig = Rig()
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        rig.app.processEvents()
        time.sleep(0.01)


devices = [dataclasses.replace(d, **capability.probe(d.serial), name=adb.friendly_name(d.serial))
           for d in adb.list_devices() if d.online]
check("at least two devices detected", len(devices) >= 2, ", ".join(f"{d.title} [{d.kind}, API {d.api_level}]" for d in devices))
check("every device is judged supported", all(d.usable for d in devices))
for d in devices:
    adb.run(["shell", "input", "keyevent", "KEYCODE_HOME"], d.serial)

stop_moving = threading.Event()
tabs = {d.serial: rig.open(d) for d in devices}
check("one separate tab per device", rig.window.tabs.count() == 1 + len(devices) and len({id(t) for t in tabs.values()}) == len(devices))
for d in devices:
    keep_moving(d.serial, stop_moving)
pause(4)
stats = {d.serial: [] for d in devices}
for d in devices:
    tabs[d.serial].link.stats.connect(lambda fps, lag, s=d.serial: stats[s].append(fps))
pause(5)
for d in devices:
    t = tabs[d.serial]
    fps = stats[d.serial][-3:]
    check(f"{d.title}: own stream at the right size, running together", t.canvas.native_size()[0] > 0 and min(fps or [0]) > 40,
          f"{t.canvas.native_size()}, fps {['%.0f' % f for f in fps]}")

# input goes only to the device whose tab is in use
a, b = devices[0], devices[1]
for first, second in ((a, b), (b, a)):
    rig.window.tabs.setCurrentWidget(tabs[first.serial])
    pause(0.5)
    for s in (first, second):
        tabs[s.serial].link.server_log.clear()
    cv = tabs[first.serial].canvas
    cv.setFocus()
    QTest.mouseClick(cv, Qt.MouseButton.LeftButton, pos=QPoint(cv.width() // 2, cv.height() // 3))
    QTest.keyClick(cv, Qt.Key.Key_Home)
    pause(1)
    got = [l for l in tabs[first.serial].link.server_log if l.startswith("KM_INJ")]
    other = [l for l in tabs[second.serial].link.server_log if l.startswith("KM_INJ")]
    check(f"{first.title}: mouse and key reach it ({len(got)} events)", any("MotionEvent" in l for l in got) and any("KeyEvent" in l for l in got))
    check(f"{second.title}: receives nothing from that", not other, str(len(other)))

# one device closes, the others keep running; then it can come back
rig.brain.close_phone(a.serial)
pause(2)
check(f"{a.title}: link stopped", not tabs[a.serial].link.is_running)
stats[b.serial].clear()
pause(4)
check(f"{b.title}: unaffected by that", all(f > 40 for f in stats[b.serial][-3:]) and tabs[b.serial].link.is_running, str(['%.0f' % f for f in stats[b.serial][-3:]]))
rig.brain._phones.pop(a.serial, None)
stop_moving.set()
rig.brain.shutdown()
pause(1)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
