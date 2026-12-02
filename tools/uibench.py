# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Frame rate and lag of the real pipeline (decode + scale) while the phone screen moves."""
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

serial = sys.argv[1]
app = QCoreApplication([])


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


def motion(stop):
    adb.run(["shell", "am", "start", "-a", "android.settings.SETTINGS"], serial)
    time.sleep(1.0)
    down = True
    while not stop.is_set():
        y1, y2 = (1700, 500) if down else (500, 1700)
        subprocess.run([adb.adb_path(), "-s", serial, "shell", "input", "swipe", "540", str(y1), "540", str(y2), "600"],
                       capture_output=True)
        down = not down


for label, target in (("424x893  (Lanczos)", (424, 893, 0)), ("800x1730 (Bicubic)", (800, 1730, 0)),
                      ("native, no scaling", (0, 0, 0)), ("rotated 90, 893x424", (424, 893, 90))):
    session = PhoneLink(serial, max_fps=60)
    stats = []
    session.stats.connect(lambda fps, lag: stats.append((fps, lag)))
    session.set_target(*target)
    session.start()
    stop = threading.Event()
    threading.Thread(target=motion, args=(stop,), daemon=True).start()
    pause(8.0)
    stop.set()
    session.stop()
    pause(0.5)
    body = stats[2:] or stats                # skip warm-up
    fps = sum(s[0] for s in body) / len(body)
    lag = sum(s[1] for s in body) / len(body)
    print(f"{label:<22} shown {fps:5.1f} fps   lag {lag:6.1f} ms   ({len(body)} s sampled)")
adb.run(["shell", "input", "keyevent", "KEYCODE_HOME"], serial)

