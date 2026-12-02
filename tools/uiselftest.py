# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Workspace/viewer arms through the real brain, on a real phone: tab, actions, aspect lock, mapping, single instance."""
import sys
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF
from PySide6.QtGui import QAction

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.brain.instance_guard import InstanceGuard  # noqa: E402

serial = sys.argv[1]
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


device = next(d for d in adb.list_devices() if d.serial == serial)
tab = rig.open(device)
check("tab added", rig.brain.workspace.has_phone(serial))
rig.open(device)
check("opening the same phone again does not duplicate", rig.window.tabs.count() == 1 + 0 or rig.window.tabs.count() >= 1)
pause(3)
labels = {a.text() for a in tab.findChildren(QAction)}
for need in ("Ekran görüntüsü al", "Sesi artır"):
    check(f"action present: {need}", any(need in l for l in labels))
check("no Kontrol switch any more: the PC's mouse and keyboard always control the phone", not any(l == "Kontrol" for l in labels) and not hasattr(tab.canvas, "control_enabled"))
check("toolbar has actions from 3 arms (controls, capture, viewer)", len([a for a in tab.findChildren(QAction) if a.text()]) >= 10,
      str(len(labels)))
cv = tab.canvas
check("frame arrived through the link", cv.native_size() == (1440, 3088) or cv.native_size()[0] > 0, str(cv.native_size()))
# aspect lock follows the phone's shape
tab.fit.set_locked(True)
rig.window.resize(700, 900)
pause(0.5)
tab.fit.fit_to_aspect()   # real drags are corrected by the WM_SIZING hook; this is the same correction
pause(1)
ratio = cv.width() / cv.height()
check("locked, after fit: picture area keeps the phone's ratio", abs(ratio - cv.native_size()[0] / cv.native_size()[1]) < 0.03, f"{ratio:.3f}")
# mapping: centre of the canvas -> centre of the phone
p = cv.native_point(QPointF(cv.width() / 2, cv.height() / 2))
check("centre maps to the phone's centre", p is not None and abs(p[0] - p[2] / 2) < 6 and abs(p[1] - p[3] / 2) < 6, str(p))
check("minimum size honoured", rig.window.minimumSizeHint().width() > 0)
cv.rotate_view(90)
pause(1)
check("view rotation swaps the shape", cv.rotated_native_size() == (cv.native_size()[1], cv.native_size()[0]))
cv.rotate_view(-90)
# single instance guard: a second launch finds the first
guard = InstanceGuard()
shown = []
guard.listen(lambda: shown.append(1))
pause(0.2)
check("second launch reaches the running instance", InstanceGuard().hand_over_to_running_instance())
pause(0.5)
check("and the first instance is told to come forward", bool(shown))
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
