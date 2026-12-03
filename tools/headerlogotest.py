# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Bağlı Cihazlar header shield (HEADER-LOGO-01): about 15-20 % larger than before (48 px), still crisp in both themes, nothing overflows
at the narrow window width in any of the 15 languages, title/count/button stay beside it.
Run: python tools/headerlogotest.py [screenshot folder]"""
import sys
import time
from pathlib import Path

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QLabel  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402
from kasamirror.arms.workspace.picker import LOGO_SIZE  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

OLD_SIZE = 57             # the shield before MANYETIK-ANA-PENCERE-01 (it was 48 px before HEADER-LOGO-01)
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win, ws, lang = rig.app, rig.window, rig.brain.workspace, rig.brain.language
ws.apply_look(app)
ws.open_requested.disconnect(rig.brain.open_phone)
picker = win.picker


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


grow = LOGO_SIZE / OLD_SIZE - 1
check("the header shield is about 20 % larger than the 57 px it had (only this small logo: the big engraving is another picture)", 0.18 <= grow <= 0.22, f"{LOGO_SIZE} px = +{grow:.1%}")
logo = next(w for w in picker.findChildren(QLabel) if w.pixmap() is not None and not w.pixmap().isNull() and w.pixmap().width() > 20)
# two ready phones: only then the "Hepsini yansıt" and "Çoklu görünüm" buttons are shown (one phone hides them), and the narrow-window check below must measure them
ws.set_devices([Device("AAA1", "device", "SM-S908B", "Galaxy S22 Ultra", 36, "phone"), Device("AAA2", "device", "SM-S908B", "Galaxy S22 Ultra", 36, "phone")])
for mode in (theme.LIGHT, theme.DARK):
    ws.look.choose(mode)
    for width in (398, 330):
        win.resize(width, 700)
        pause(0.3)
        pm = logo.pixmap()
        shown = pm.width() / pm.devicePixelRatio()
        check(f"[{mode} {width}px] shield drawn at {LOGO_SIZE} px, nothing cut", abs(shown - LOGO_SIZE) < 1 and logo.width() >= LOGO_SIZE, f"{shown:.0f}")
        c_logo = logo.mapTo(picker, logo.rect().center()).y()
        t_top, c_bot = picker.title.mapTo(picker, picker.title.rect().topLeft()).y(), picker.count.mapTo(picker, picker.count.rect().bottomLeft()).y()
        c_words = (t_top + c_bot) // 2
        check(f"[{mode} {width}px] the words beside the shield stay centred on it (title block centre {c_words}, shield centre {c_logo})", abs(c_words - c_logo) <= 2)
        if shots and width == 398:
            win.grab().save(str(shots / f"header_{mode}.png"))
bad = []
for code in catalog.CODES:
    lang.choose(code)
    win.resize(398, 700)
    pause(0.1)
    r = picker.rect()
    parts = [logo, picker.title, picker.count, picker.open_all]
    boxes = [p.mapTo(picker, p.rect().topLeft()) for p in parts]
    inside = all(b.x() >= 0 and b.x() + p.width() <= r.width() + 1 for b, p in zip(boxes, parts))
    if not inside or picker.open_all.width() < 20:
        bad.append((code, [(b.x(), p.width()) for b, p in zip(boxes, parts)], r.width()))
check("header parts stay inside the narrow window in 15 languages (398 px)", not bad, str(bad[:2]))
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
