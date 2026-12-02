# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The app STARTS with a saved theme that differs from the default palette (light saved, Windows dark): no label may keep
the other theme's text colour (white header texts on the light page were invisible). Run: python tools/startuptheme.py"""
import os, sys, tempfile, time
tmp = tempfile.mkdtemp()
os.makedirs(os.path.join(tmp, "KASA Mirror"))
open(os.path.join(tmp, "KASA Mirror", "settings.ini"), "w").write("[appearance]\ntheme=light\n")
os.environ["LOCALAPPDATA"] = tmp
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QLabel
from _rig import Rig
from kasamirror.ports import Device
rig = Rig(); app, win, ws = rig.app, rig.window, rig.brain.workspace
ws.apply_look(app)                     # exactly what the Brain does at start
ws.open_requested.disconnect(rig.brain.open_phone)
ws.set_devices([Device("A", "device", "M", "Galaxy S22 Ultra", 36, "phone")]); win.resize(560, 700); win.show()
t = time.time() + 0.8
while time.time() < t: app.processEvents(); time.sleep(0.01)
print("app window lightness", app.palette().color(QPalette.ColorRole.Window).lightness())
bad = []
for lab in win.picker.findChildren(QLabel):
    if lab.text().strip():
        l = lab.palette().color(QPalette.ColorRole.WindowText).lightness()
        if l > 150:
            bad.append((lab.text()[:24], l))
print("labels with LIGHT text colour on the light page:", bad)
print("OK" if not bad else "FAIL")
sys.exit(1 if bad else 0)
