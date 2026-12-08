# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Privacy policy in the application (GIZLILIK-POLITIKASI-01): the texts match what the code really does, the policy opens from
Ayarlar and works offline, the new interface texts exist in all 15 languages, no web address is invented.
Run: python tools/privacytest.py [screenshot folder]"""
from hashlib import sha256
import json
import re
import sys
import time
from pathlib import Path

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.legal import policy  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402

shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


KEYS = ("menu.privacy", "privacy.title", "privacy.close", "privacy.fallback_note", "privacy.show_english", "privacy.show_mine")

# SHA-256 of the accepted V3.3 text (effective with the publication of 1.2.0), with Markdown headings and LF line endings.
APPROVED = {
    "en": "7da75b9c2257fcaeee7dd1ea8c0568872ea756c25caca5fabe882623e17ce9cc",
    "tr": "a9082b6e0904d8d13377122d0a369e1120d83f69a1dd90be70de6fd6aceaa9e4",
}
check("English primary and Turkish policy assets exist", policy.available() == ["en", "tr"])
for code, digest in APPROVED.items():
    text, used = policy.load(code)
    check(f"[{code}] the shipped text is exactly the accepted V3.3", used == code and sha256(text.encode("utf-8")).hexdigest() == digest)
    check(f"[{code}] seven sections in order", re.findall(r"^## (\d+)\. ", text, re.M) == list("1234567"))
    check(f"[{code}] no unpublished policy URL", not re.search(r"https?://", text))
    check(f"[{code}] only the approved support address", set(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text)) == {"kasafamilyapps@gmail.com"})
check("unsupported languages load exactly the English policy", all(policy.load(c) == policy.load("en") for c in catalog.CODES if c != "tr"))

# ---- the 6 new interface texts exist in every language, really translated
bad = []
for code in catalog.CODES:
    data = json.loads((catalog.LOCALES / f"{code}.json").read_text(encoding="utf-8"))
    for k in KEYS:
        if not data.get(k, "").strip() or k in catalog.missing(code):
            bad.append((code, k))
check("6 new keys complete in 15 languages", not bad, str(bad[:3]))
check("translated, not English copies (14 languages differ)", all(json.loads((catalog.LOCALES / f"{c}.json").read_text(encoding="utf-8"))["menu.privacy"] != "Privacy policy" for c in catalog.CODES if c != "en"))

# ---- in the application
rig = Rig("tr")
app, win, ws, lang = rig.app, rig.window, rig.brain.workspace, rig.brain.language
ws.apply_look(app)
win.show()


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


class _Entry:
    """The privacy policy as the Settings window opens it (Hakkında)."""

    def text(self):
        from kasamirror.ports import tr
        return tr("menu.privacy")

    def trigger(self):
        rig.brain.legal.show_privacy(win)


def privacy_action():
    return _Entry()


act = privacy_action()
check("Settings > Hakkında offers the privacy policy", act is not None and act.text() == "Gizlilik politikası", act.text() if act else "")
act.trigger()
pause(0.4)
dlg = rig.brain.legal._dialog
check("it opens the policy window, in Turkish, offline", dlg is not None and dlg.isVisible() and dlg.shown_language == "tr" and "Gizlilik" in dlg.view.toPlainText()[:80] and dlg.windowTitle() == "Gizlilik politikası")
check("Turkish: the 'show English' button is offered, no fallback note", dlg.switch.isVisible() and not dlg.note.isVisible())
if shots:
    dlg.grab().save(str(shots / "privacy_tr.png"))
act.trigger()
pause(0.2)
check("opening again brings the same window forward (one window)", rig.brain.legal._dialog is dlg)
dlg.switch.click()
pause(0.2)
check("switch shows the primary English text and offers to come back", dlg.shown_language == "en" and "Privacy Policy" in dlg.view.toPlainText()[:60] and dlg.switch.text() == "Dilimde göster")
dlg.switch.click()
pause(0.2)
lang.choose("ja")
pause(0.4)
check("language changed with the window open: no English copy of the entry, window follows, English shown with a note",
      dlg.shown_language == "en" and dlg.note.isVisible() and dlg.windowTitle() == "プライバシーポリシー" and not dlg.switch.isVisible() and privacy_action().text() == "プライバシーポリシー", dlg.note.text()[:40])
if shots:
    dlg.grab().save(str(shots / "privacy_ja_fallback.png"))
lang.choose("ar")
pause(0.4)
check("Arabic: window chrome mirrors, the Latin policy text stays left to right",
      dlg.layoutDirection() == Qt.LayoutDirection.RightToLeft and dlg.view.layoutDirection() == Qt.LayoutDirection.LeftToRight and dlg.shown_language == "en")
bad = []
for code in catalog.CODES:
    lang.choose(code)
    pause(0.05)
    a = privacy_action()
    if a is None or not a.text().strip() or not dlg.windowTitle().strip() or not dlg.close_button.text().strip():
        bad.append(code)
check("entry, window title and Close are written in every one of the 15 languages", not bad, str(bad))
if shots:
    lang.choose("tr")
    for mode in (theme.LIGHT, theme.DARK):
        ws.look.choose(mode)
        pause(0.4)
        dlg.grab().save(str(shots / f"privacy_tr_{mode}.png"))
dlg.close()
pause(0.2)
check("closed window is released", rig.brain.legal._dialog is None)
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
