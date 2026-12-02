# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The notice after a saved video recording (VIDEO-KAYIT-BILDIRIMI-01), without a phone:  python tools/recnoticetest.py
  * a recording that ended well and wrote its file reports it ('saved'); the capture feature shows the screenshot's own clickable notice for it, and a click shows exactly that MP4
  * a failed recording (error, no file, a file that is not there) shows no notice
  * no flash is drawn for a video, the notice is not shown for a file that does not exist
  * all 15 languages have the text, translated, and the notice fits narrow pictures in every one of them
  * the screenshot's own notice is untouched (it still flashes and has its own text)"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-recnotice-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QObject, QRect, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication.instance() or QApplication([])
from kasamirror.arms.capture import CaptureFeature  # noqa: E402
from kasamirror.arms.capture.feedback import Flash, Notice  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from kasamirror.arms.language import LanguageArm, catalog  # noqa: E402
from kasamirror.arms.recorder import RecorderFeature  # noqa: E402
from kasamirror.host import save_places  # noqa: E402
from kasamirror.ports import tr  # noqa: E402

fails = []
_settings = QSettings(str(Path(tempfile.mkdtemp()) / "s.ini"), QSettings.Format.IniFormat)       # a throw-away settings file, Turkish
_settings.setValue("language/code", "tr")
_settings.setValue("language/explicit", True)
language = LanguageArm(_settings)


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


class Link(QObject):
    stopped = Signal(str)


class Anchor(QWidget):
    def __init__(self):
        super().__init__()
        self.resize(300, 520)
        self.show()

    def picture_rect(self):
        return QRect(20, 30, 260, 460)


anchor = Anchor()
capture = CaptureFeature("SER", "Phone", anchor, lambda: 0)
recorder = RecorderFeature(Link(), "Phone", anchor)
asked, announced = [], []
save_places.reveal_file = lambda path: asked.append(Path(path)) or True
recorder.saved.connect(lambda path: (announced.append(path), capture.announce_file(tr("rec.notice"), tr("capture.short_saved"), path)))
folder = Path(tempfile.mkdtemp(prefix="kasa-recvideo-"))
good = folder / "Phone_20261128_031500.mp4"
good.write_bytes(b"\x00\x00\x00\x18ftypmp42")


def notices():
    return [w for w in capture._feedback if isinstance(w, Notice)]


def flashes():
    return [w for w in capture._feedback if isinstance(w, Flash)]


# ---- failed recordings: nothing is announced
for label, info in (("an error, no file", {"paths": [], "error": "disk full"}),
                    ("an error after a file was started", {"paths": [good], "error": "disk full"}),
                    ("nothing recorded, no error", {"paths": [], "error": ""}),
                    ("a file that is not there", {"paths": [folder / "gone.mp4"], "error": ""})):
    recorder._on_event("stopped", info)
    pause(0.1)
    check(f"{label}: no success notice", not announced and not notices())
# ---- a good one
recorder._on_event("stopped", {"paths": [good, folder / "Phone_20261128_031500_p2.mp4"], "error": ""})
pause(0.3)
check("a recording that ended well reports its first file", announced == [good], str(announced))
note = notices()[0] if notices() else None
check("the screenshot's own notice component shows it, on the picture, as a button", note is not None and note._on_click is not None and anchor.rect().contains(note.geometry()))
check("no flash is drawn for a video", not flashes())
check("it says what happened, in the language in use", note is not None and note.plan.text.strip() != "" and "kayd" in note.plan.text.lower(), getattr(getattr(note, "plan", None), "text", ""))
if note is not None:
    note.mouseReleaseEvent(type("E", (), {"button": lambda s: __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.MouseButton.LeftButton, "position": lambda s: __import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(note.width() / 2, note.height() / 2), "accept": lambda s: None})())
check("a click shows exactly that MP4 selected", asked == [good], str(asked))
# ---- the screenshot notice is untouched
capture._feedback = ()
from kasamirror.arms.capture.feedback import show_feedback  # noqa: E402
capture._feedback = show_feedback(anchor, QRect(40, 60, 100, 100), "shot", "s", QRect(20, 30, 260, 460), lambda: None)
check("a screenshot still flashes and has its notice", bool(flashes()) and bool(notices()))
capture._feedback = ()
# ---- 15 languages
bad = [c for c in catalog.CODES if not catalog.load(c).get("rec.notice", "").strip()]
check("all 15 languages have the text", not bad, str(bad))
en = catalog.load("en")["rec.notice"]
check("translated, not English copies, in the 14 others", all(catalog.load(c)["rec.notice"] != en for c in catalog.CODES if c != "en"))
from PySide6.QtGui import QFont  # noqa: E402
from kasamirror.arms.capture.notice_size import plan  # noqa: E402
from PySide6.QtCore import QSize  # noqa: E402
fit = []
for c in catalog.CODES:
    cat = catalog.load(c)
    for width in (200, 140):
        p = plan(QSize(width, 400), QFont(), cat["rec.notice"], cat["capture.short_saved"], with_symbol=True)
        if p.width > width or p.height <= 0:
            fit.append((c, width, p.width))
check("the notice fits the narrow pictures in every language", not fit, str(fit[:3]))
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
os._exit(1 if fails else 0)
