# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Resizes the window like a hand dragging an edge, while a device streams moving content. Looks for crashes."""
import faulthandler, random, sys, threading, time
faulthandler.enable()
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig
from _load import keep_moving
from kasamirror.host import adb

rig = Rig(); stop = threading.Event()
serials = sys.argv[1:]
tabs = {}
for d in adb.list_devices():
    if d.serial in serials:
        tabs[d.serial] = rig.open(d); keep_moving(d.serial, stop)
def pause(s):
    t = time.time() + s
    while time.time() < t: rig.app.processEvents(); time.sleep(0.005)
pause(4)
random.seed(1)
lock = len(sys.argv) > 0
for tab in tabs.values(): tab.fit.set_locked(True)
t_end = time.time() + 45; n = 0
while time.time() < t_end:
    w = random.randint(260, 900); h = random.randint(300, 1000)
    rig.window.resize(w, h); n += 1
    pause(random.choice([0.0, 0.01, 0.03, 0.08]))
    if n % 40 == 0:
        for tab in tabs.values(): tab.canvas.rotate_view(90)
print("survived", n, "resizes"); stop.set(); rig.brain.shutdown()
