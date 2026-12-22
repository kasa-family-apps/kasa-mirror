# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The About page of Settings (HAKKINDA-01):  python tools/aboutpagetest.py   (no phone, nothing is opened for real: the system's "open an address" call is replaced)
  * the header card (name, version, developer / licence / copyright lines, the engraved logo, the Support row) and three whole-card buttons (source repository, privacy policy, licence notices)
  * the cards open what they should (and nothing else), by click and by keyboard; the old Open buttons are gone
  * four themes, 15 languages, five text sizes: all cards as wide as the page, no sideways scroll, every line on its own line (never wrapped)"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from kasamirror import __version__  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QDesktopServices  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QLabel, QPushButton  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror import CONTACT_EMAIL, SOURCE_URL  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.settings import SettingsArm  # noqa: E402
from kasamirror.arms.settings.about_cards import OneLine  # noqa: E402
from kasamirror.arms.workspace import scale  # noqa: E402
from kasamirror.ports import SettingsHooks, texts  # noqa: E402

rig = Rig("tr")
app = rig.app
ws = rig.brain.workspace
ws.apply_look(app)
fails = []
opened, calls = [], []
QDesktopServices.openUrl = staticmethod(lambda url: opened.append(url.toString()) or True)


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(n=12):
    for _ in range(n):
        app.processEvents()


class Legal:
    notices = True

    def show_privacy(self, parent=None): calls.append("privacy")
    def open_licences(self): calls.append("licences"); return True
    def has_licences(self): return Legal.notices


state = {"lang": "tr"}
texts.install(lambda key, **v: catalog.load(state["lang"]).get(key, key).format(**v))
arm = SettingsArm(SettingsHooks(legal=Legal()))
arm.open("about")
win = arm._window
page = win.pages["about"][1]
win.resize(1000, 760)
win.show()
pump()
head, cards = page.header, page.link_cards

lines = [x.text_full() for x in page.findChildren(OneLine) if x.text_full()]
check("header: name, version, then the aligned developer / licence / copyright lines and the Support row", lines[:9] == ["KASA Mirror", "Sürüm " + __version__, "Emre Doğan", "GPL-3.0-or-later", "© 2026 KASA Family Apps", CONTACT_EMAIL, "Ücretsiz ve açık kaynak", "Hesap yok · Reklam yok · Takip yok", "Gizlilik politikası"] or
      lines[:6] == ["KASA Mirror", "Sürüm " + __version__, "Emre Doğan", "GPL-3.0-or-later", "© 2026 KASA Family Apps", CONTACT_EMAIL], str(lines))
check("... the labels are Geliştirici / Lisans / Telif hakkı / Destek", [x.text() for x in head.labels] == ["Geliştirici", "Lisans", "Telif hakkı"] and head.support_label.text() == "Destek")
check("the three cards: free and open source (with its own sub line), privacy policy, licences and notices", cards["source"].title.text_full() == "Ücretsiz ve açık kaynak" and cards["source"].sub.text_full() == "Hesap yok · Reklam yok · Takip yok"
      and cards["privacy"].title.text_full() == "Gizlilik politikası" and cards["licences"].title.text_full() == "Lisanslar ve bildirimler" and not cards["privacy"].sub.isVisible())
check("the old Open buttons are gone from the page", not page.findChildren(QPushButton))
check("the engraved logo is on the header card (the main window's own picture)", head.logo.isVisible() and head.logo.width() > 60)
# clicks
QTest.mouseClick(cards["source"], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(cards["source"].width() // 2, cards["source"].height() // 2))
check("a click anywhere on the source card opens exactly the repository address", opened == ["https://github.com/kasa-family-apps/kasa-mirror"] and SOURCE_URL == opened[0], str(opened))
QTest.mouseClick(cards["source"].arrow, Qt.MouseButton.LeftButton)
check("... also on its arrow", opened[-1] == SOURCE_URL and len(opened) == 2)
QTest.mouseClick(cards["privacy"], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(30, 20))
QTest.mouseClick(cards["licences"], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(30, 20))
check("the privacy and licence cards open the windows they opened before (the existing functions)", calls == ["privacy", "licences"] and len(opened) == 2, str(calls))
cards["privacy"].setFocus()
QTest.keyClick(cards["privacy"], Qt.Key.Key_Return)
QTest.keyClick(cards["privacy"], Qt.Key.Key_Space)
check("Enter and Space work on a card", calls[-2:] == ["privacy", "privacy"])
QTest.mouseClick(head.address, Qt.MouseButton.LeftButton)
check("the Support address is clickable: it opens a message to the contact address", opened[-1] == f"mailto:{CONTACT_EMAIL}", str(opened))
Legal.notices = False
page.refresh()
calls.clear()
QTest.mouseClick(cards["licences"], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(30, 20))
check("without the notices file the licences card is dimmed and does nothing", not cards["licences"].isEnabled() and calls == [])
Legal.notices = True
page.refresh()

# looks
bad = []
THEMES = (sys.argv[sys.argv.index("--theme") + 1],) if "--theme" in sys.argv else ("walnut", "retro", "light", "dark")          # --theme NAME: only that theme's share of the looks (the four side by side are the full test)
assert set(THEMES) <= {"walnut", "retro", "light", "dark"}, THEMES
for theme in THEMES:
    ws.set_theme(theme)
    for code in ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"):
        state["lang"] = code
        texts.changed.emit()
        for pct in scale.CHOICES:
            scale.choose(pct)
            for width in (1000, 560):
                win.resize(width, 760)
                pump(4)
                body = page.widget()
                widths = {c.width() for c in (head, *cards.values())}
                tag = (theme, code, pct, width)
                if len(widths) != 1 or page.horizontalScrollBar().isVisible() or body.width() > page.viewport().width() + 1:
                    bad.append((tag, "width", widths))
                if code == "ar" and cards["source"].arrow.pixmap() is None:
                    bad.append((tag, "arrow"))
                if width == 1000 and pct == 100:                      # a roomy window: nothing is shortened
                    cut = [x.text_full() for x in page.findChildren(OneLine) if x.isVisible() and x.text() != x.text_full()]
                    if cut:
                        bad.append((tag, "cut", cut))
                if any(isinstance(x, QLabel) and x.wordWrap() for x in (head.name, head.version, *head.values, *[c.title for c in cards.values()], cards["source"].sub)):
                    bad.append((tag, "wrap"))
scale.choose(100)
ws.set_theme("walnut")
state["lang"] = "ar"
texts.changed.emit()
check(f"themes {', '.join(THEMES)}, 15 languages, five text sizes, wide and narrow: every card as wide as the page, no sideways scroll, no wrapped line, nothing shortened in a roomy window", not bad, str(bad[:4]))
state["lang"] = "tr"
texts.changed.emit()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
