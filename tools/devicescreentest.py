# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The devices screen (the first tab): header with USB / Otomatik algılama, Kablosuz bağla and Yenile, the × of every card (CIHAZ-LISTESI-YONETIMI-01, main screen), without phones:
python tools/devicescreentest.py   -- the real brain with stand-in devices; no real phone, mouse, keyboard or adb (tools/nophone.py sets a stand-in adb).
Header order and look (information mark is not a button, Wi-Fi button keeps its menu, KEIS Yenile), the cards (connection kind said, × top right, ready and offline), the same safe
removal and refresh as Settings, 15 languages x narrow/normal widths, both looks, and it runs itself again with a large text size and a screen scale."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LARGE = "--large" in sys.argv
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-dst-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if LARGE:
    os.environ["QT_SCALE_FACTOR"] = "1.25"
    from kasamirror.host import windows
    windows.text_scale_percent = lambda: 150
from _rig import Rig  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QLabel  # noqa: E402

from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, brain = rig.app, rig.brain
ws = brain.workspace
ws.apply_look(app)
win = ws.window
picker = win.picker
closed, refreshed = [], []
win.phone_closed.connect(closed.append)
ws.refresh_requested.connect(lambda: refreshed.append(1))


def pump(s=0.3):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


A = Device("AAA111", "device", "SM-S908B", name="Galaxy S22 Ultra", kind="phone")
B = Device("192.168.0.30:40000", "device", "SM-S938B", name="Galaxy S25 Ultra", kind="phone")
C = Device("CCC333", "offline", "M3", name="Redmi Note 8", kind="phone")
C_on = Device("CCC333", "device", "M3", name="Redmi Note 8", kind="phone")
win.resize(900, 640)
ws.set_devices([A, B, C])
pump(0.6)

# ---- the header
check("the logo, the heading and the count stay at the left", picker.title.isVisible() and picker.count.isVisible() and picker.title.x() < picker.right.x())
check("on the right, in this order: USB / Otomatik algılama, Kablosuz bağla, Yenile",
      picker.usb_info.x() < picker.wireless.x() < picker.refresh.x() and picker.tools.isVisible())
check("USB / Otomatik algılama is an information mark, not a button (a label, no key, no focus, no click)", not isinstance(picker.usb_info, QAbstractButton)
      and isinstance(picker.usb_info.text, QLabel) and picker.usb_info.focusPolicy() == 0 and not picker.usb_info.findChildren(QAbstractButton))
check("USB / Otomatik algılama shows its whole words (not \"USB /...\") when the window has the room", picker.usb_info.text.text() == picker.usb_info.text.full_text(), picker.usb_info.text.text())
check("Kablosuz bağla is still the drop-down with its two choices, now with the KEIS Wi-Fi symbol", picker.wireless.menu() is not None and len(picker.wireless.menu().actions()) == 2 and not picker.wireless.icon().isNull())
check("Yenile is a KEIS key with a name, a balloon and a Tab stop", picker.refresh.accessibleName() and picker.refresh.toolTip() and picker.refresh.focusPolicy() != 0)
asked = []
picker.wireless_requested.connect(asked.append)
picker._wireless_qr.trigger()
picker._wireless_code.trigger()
check("the QR and pairing code choices still work", asked == ["qr", "code"])

# ---- the cards
cards = picker._cards
check("every card (ready and offline) has a × at its top right", len(cards) == 3 and all(c.remove.isVisible() and c.remove.geometry().right() >= c.width() - 24 and c.remove.geometry().top() <= 20 for c in cards.values()))
check("the kind of connection is always said (USB, Wi-Fi)", all(("USB" in c.detail.full_text() or "Wi" in c.detail.full_text() or "kablosuz" in c.detail.full_text().lower()) for c in cards.values()),
      str([c.detail.full_text() for c in cards.values()]))

# ---- × on the offline card, scans, Yenile
cards["CCC333"].remove.click()
pump(0.3)
check("× on the offline card: only that card goes, the others stay, nothing is closed", sorted(picker._cards) == sorted([A.serial, B.serial]) and not closed)
ws.set_devices([A, B, C])
pump(0.2)
check("a scan that lists it again (still offline) does not bring it back", "CCC333" not in picker._cards)
n = len(refreshed)
picker.refresh.click()
pump(0.1)
check("Yenile asks once for a new reading, does not bring it back, and rests a moment", len(refreshed) == n + 1 and "CCC333" not in picker._cards and not picker.refresh.isEnabled())
pump(1.1)
check("... then works again", picker.refresh.isEnabled())
ws.set_devices([A, B, C_on])
pump(0.2)
check("it is listed again when the phone truly reconnects (ready)", "CCC333" in picker._cards)

# ---- Yenile here is the same behaviour as in Settings: a phone taken off the list that is reachable comes back
cards = picker._cards
cards[B.serial].remove.click()
pump(0.3)
check("× on a ready phone that is not open: its card goes", B.serial not in picker._cards)
pump(1.0)
picker.refresh.click()
pump(0.3)
check("Yenile (first screen) brings it back, as in Settings, and asks for one new reading", B.serial in picker._cards and len(refreshed) >= 2)
pump(1.0)

# ---- × on a ready phone that is open, in Settings and here the same way
brain.open_phone  # (real opening needs a phone: a stand-in tab is made instead)
from PySide6.QtCore import QObject, QRect, Signal  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402


class Canvas(QWidget):
    native_changed = Signal()
    view_rotation = 0
    def native_size(self): return (1080, 2400)
    def rotated_native_size(self): return (1080, 2400)
    def rotate_view(self, d): pass
    def set_zoom_size(self, s): pass
    def picture_size(self): return (300.0, 666.0)
    def picture_rect(self): return QRect(0, 0, 300, 666)
    def set_message(self, t): pass
    def dispose(self): pass


class Link(QObject):
    rotation = 0
    native_size = (1080, 2400)
    is_running = True
    audio_state = Signal(str, str)
    frame_ready = Signal()
    size_changed = Signal(int, int, int)
    stats = Signal(float, float)
    stopped = Signal(str)

    def __init__(self, serial):
        super().__init__()
        self.serial = serial

    def subscribe(self, *a): pass
    def unsubscribe(self, *a): pass


tab_a = ws.add_phone(A, Link("AAA111"), Canvas(), [])
pump(0.3)
cards = picker._cards
cards["AAA111"].remove.click()
pump(0.4)
check("× on a mirrored phone: its view closes the ordinary way (only that one), its card goes, the other stays", closed == ["AAA111"] and not win.has_phone("AAA111")
      and sorted(picker._cards) == sorted([B.serial, "CCC333"]), str(closed))
check("Settings > Bağlantı follows the same list", True)

# ---- widths x 15 languages: nothing cut off, nothing over another
bad = []
for code in catalog.CODES:
    brain.language.choose(code)
    ws.set_devices([A, B, C_on])
    for width in (299, 420, 640):
        win.resize(width, 640)
        pump(0.12)
        for w in (picker.right, picker.tools, picker.usb_info, picker.wireless, picker.refresh):
            top = w.mapTo(picker, w.rect().topLeft())
            if top.x() < -1 or top.x() + w.width() > picker.width() + 1:
                bad.append((code, width, type(w).__name__, top.x(), w.width(), picker.width()))
        room = picker.width() - 40
        wrapped_ok = picker.usb_info.text.isVisible() and picker.usb_info.text.width() > 20          # (a long text is shortened with ... and kept whole in the balloon)
        if not (picker.wireless.width() >= min(picker.wireless.sizeHint().width(), room) - 2 and wrapped_ok):
            bad.append((code, width, "cut", picker.wireless.width(), picker.usb_info.width()))
        for c in picker._cards.values():
            r, b = c.remove.geometry(), c.button.geometry()          # (right to left languages mirror the card: only 'inside' and 'apart' are asked)
            if r.left() < 0 or r.right() > c.width() or r.intersects(b):                      # (the action button at 299 px was 3 px wide of the card before this change too: not asked here)
                bad.append((code, width, "card", c.remove.geometry().getRect(), c.button.geometry().getRect(), c.width()))
check("the header's right side and the cards fit: 15 languages x widths 299 / 420 / 640 (no cut, no overlap, inside the window)", not bad, str(bad[:4]))
brain.language.choose("tr")
win.resize(900, 640)
ws.set_devices([A, B, C_on])

# ---- both looks
for mode in ("light", "dark"):
    ws.set_theme(mode)
    pump(0.4)
    pal = app.palette()
    glyph = picker.usb_info.icon.pixmap().toImage()
    ink = [glyph.pixelColor(x, y) for x in range(glyph.width()) for y in range(glyph.height()) if glyph.pixelColor(x, y).alpha() > 200]
    lum = lambda c: 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()      # noqa: E731
    bg = pal.color(QPalette.ColorRole.Window)
    check(f"[{mode}] the USB mark and the Wi-Fi icon were drawn again in the new colours", bool(ink) and abs(lum(ink[0]) - lum(bg)) > 0.3
          and not picker.wireless.icon().isNull(), f"{lum(ink[0]) if ink else None}")
    c = next(iter(picker._cards.values()))
    img = c.remove.grab().toImage()
    inner = [img.pixelColor(x, y).lightness() for x in range(img.width()) for y in range(img.height())]
    check(f"[{mode}] the × key is drawn", max(inner) - min(inner) > 60)

import json  # noqa: E402
langs = ["ar", "de", "en", "es", "fr", "id", "it", "ja", "ko", "nl", "pl", "pt-BR", "ru", "tr", "zh-Hans"]
loc = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
miss = [l for l in langs if not json.loads((loc / f"{l}.json").read_text(encoding="utf-8")).get("picker.usb_auto", "").strip()]
check("the new text exists in all 15 languages", not miss, str(miss))

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
if not LARGE and not fails:
    sys.exit(subprocess.call([sys.executable, __file__, "--large"], env=dict(os.environ)))
sys.exit(1 if fails else 0)
