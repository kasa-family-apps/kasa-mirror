# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Long texts in the status line, the status bar and the screenshot hint must not be cut silently (DURUM-CUBUGU-METIN-01).
Run: python tools/statustest.py [serial]  (a real device tab is used when a serial is given; otherwise the picker/status bar parts only)
Checked in all 15 languages at the narrow phone-window width: the status line shows the text or a shortened text AND carries the whole text in
its balloon; the status bar does the same; the screenshot hint wraps (no ellipsis) and still leaves room for the picture."""
import sys
import tempfile
import time
from pathlib import Path

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QFontMetrics, QImage  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.capture.overlay import SnipOverlay  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.ports import tr  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win, lang = rig.app, rig.window, rig.brain.language


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


win.resize(398, 700)
pause(0.3)
bad_bar, bad_hint, bad_flash = [], [], []
shown = {}
for code in catalog.CODES:
    lang.choose(code)
    pause(0.05)
    # ---- main window status bar: the adb problem text
    msg = tr("err.adb_missing")
    win.show_message(msg)
    pause(0.15)
    bar = win._message
    fm = QFontMetrics(bar.font())
    text = bar.text()
    whole = msg
    ok = bar.toolTip() == whole and (text == whole or "…" in text) and fm.horizontalAdvance(text) <= bar.contentsRect().width() + 1
    if not ok:
        bad_bar.append((code, text[:30], bar.width(), fm.horizontalAdvance(text)))
    # ---- screenshot hint: wraps, never an ellipsis, the picture area stays usable
    anchor = QWidget(win)
    anchor.resize(398 - 12, 520)
    anchor.show()
    ov = SnipOverlay(QImage(1440, 3088, QImage.Format.Format_RGB32), anchor)
    ov.start()
    pause(0.05)
    h = ov._hint_height()
    needed = QFontMetrics(ov.font()).boundingRect(QRect(0, 0, ov.width() - 16, 10000), int(Qt.TextFlag.TextWordWrap), tr("capture.hint"))
    if not (h >= needed.height() and ov._target.height() > 300 and "…" not in tr("capture.hint")):
        bad_hint.append((code, h, needed.height(), ov._target.height()))
    shown[code] = h
    ov.close()
    anchor.deleteLater()
check("status bar text: whole text in the balloon, shortened with an ellipsis only when it does not fit (15 languages, 398 px)", not bad_bar, str(bad_bar[:3]))
check("screenshot hint wraps instead of being cut and the picture keeps its room (15 languages, 398 px)", not bad_hint, str(bad_hint[:3]))
print("      hint strip heights (px):", shown)

# ---- the phone tab's status line (needs a real device tab)
if len(sys.argv) > 1:
    from kasamirror.host import adb
    dev = next(d for d in adb.list_devices() if d.serial == sys.argv[1])
    tab = rig.open(dev)
    win.resize(398, 900)
    pause(3)
    for code in catalog.CODES:
        lang.choose(code)
        pause(0.05)
        flash = tr("capture.copied", w=1011, h=372) + tr("capture.saved", name="Galaxy_S22_Ultra_20261122_190000.png")
        tab.flash(flash)
        pause(0.12)
        st = tab.status
        fm = QFontMetrics(st.font())
        text = st.text()
        ok = st.toolTip() == flash and (text == flash or "…" in text) and fm.horizontalAdvance(text) <= st.contentsRect().width() + 1
        if not ok:
            bad_flash.append((code, text[:30], st.width(), fm.horizontalAdvance(text)))
    check("status line after a screenshot: whole text in the balloon, shortened with an ellipsis only when it does not fit (15 languages, 398 px)", not bad_flash, str(bad_flash[:3]))
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
