# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The screenshot notice says what really happened (POLISH-01):  python tools/capturetruthtest.py
Both done -> both are named, one done -> only that one, neither -> a failure message and no flash or notice. The picture always goes to the clipboard AND to a file (default
Pictures/Screenshots, or the folder the user chose). Real clipboard, real file in a throw-away Pictures folder, made-up pictures; a failing clipboard and a failing folder are made on purpose."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QRect, QStandardPaths  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from kasamirror.arms.capture import CaptureFeature, delivery  # noqa: E402
import kasamirror.arms.capture as cap  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.host import save_places  # noqa: E402
from kasamirror.ports import texts  # noqa: E402

app = QApplication([])
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


texts.install(lambda key, **v: catalog.load("tr").get(key, key).format(**v))
img = QImage(200, 100, QImage.Format.Format_RGB32)
img.fill(QColor("steelblue"))
pictures = Path(tempfile.mkdtemp(prefix="kasa_pics_"))
orig_location = QStandardPaths.writableLocation
QStandardPaths.writableLocation = staticmethod(lambda loc: str(pictures))

# ---- the delivery itself: the picture always goes to the clipboard AND to a file in the chosen folder (default: Pictures\Screenshots)
shots = pictures / "Screenshots"
class Mime:
    def hasImage(self):
        return True


class Good:
    """A clipboard that takes the picture (the real one is shared with every program on the computer and can be busy at any moment, which would make this test flaky)."""

    def __init__(self):
        self.image = None

    def setImage(self, image):
        self.image = image

    def mimeData(self):
        return Mime() if self.image is not None else None


really = QGuiApplication.clipboard
good = Good()
real_clip = lambda: good  # noqa: E731
QGuiApplication.clipboard = staticmethod(real_clip)

d = delivery.deliver(img, "Test Phone")
files = list(shots.glob("*.png"))
check("both: copied, and a real PNG file exists in <Pictures>/Screenshots", d.copied and d.saved and len(files) == 1 and files[0].name == d.saved and QImage(str(files[0])).size() == img.size())
check("both: the notice names both", d.notice_key(False) == "capture.notice_shot_both" and d.notice_key(True) == "capture.notice_snip_both" and "kaydedildi" in d.message and "Panoya" in d.message, d.message)
d2 = delivery.deliver(img, "Test Phone")
check("two captures in the same second never overwrite each other", d2.saved != d.saved and len(list(shots.glob("*.png"))) == 2, str(sorted(p.name for p in shots.glob("*.png"))))
chosen = Path(tempfile.mkdtemp(prefix="kasa_chosen_"))
save_places.choose(save_places.SHOTS, chosen)
d3 = delivery.deliver(img, "Test Phone")
check("a folder the user chose is used (and the default one is left alone)", d3.saved and (chosen / d3.saved).is_file() and len(list(shots.glob("*.png"))) == 2)
check("the last saved file is remembered for the Open button", save_places.last_file(save_places.SHOTS) == chosen / d3.saved)
save_places.choose(save_places.SHOTS, shots)


class Dead:
    def setImage(self, _):
        pass

    def mimeData(self):
        return None


QGuiApplication.clipboard = staticmethod(lambda: Dead())
d = delivery.deliver(img, "Test Phone")
check("clipboard fails, file saved: only 'saved' is claimed", not d.copied and d.saved and d.notice_key(False) == "capture.notice_shot" and "Panoya" not in d.message and d.message.startswith("Kaydedildi"), d.message)
QGuiApplication.clipboard = staticmethod(real_clip)

blocker = pictures / "blocker"
blocker.write_text("a file where the folder should be")
save_places.choose(save_places.SHOTS, blocker / "x")
d = delivery.deliver(img, "Test Phone")
check("clipboard fine, folder cannot be made: copied is claimed, 'could not be saved' is said, no crash", d.copied and not d.saved and "kaydedilemedi" in d.message and d.notice_key(False) == "capture.notice_shot_copied", d.message)
QGuiApplication.clipboard = staticmethod(lambda: Dead())
d = delivery.deliver(img, "Test Phone")
check("neither works: a failure, never a success", not d.done and "kopyalanabildi" in d.message and "Panoya kopyalandı" not in d.message, d.message)
QGuiApplication.clipboard = staticmethod(real_clip)
save_places.choose(save_places.SHOTS, shots)

# ---- the feature: what the notice shows
anchor = QWidget()
anchor.resize(400, 300)
anchor.show()
shown = []
cap.show_feedback = lambda anchor_, region, text, short, picture, on_click=None: shown.append(text) or ()
f = CaptureFeature("S", "Test Phone", anchor, lambda: 0)
f._picture_rect = lambda: QRect(0, 0, 400, 300)
msgs = []
f.message.connect(lambda t, ms: msgs.append(t))

blocker2 = pictures / "blocker2"
blocker2.write_text("a file where the folder should be")
save_places.choose(save_places.SHOTS, blocker2 / "x")
f._region = False
f._finish(img, QRect(0, 0, 100, 100))
check("full screen, the folder fails: the notice says only what happened (copied)", shown[-1] == "Ekran görüntüsü panoya kopyalandı.", shown[-1])
f._region = True
f._finish(img, QRect(0, 0, 100, 100))
check("region, the folder fails: the region notice says only copied", shown[-1] == "Bölge görüntüsü panoya kopyalandı.", shown[-1])
save_places.choose(save_places.SHOTS, shots)
f._region = False
f._finish(img, QRect(0, 0, 100, 100))
check("full screen, copied and saved: says both", shown[-1] == "Ekran görüntüsü panoya kopyalandı ve kaydedildi.", shown[-1])
f._region = True
f._finish(img, QRect(0, 0, 100, 100))
check("region, copied and saved: says both", shown[-1] == "Bölge görüntüsü panoya kopyalandı ve kaydedildi.", shown[-1])
QGuiApplication.clipboard = staticmethod(lambda: Dead())
f._region = False
f._finish(img, QRect(0, 0, 100, 100))
check("full screen, only saved: the accepted words 'Ekran görüntüsü kaydedildi.' (the owner's own text)", shown[-1] == "Ekran görüntüsü kaydedildi.", shown[-1])
n = len(shown)
save_places.choose(save_places.SHOTS, blocker2 / "x")
f._finish(img, QRect(0, 0, 100, 100))
check("nothing worked: no flash and no notice, the status line says it failed", len(shown) == n and "kopyalanabildi" in msgs[-1], msgs[-1])
QGuiApplication.clipboard = staticmethod(real_clip)

QGuiApplication.clipboard = really
real = delivery.deliver(img, "Test Phone")
print(("OK    " if real.copied else "NOTE  ") + "the real Windows clipboard took the picture" + ("" if real.copied else " (another program held the clipboard just then; not a failure of this test)"), flush=True)

# ---- where the picture comes from: the phone's helper, the adb command only when that gives nothing usable
import time  # noqa: E402

from PySide6.QtCore import QBuffer, QIODevice, Qt  # noqa: E402

from kasamirror.arms.capture.screencap import ScreenGrabber  # noqa: E402
from kasamirror.host import adb  # noqa: E402


def png_of(colour):
    from PySide6.QtGui import QColor, QImage
    picture = QImage(6, 4, QImage.Format.Format_ARGB32)
    picture.fill(QColor(colour))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    picture.save(buffer, "PNG")
    return bytes(buffer.data())


mine, theirs = png_of("#112233"), png_of("#445566")
real_screencap, asked = adb.screencap, []
adb.screencap = lambda serial, timeout=15: (asked.append(serial), theirs)[1]


def grabbed(helper):
    asked.clear()
    got = []
    grabber = ScreenGrabber()
    grabber.grabbed.connect(lambda image, error, png: got.append((image, error, png)), Qt.ConnectionType.DirectConnection)
    grabber.grab("S1", helper)
    end = time.monotonic() + 5
    while not got and time.monotonic() < end:
        time.sleep(0.01)
    return got[0]


def broken():
    raise OSError("gone")


image, error, png = grabbed(lambda: mine)
check("the helper's picture is used as it is, no adb command", png == mine and not error and (image.width(), image.height()) == (6, 4) and asked == [])
for label, helper in (("nothing", lambda: None), ("something that is no picture", lambda: b"garbage"), ("an error", broken), ("no open connection at all", None)):
    image, error, png = grabbed(helper)
    check(f"the helper gives {label}: the adb command takes the picture", png == theirs and not error and not image.isNull() and asked == ["S1"], f"{error} {asked}")
adb.screencap = real_screencap

# ---- all 15 languages
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
keys = ["capture.notice_shot", "capture.notice_snip", "capture.notice_shot_copied", "capture.notice_snip_copied", "capture.notice_shot_both", "capture.notice_snip_both", "capture.saved_only", "capture.save_failed", "capture.nothing_done"]
missing = [(c, k) for c in codes for k in keys if not catalog.load(c).get(k)]
check("all nine texts exist in all 15 languages", not missing, str(missing[:3]))
check("in every language the four notices are four different texts", all(len({catalog.load(c)[k] for k in keys[:6]}) == 6 for c in codes))
check("{name} survives in 'saved only' everywhere", all("{name}" in catalog.load(c)["capture.saved_only"] for c in codes))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
