# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The flash and the notice after a screenshot (YAKALAMA-GERI-BILDIRIM-01):  python tools/capturefeedbacktest.py   (no phone)
  * a full-screen screenshot flashes over the phone's picture only, a region screenshot over the chosen region only
  * the notice says "Ekran görüntüsü kaydedildi." / "Bölge görüntüsü kaydedildi." (15 languages have both texts), then both go away by themselves
  * the flash and the notice let the mouse through and take no focus
  * the screenshot itself is untouched (what reaches the clipboard is the phone's picture, pixel for pixel)
  * a cancelled or failed capture shows no flash and no notice"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()                 # the program's own settings, thrown away
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm
from kasamirror.arms.capture import CaptureFeature
from kasamirror.arms.capture.feedback import Flash, Notice
from kasamirror.arms.capture.overlay import SnipOverlay
from kasamirror.arms.language import LanguageArm, catalog

fails = []
from PySide6.QtCore import QSettings
from kasamirror.host import save_places
save_places.choose(save_places.SHOTS, Path(tempfile.mkdtemp(prefix="kasa_shots_")))      # screenshots now always go to a file too: into a throw-away folder
_settings = QSettings(str(Path(tempfile.mkdtemp()) / "s.ini"), QSettings.Format.IniFormat)       # a throw-away settings file, Turkish
_settings.setValue("language/code", "tr")
_settings.setValue("language/explicit", True)
language = LanguageArm(_settings)


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


class Anchor(QWidget):
    """Stands in for the picture area: the picture is drawn in a smaller rectangle inside it."""
    PICTURE = QRect(30, 40, 200, 420)

    def __init__(self):
        super().__init__()
        self.clicks = []
        self.resize(260, 500)

    def picture_rect(self):
        return QRect(self.PICTURE)

    def mousePressEvent(self, e):
        self.clicks.append(e.position().toPoint())


def kids(anchor, cls):
    return [c for c in anchor.children() if isinstance(c, cls) and not c.isHidden()]


def phone_picture():
    img = QImage(300, 630, QImage.Format.Format_RGB32)
    img.fill(QColor(30, 60, 90))
    for y in range(0, 630, 7):
        for x in range(0, 300, 11):
            img.setPixelColor(x, y, QColor(x % 256, y % 256, (x + y) % 256))
    return img


anchor = Anchor()
anchor.show()
feature = CaptureFeature("TEST", "Phone", anchor, lambda: 0)
messages = []
feature.message.connect(lambda text, ms: messages.append(text))
pause(0.2)

# ---- full screen
shot = phone_picture()
feature._region = False
feature._on_grabbed(shot, "")
pause(0.05)
flashes, notices = kids(anchor, Flash), kids(anchor, Notice)
check("full screen: one flash, exactly over the phone's picture (not the rest of the area)", len(flashes) == 1 and flashes[0].geometry() == Anchor.PICTURE, str([f.geometry() for f in flashes]))
check("full screen: one notice, and it says what happened (copied and saved), in the SHORT wording because this picture is only 200 px wide", len(notices) == 1 and notices[0].plan.text == "Kopyalandı ve kaydedildi", str([n.plan.text for n in notices]))
check("the notice sits inside the picture, near its bottom", len(notices) == 1 and Anchor.PICTURE.contains(notices[0].geometry()) and notices[0].geometry().bottom() > Anchor.PICTURE.bottom() - 60)
check("the flash lets the mouse through; the notice is a button (it shows the saved file), and neither takes the focus",
      all(f.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) for f in flashes) and all(not n.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) for n in notices)
      and all(w.focusPolicy() == Qt.FocusPolicy.NoFocus for w in flashes + notices))
QTest.mouseClick(anchor, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(100, 100))      # on the picture, away from the notice
pause(0.05)
check("a click on the picture (the flash is over it) reaches the picture underneath", QPoint(100, 100) in anchor.clicks, str(anchor.clicks))
clip = QGuiApplication.clipboard().image().convertToFormat(QImage.Format.Format_RGB32)
check("the screenshot on the clipboard is the phone's picture, pixel for pixel (the flash is not in it)", clip == shot.convertToFormat(QImage.Format.Format_RGB32))
pause(0.35)
check("the flash is gone after a quarter of a second or so (150-250 ms look, removed by itself)", len(kids(anchor, Flash)) == 0)
check("the notice is still there a moment later", len(kids(anchor, Notice)) == 1)
pause(2.45)
live = kids(anchor, Notice)
check("about 3 seconds in, the notice is still fully clear (readable for about 3 seconds)", len(live) == 1 and live[0].alpha > 0.98, str([n.alpha for n in live]))
pause(1.0)
check("the notice has gone by itself", len(kids(anchor, Notice)) == 0)

# ---- region
feature._region = True
overlay_img = phone_picture()
ov = SnipOverlay(overlay_img, anchor)
feature._overlay = ov
ov.finished.connect(lambda result, o=ov: feature._finish(result, o.region))
ov.start()
pause(0.1)
t = ov._target
a, b = QPoint(int(t.x() + 20), int(t.y() + 30)), QPoint(int(t.x() + 120), int(t.y() + 160))
QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
QTest.mouseMove(ov, b)
QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
pause(0.08)
flashes, notices = kids(anchor, Flash), kids(anchor, Notice)
want = QRect(a, b).normalized()
check("region: one flash, only over the chosen region", len(flashes) == 1 and abs(flashes[0].geometry().x() - want.x()) <= 2 and abs(flashes[0].geometry().width() - want.width()) <= 3 and abs(flashes[0].geometry().height() - want.height()) <= 3
      and flashes[0].geometry().width() < Anchor.PICTURE.width() * 0.6, str([f.geometry() for f in flashes]) + " vs " + str(want))
check("region: the notice names the region screenshot and says copied and saved", len(notices) == 1 and notices[0].plan.text == "Kopyalandı ve kaydedildi", str([n.plan.text for n in notices]))
pause(3.6)

# ---- cancelled and failed: nothing
before = len(messages)
ov2 = SnipOverlay(phone_picture(), anchor)
feature._overlay = ov2
ov2.finished.connect(lambda result, o=ov2: feature._finish(result, o.region))
ov2.start()
pause(0.1)
QTest.mouseClick(ov2, Qt.MouseButton.RightButton)
pause(0.1)
check("cancelled region: no flash, no notice, the cancel message only", not kids(anchor, Flash) and not kids(anchor, Notice) and messages[before:] == [catalog.load("tr")["capture.cancelled"]], str(messages[before:]))
before = len(messages)
feature._on_grabbed(None, "ADB yok")
pause(0.1)
check("failed capture: no flash, no notice, the failure message only", not kids(anchor, Flash) and not kids(anchor, Notice) and len(messages) == before + 1 and "ADB yok" in messages[-1], str(messages[before:]))

# ---- 15 languages
codes = catalog.CODES
missing = [c for c in codes if not catalog.load(c).get("capture.notice_shot") or not catalog.load(c).get("capture.notice_snip")]
check("both notices exist in all 15 languages", len(codes) == 15 and not missing, str(missing))
check("Turkish words are exactly the owner's", catalog.load("tr")["capture.notice_shot"] == "Ekran görüntüsü kaydedildi." and catalog.load("tr")["capture.notice_snip"] == "Bölge görüntüsü kaydedildi.")
check("each language has two different texts", all(catalog.load(c)["capture.notice_shot"] != catalog.load(c)["capture.notice_snip"] for c in codes))

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
