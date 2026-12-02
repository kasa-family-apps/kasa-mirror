# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
import sys, time, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig
from _load import keep_moving
from kasamirror.host import adb
rig = Rig(); stop = threading.Event()
serials = sys.argv[1:]
devs = [d for d in adb.list_devices() if d.serial in serials]
tabs = {d.serial: rig.open(d) for d in devs}
stats = {s: [] for s in serials}
for s in serials:
    tabs[s].link.stats.connect(lambda f, l, s=s: stats[s].append((f, l)))
    keep_moving(s, stop)
t = time.time() + 12
while time.time() < t:
    rig.app.processEvents(); time.sleep(0.01)
for s in serials:
    print(s, [f"{f:.0f}fps/{l:.0f}ms" for f, l in stats[s][-5:]])
stop.set(); rig.brain.shutdown()
