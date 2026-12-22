# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The screenshot and the video of all phones, and the balloon (no phone):  python tools/nophone.py grouptest
Stand-in phone pictures of three different shapes: one picture with all three in their own shapes and nothing else, and one playable MP4 written by Windows' own encoder."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QPushButton

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()
from kasamirror.arms.language import LanguageArm
from kasamirror.arms.recorder.group import GroupRecorder
from kasamirror.arms.balloons import bubble as balloon
from kasamirror.host import picture_row, save_places
from kasamirror.ports import icons

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.004)


def picture(w, h, color):
    image = QImage(w, h, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    return image


LanguageArm(None)
shots = [picture(1440, 3088, "#c03030"), picture(1080, 2340, "#30c030"), picture(1080, 2400, "#3030c0")]
one = picture_row.row(shots)
size, places = picture_row.cells([(i.width(), i.height()) for i in shots], 3088)
check("one picture of all three, as high as the tallest, sides even", one.height() == 3088 + 2 * picture_row.GAP + (3088 % 2) and one.width() == size.width() and one.width() % 2 == 0, f"{one.width()}x{one.height()}")
check("every phone keeps its own shape", all(abs(r.width() / r.height() - s.width() / s.height()) < 0.002 for r, s in zip(places, shots)), str([r.getRect() for r in places]))
check("each in its own place, with only a dark gap between", [one.pixelColor(r.center()).name() for r in places] == ["#c03030", "#30c030", "#3030c0"] and one.pixelColor(places[0].right() + 4, 500).name() == picture_row.GROUND.name())

folder = Path(tempfile.mkdtemp())
save_places.choose(save_places.VIDEOS, folder)
rec = GroupRecorder()
said = []
rec.message.connect(said.append)
sources = [lambda h, w=w, c=c: picture(w, h, c) for w, c in ((500, "#c03030"), (498, "#30c030"), (486, "#3030c0"))]
check("the video of all phones starts", rec.start(sources) and rec.recording)
pause(1.6)
rec.stop()
rec.close()
pause(0.5)
files = list(folder.glob("*.mp4"))
data = files[0].read_bytes() if files else b""
check("one MP4 file with H.264 video and its index", len(files) == 1 and b"ftyp" in data[:16] and b"moov" in data and b"avc1" in data, f"{len(data)} bytes, {said}")
check("and it says where it was saved", any(files and files[0].name in m for m in said), str(said))

# ---- the balloon: only for what has no words, wrapped, inside the screen
key = icons.key_button("refresh", focusable=True)
words = QPushButton("Refresh")
check("a symbol key gets a balloon, a button that says its name does not", balloon.wanted(key) and not balloon.wanted(words))
b = balloon.Balloon()
free = QRect(0, 0, 800, 600)
b.show_for("A much longer explanation that certainly does not fit on one single line of a small balloon at all", QRect(780, 4, 30, 30), free)
pause(0.1)
g = b.geometry()
check("a long text wraps and the balloon stays inside the screen (under the control when there is no room above)", free.contains(g) and g.width() <= 290 and g.height() > 50 and b.below, str(g.getRect()))
b.hide()

print("\nfailed:", fails if fails else "none")
sys.exit(1 if fails else 0)
