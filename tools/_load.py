# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeps a device's screen moving (scrolls Settings up and down) so frame-rate tests measure real motion."""
import threading
import time

from kasamirror.host import adb


def keep_moving(serial, stop: threading.Event):
    adb.run(["shell", "am", "start", "-a", "android.settings.SETTINGS"], serial)
    time.sleep(1.5)
    def loop():
        down = True
        while not stop.is_set():
            a, b = (1800, 900) if down else (900, 1800)
            adb.run(["shell", "input", "swipe", "700", str(a), "700", str(b), "900"], serial, timeout=10)
            down = not down
    threading.Thread(target=loop, daemon=True).start()
