# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Phone audio default and its icon states, no phone needed (nothing is sent anywhere):  python tools/audiodefaulttest.py
  1. a phone with no saved choice: the sound is ON from the start and the link is asked to capture it
  2. a saved "off" (a deliberate choice) is kept; a saved "on" stays on
  3. switching writes the choice; a second feature object for the same phone reads it back
  4. the two phones are independent (one off, the other on)
  5. the audio action: plain (no turquoise selected look), its own muted icon, short one-line tooltips by state
  6. the on and off icons are one plain colour, the same in the checked state, and the muted one differs from the speaker"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm
from kasamirror.arms.audio import AudioFeature  # noqa: E402
from kasamirror.arms.language import LanguageArm  # noqa: E402,F401
from kasamirror.ports import icons as _hub  # noqa: E402


def themed_icon(name, palette, size, dpr, plain=False):          # the speaker icons now come from the icon arm (KEIS symbols, tone "button")
    return _hub.glyph_icon(name, size, "button", dpr)


from kasamirror.host import device_prefs  # noqa: E402
from kasamirror.ports import tr  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


class FakeLink(QObject):
    audio_state = Signal(int, int)
    stopped = Signal(str)

    def __init__(self, serial):
        super().__init__()
        self.serial = serial
        self.asked = []

    def subscribe(self, kind, cb):
        pass

    def request_audio(self, owner, capture, aac=False):
        self.asked.append(bool(capture))


class FakePlayer:
    def __init__(self):
        self.running = False

    def start(self):
        self.running = True
        return True

    def stop(self):
        self.running = False

    def feed(self, data):
        pass


def make(serial):
    link = FakeLink(serial)
    player = FakePlayer()
    return AudioFeature(link, lambda: True, player), link, player


a, la, pa = make("SERIAL-A")
check("1. no saved choice: sound is ON from the start", a.enabled and pa.running and la.asked[-1] is True)
a.set_enabled(False)
check("3. switching off is written and the player stops", device_prefs.get("SERIAL-A", "audio") == "off" and not pa.running and la.asked[-1] is False)
a2, la2, pa2 = make("SERIAL-A")
check("2. a deliberate OFF is kept when the phone is opened again", not a2.enabled and not pa2.running and la2.asked[-1] is False)
a2.set_enabled(True)
a3, _, pa3 = make("SERIAL-A")
check("2. a saved ON stays on", a3.enabled and pa3.running)
b, lb, pb = make("SERIAL-B")
a3.set_enabled(False)
check("4. the other phone is not touched (still on, its own saved choice empty)", b.enabled and pb.running and device_prefs.get("SERIAL-B", "audio", "") == "")

act = a.actions()[0]
check("5. the action is plain with its own muted icon", act.plain and act.icon == "volume-2" and act.icon_off == "volume-off" and act.checkable)
import json  # noqa: E402
LOC = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
tr_json = json.loads((LOC / "tr.json").read_text(encoding="utf-8"))
on_tip, off_tip = tr_json[act.balloon], tr_json[act.balloon_off]
check("5. Turkish words: 'Telefon sesini kapat' while on, 'Telefon sesini aç' while off", (on_tip, off_tip) == ("Telefon sesini kapat", "Telefon sesini aç"), f"{on_tip!r} / {off_tip!r}")
langs = sorted(LOC.glob("*.json"))
check("5. all 15 languages have both audio tooltips, one short line each", len(langs) == 15 and all(
    (lambda d: all(k in d and d[k] and chr(10) not in d[k] and len(d[k]) <= 40 for k in (act.balloon, act.balloon_off)))(json.loads(f.read_text(encoding="utf-8"))) for f in langs))
check("5. tooltip when on: 'Telefon sesini kapat' (turn off); when off: 'Telefon sesini aç' (one short line)",
      on_tip and off_tip and "\n" not in on_tip + off_tip and len(on_tip) <= 36 and len(off_tip) <= 36 and on_tip != off_tip, f"{on_tip!r} / {off_tip!r}")

palette = QGuiApplication.palette()
for name in ("volume-2", "volume-off"):
    icon = themed_icon(name, palette, 20, 1.0, plain=True)
    from PySide6.QtGui import QIcon  # noqa: E402
    off_px = icon.pixmap(20, 20, QIcon.Mode.Normal, QIcon.State.Off).toImage()
    on_px = icon.pixmap(20, 20, QIcon.Mode.Normal, QIcon.State.On).toImage()
    check(f"6. {name}: the checked and unchecked pictures are identical (no highlight colour switch)", off_px == on_px)
    want = palette.color(QPalette.ColorGroup.Active, QPalette.ColorRole.ButtonText)
    seen = {QColor(off_px.pixelColor(x, y)).rgb() & 0xFFFFFF for x in range(20) for y in range(20) if off_px.pixelColor(x, y).alpha() > 200}
    check(f"6. {name}: drawn in the one toolbar text colour", seen == {want.rgb() & 0xFFFFFF}, f"{[hex(c) for c in seen]} vs {hex(want.rgb() & 0xFFFFFF)}")
sp = themed_icon("volume-2", palette, 20, 1.0, plain=True).pixmap(20, 20).toImage()
mu = themed_icon("volume-off", palette, 20, 1.0, plain=True).pixmap(20, 20).toImage()
check("6. the muted speaker looks different from the speaker", sp != mu)

print("ALL OK" if not fails else f"FAILED: {fails}")
sys.exit(1 if fails else 0)
