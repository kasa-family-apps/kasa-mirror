# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Drives the real window: rotate the phone left/right and check that session and window follow."""
import sys
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from _rig import Rig  # noqa: E402

serial = sys.argv[1]
rig = Rig()
app = rig.app
window = rig.window


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def sh(*a):
    return adb.run(["shell", *a], serial).stdout.strip()


saved_auto = sh("settings", "get", "system", "accelerometer_rotation")
saved_user = sh("settings", "get", "system", "user_rotation")
device = next(d for d in adb.list_devices() if d.serial == serial)
view = rig.open(device)
pause(3.0)
sh("am", "start", "-a", "android.settings.SETTINGS")
pause(1.5)


def report(label):
    v = view.canvas
    rw, rh = v.rotated_native_size()
    print(f"{label:<28} session rotation {view.link.rotation}  stream {view.link.native_size}  "
          f"window {window.width()}x{window.height()}  video ratio {v.width() / v.height():.3f} (phone {rw / rh:.3f})")


report("start")
for label, direction in (("rotate left  (+1)", +1), ("rotate left  (+1) again", +1), ("rotate right (-1)", -1),
                         ("rotate right (-1) again", -1)):
    rig.controls(serial).rotation.rotate(direction)
    pause(2.5)
    report(label)

sh("input", "keyevent", "KEYCODE_HOME")
window.close()
pause(0.5)
sh("settings", "put", "system", "accelerometer_rotation", saved_auto)
sh("settings", "put", "system", "user_rotation", saved_user)
print("restored:", sh("settings", "get", "system", "accelerometer_rotation"), sh("settings", "get", "system", "user_rotation"))
