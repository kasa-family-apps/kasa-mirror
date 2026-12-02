# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Does a swipe sent through KASA Mirror scroll the phone? Compared against adb's own swipe, by screenshot difference."""
import io
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

serial = sys.argv[1]
app = QCoreApplication([])
session = PhoneLink(serial, max_fps=30)
session.start()


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def shot():
    raw = subprocess.run([adb.adb_path(), "-s", serial, "exec-out", "screencap", "-p"], capture_output=True).stdout
    return np.asarray(Image.open(io.BytesIO(raw)).convert("L").resize((270, 585)), dtype=int)


def sh(*a):
    return adb.run(["shell", *a], serial).stdout


while session.take_frame() is None:
    pause(0.1)
f = session.take_frame()
fw, fh = f.native_w, f.native_h
sh("am", "start", "-a", "android.settings.SETTINGS")
pause(1.5)

for label, dy in (("wheel down (content up)", -3.0), ("wheel up (content down)", 3.0)):
    a = shot()
    for _ in range(4):
        session.send_scroll(fw // 2, fh // 2, fw, fh, 0.0, dy)
        pause(0.12)
    pause(1.0)
    b = shot()
    print(f"{label}: mean change {np.abs(a - b).mean():.1f}")
sh("input", "keyevent", "KEYCODE_HOME")
session.stop()
pause(0.4)
