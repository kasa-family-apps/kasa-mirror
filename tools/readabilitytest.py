# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""OKUNABILIRLIK-01 narrow check: long texts must not be cut and controls must grow with the text size.
  python tools/readabilitytest.py --text 150 --screen 1.25 [--shots DIR]   one combination
  python tools/readabilitytest.py --matrix [--shots DIR]                   the combinations below, one process each

Windows' Text size is SIMULATED by replacing host.windows.text_scale_percent (the application reads it at start); the screen
scale is SIMULATED with QT_SCALE_FACTOR. Neither is the real Windows setting: real Settings > Display scale / Accessibility >
Text size must still be tried by hand. Checked per language (de, pl, ru, ar, ja) and per card: the state pill and the note
show all their text (wrapped, not elided), the card is tall enough for them, the button fits its label, the toolbar icon size
and the buttons follow the text size."""
import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MATRIX = [(100, 1.0), (125, 1.0), (150, 1.0), (200, 1.0), (100, 1.25), (100, 1.5), (100, 2.0), (150, 1.5)]

ap = argparse.ArgumentParser()
ap.add_argument("--text", type=int, default=100)
ap.add_argument("--screen", type=float, default=1.0)
ap.add_argument("--shots", default="")
ap.add_argument("--matrix", action="store_true")
args = ap.parse_args()

if args.matrix:
    bad = 0
    for text, screen in MATRIX:
        cmd = [sys.executable, str(Path(__file__)), "--text", str(text), "--screen", str(screen)] + (["--shots", args.shots] if args.shots else [])
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        lines = [l for l in out.stdout.splitlines() if l.startswith(("OK", "FAIL", "SUMMARY"))]
        fails = [l for l in lines if l.startswith("FAIL")]
        print(f"text {text}% / screen {screen}: " + ("PASS" if out.returncode == 0 and not fails else "FAIL"))
        for l in fails:
            print("   ", l)
        if out.returncode != 0 and not fails:
            print(out.stdout[-600:], out.stderr[-600:])
        bad += out.returncode != 0
    print("ALL OK (simulated combinations)" if not bad else f"{bad} combination(s) FAILED")
    sys.exit(1 if bad else 0)

if args.screen != 1.0:
    os.environ["QT_SCALE_FACTOR"] = str(args.screen)
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
from kasamirror.host import windows  # noqa: E402
windows.text_scale_percent = lambda: args.text
from PySide6.QtGui import QFontMetrics  # noqa: E402
from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import scale  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + f"[text {args.text}% screen {args.screen}] " + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig("en")
app, win, ws = rig.app, rig.window, rig.brain.workspace
ws.apply_look(app)                      # what Brain.run does: sets the Fusion style, which resets Windows' per-class fonts (found on the real installed app)
base = 9.0 * args.text / 100
check("application font follows the text size (Segoe UI family untouched)", abs(app.font().pointSizeF() - base) < 0.51 and app.font().family() == "Segoe UI",
      f"{app.font().family()} {app.font().pointSizeF()} pt, wanted {base}")
check("menu bar, status bar and tool tips follow the text size too (Windows gives them their own fonts)", abs(win.menuBar().font().pointSizeF() - base * 11 / 9) < 0.51 and abs(win.statusBar().font().pointSizeF() - base) < 0.51 and abs(app.font('QTipLabel').pointSizeF() - base) < 0.51,
      f"{win.menuBar().font().pointSizeF()} {win.statusBar().font().pointSizeF()} {app.font('QTipLabel').pointSizeF()}")
btn_fonts = [b.font().pointSizeF() for b in win.picker.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton)]
check("push buttons (state button, Open all) follow the text size: Windows keeps a font of its own for them", btn_fonts and all(abs(f - base) < 0.51 for f in btn_fonts) and abs(app.font("QPushButton").pointSizeF() - base) < 0.51, str(btn_fonts))
check("ui_scale follows the text size", abs(scale.ui_scale() - max(1.0, args.text / 100)) < 0.06, f"{scale.ui_scale():.2f}")
DEVICES = [Device("S1", "device", "SM-X916B", "Samsung Galaxy Tab S9 Ultra with a very long name for the test", 36, "tablet"),
           Device("S2", "device", "OLD-1", "Old phone", 28, "phone", "dev.too_old"),
           Device("S3", "unauthorized", "", "", 0, ""),
           Device("S4", "device", "X", "Future", 40, "phone")]


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def fits(label, bold=False):
    """All of a wrapped label's text is visible: its height is enough for the width it has, and no word is wider than it."""
    fm = QFontMetrics(label.font())
    text = label.text()
    pieces = [] if any(ord(c) >= 0x3000 for c in text) else text.split()      # Japanese/Korean/Chinese may break between any two characters
    wide = max((fm.horizontalAdvance(w) for w in pieces), default=0) * (1.12 if bold else 1.0)
    return label.heightForWidth(label.width()) <= label.height() + 1 and wide <= label.width() + 1


ws.set_devices(DEVICES)
for lang in ("de", "pl", "ru", "ar", "ja"):
    rig.brain.language.choose(lang)
    for width in (scale.px(470), scale.px(600)):
        win.resize(width, 900)
        win.picker.set_devices(DEVICES)
        pause(0.3)
        problems = []
        for serial, card in win.picker._cards.items():
            item = next(win.picker.list.item(i) for i in range(win.picker.list.count()) if win.picker.list.item(i).data(0x0100) == serial)
            need = card.layout().heightForWidth(card.width())
            if not fits(card.status, True):
                problems.append((serial, "pill cut", card.status.text(), card.status.width(), card.status.height()))
            if card.note.isVisibleTo(card) and not fits(card.note):
                problems.append((serial, "note cut", card.note.text()[:30]))
            if card.height() + 1 < need or item.sizeHint().height() < need:
                problems.append((serial, "card too short", card.height(), item.sizeHint().height(), need))
            fm = QFontMetrics(card.button.font())
            if fm.horizontalAdvance(card.button.text()) + 20 > card.button.width():
                problems.append((serial, "button label cut", card.button.text()))
            if card.button.minimumHeight() < fm.height() + 12:
                problems.append((serial, "button too low", card.button.minimumHeight()))
        check(f"{lang} at width {width}: pill, note, card height and button fit", not problems, str(problems[:3]))
        if args.shots and width == scale.px(470):
            win.grab().save(str(Path(args.shots) / f"read_{lang}_t{args.text}_s{args.screen}.png"))

# the most important message: a long unauthorized/too-old reason is fully shown in a narrow card, German and Russian
rig.brain.language.choose("de")
win.resize(scale.px(470), 900)
win.picker.set_devices(DEVICES)
pause(0.3)
auth = win.picker._cards["S3"]
check("USB permission request (German) is shown completely", auth.status.text() == "USB-Debugging am Gerät bestätigen" and fits(auth.status, True), f"{auth.status.width()}x{auth.status.height()}")
check("heading, card title and pill sizes follow the text size", abs(win.picker.title.font().pointSizeF() - app.font().pointSizeF() * 20 / 12) < 0.6
      and abs(win.picker.title.font().pointSizeF() - win.picker._cards["S1"].name.font().pointSizeF() * 20 / 15) < 0.6)
check("toolbar icon size follows the text size", scale.px(20) == round(20 * scale.ui_scale()))
from kasamirror.arms.viewer import canvas as canvas_module  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
check("connection-lost message wraps (never cut at the edges)", bool(canvas_module.MESSAGE_FLAGS & Qt.TextFlag.TextWordWrap))
print(f"SUMMARY text {args.text} screen {args.screen}: {len(fails)} failed")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
