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

a = shot()
sh("input", "swipe", "540", "1750", "540", "700", "350")
pause(1.2)
b = shot()
print(f"adb swipe        : mean change {np.abs(a - b).mean():.1f}")
sh("input", "swipe", "540", "700", "540", "1750", "350")   # back up
pause(1.2)

for steps, gap in ((20, 0.025), (12, 0.04), (40, 0.012)):
    a = shot()
    x = fw // 2
    session.send_touch(0, x, int(fh * 0.75), fw, fh)
    for i in range(1, steps + 1):
        session.send_touch(2, x, int(fh * (0.75 - 0.45 * i / steps)), fw, fh)
        pause(gap)
    session.send_touch(1, x, int(fh * 0.30), fw, fh)
    pause(1.2)
    b = shot()
    print(f"our swipe {steps:>2} steps/{gap * 1000:.0f} ms: mean change {np.abs(a - b).mean():.1f}")
    sh("input", "swipe", "540", "700", "540", "1750", "350")
    pause(1.2)

sh("input", "keyevent", "KEYCODE_HOME")
session.stop()
pause(0.4)
