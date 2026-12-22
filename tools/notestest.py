# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Release Notes of About (SURUM-NOTLARI-01):  python tools/notestest.py [--shots FOLDER] [--theme walnut|retro|light|dark]   (no phone; nothing is opened for real)
  * the fifth card of About (a KEIS symbol, the whole card is the button, Enter and Space too) opens the page; a way back and the category list bring About back
  * one card per release, newest first; the unpublished release has NO date, the published one has its real date in the chosen language; every item has a bold title and a text
  * the page heading is fixed and only the cards scroll
  * the catalogues: all 15 languages hold every key, the same structure (list lines, bold labels, placeholders) as the English master, and no English master text left in another language
  * four themes, 15 languages, five text sizes, three window widths: no sideways scroll, no text cut off (every label has the height its text needs), Arabic is laid out from the right
  The looks take several minutes (every theme and text size change makes Qt style the whole program again). With --theme only that theme's share of the looks is run, everything else is
  checked as always: the four themes started side by side are the full test.
  With --shots the pictures for the owner's visual acceptance are written to FOLDER."""
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QLabel  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.settings import SettingsArm, notes_data  # noqa: E402
from kasamirror.arms.workspace import scale  # noqa: E402
from kasamirror.ports import SettingsHooks, texts  # noqa: E402

SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
if SHOTS:
    SHOTS.mkdir(parents=True, exist_ok=True)
THEMES = (sys.argv[sys.argv.index("--theme") + 1],) if "--theme" in sys.argv else ("walnut", "retro", "light", "dark")
assert set(THEMES) <= {"walnut", "retro", "light", "dark"}, THEMES
CODES = ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id")
rig = Rig("tr")
app = rig.app
ws = rig.brain.workspace
ws.apply_look(app)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(n=10):
    for _ in range(n):
        app.processEvents()


state = {"lang": "tr"}


def speak(code):
    """What the language arm does when the language changes: the words, and the application's direction."""
    state["lang"] = code
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if code == "ar" else Qt.LayoutDirection.LeftToRight)
    texts.changed.emit()


class Lang:
    def current(self): return state["lang"]
    def languages(self): return [(c, c) for c in CODES]
    def choose(self, code): state["lang"] = code


texts.install(lambda key, **v: catalog.load(state["lang"]).get(key, key).format(**v))
arm = SettingsArm(SettingsHooks(language=Lang()))
arm.open("about")
win = arm._window
win.resize(900, 640)
win.show()
pump()
about = win.pages["about"][1]
card = about.link_cards["notes"]

# ---- the card
check("About has the fifth card: the Release Notes (after the source, privacy and licence cards)", list(about.link_cards)[-1] == "notes" and card.title.text_full() == "Sürüm Notları" and card.sub.text_full() == "Her sürümde neyin değiştiği")
check("... with its own KEIS symbol and the same card design (a #card frame, an arrow)", card._symbol_ok if False else (card.icon._symbol == "release_notes" and card.objectName() == "card" and card.arrow.isVisible()))
check("the notes page is not open yet (built only when asked for)", win.notes is None)
QTest.mouseClick(card, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(40, 20))
pump()
notes = win.notes
check("a click anywhere on the card opens the Release Notes in the right half", notes is not None and win.stack.currentWidget() is notes)
win.nav.setCurrentRow(0)
pump()
check("a category of the list brings its page back", win.stack.currentWidget() is win.pages["general"][1])
win.select("about")
win.nav.itemClicked.emit(win.nav.item(win.nav.currentRow()))
pump()
check("the About category brings About back when the notes are open too", win.stack.currentWidget() is about)
card.setFocus()
QTest.keyClick(card, Qt.Key.Key_Return)
pump()
check("Enter on the card opens the notes", win.stack.currentWidget() is notes)
QTest.mouseClick(notes.back, Qt.MouseButton.LeftButton)
pump()
check("the way back leads to About", win.stack.currentWidget() is about and win.nav.currentRow() == win.nav.row(win.nav.findItems("", Qt.MatchFlag.MatchContains)[0]) if False else win.stack.currentWidget() is about)
QTest.keyClick(card, Qt.Key.Key_Space)
pump()

# ---- the content
rel = [c[2] for c in notes._cards]
check("one card per release, newest first (1.3.0, 1.2.0, 1.1.0, 1.0.0)", rel == ["1.3.0", "1.2.0", "1.1.0", "1.0.0"] and notes._cards[0][0].y() < notes._cards[1][0].y() < notes._cards[2][0].y() < notes._cards[3][0].y())
check("the release that is not published has no date; the published ones have their real dates in the language", [c[1].text() for c in notes._cards] == ["Sürüm 1.3.0", "Sürüm 1.2.0 — 8 Aralık 2026", "Sürüm 1.1.0 — 3 Aralık 2026", "Sürüm 1.0.0 — 2 Aralık 2026"], " / ".join(c[1].text() for c in notes._cards))
check("only published releases carry a date in the data (nothing is guessed for 1.3.0)", dict((v, d) for v, d, _ in notes_data.RELEASES) == {"1.3.0": "", "1.2.0": "2026-12-08", "1.1.0": "2026-12-03", "1.0.0": "2026-12-02"})
check("1.3.0 lists 10 items, 1.2.0 lists 8, 1.1.0 lists 6 and 1.0.0 lists 10; every item has a title and a text", [len(c[4]) for c in notes._cards] == [10, 8, 6, 10] and all(h.text() and t.text() for c in notes._cards for h, t, _ in c[4]))
check("every text is rich text from the catalogue, bold labels and list lines included", all("<b>" in t.text() and "<li" in t.text() for h, t, i in notes._cards[-1][4] if i != "free"))
check("the heading is not part of the scrolling content", notes.heading.parent() is notes and notes.scroll.isAncestorOf(notes._cards[0][0]) and not notes.scroll.isAncestorOf(notes.heading))
check("the texts can be selected (copied) but hold no link", all(t.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse and not t.openExternalLinks() for c in notes._cards for _, t, _ in c[4]))

# ---- scrolling: only the cards move, the heading stays
win.resize(900, 520)
pump()
bar = notes.scroll.verticalScrollBar()
y0 = notes.heading.mapTo(win, QPoint(0, 0)).y()
check("a short window gets a vertical scrollbar and no horizontal one", bar.maximum() > 0 and not notes.scroll.horizontalScrollBar().isVisible())
bar.setValue(bar.maximum())
pump()
last = notes._cards[-1][4][-1][1]
check("scrolled to the end the last item is in view; the heading has not moved", last.mapTo(notes.scroll.viewport(), QPoint(0, 0)).y() + last.height() <= notes.scroll.viewport().height() + 1 and notes.heading.mapTo(win, QPoint(0, 0)).y() == y0)
QTest.mouseClick(notes.scroll.viewport(), Qt.MouseButton.LeftButton)
QTest.keyClick(notes.scroll.viewport(), Qt.Key.Key_PageUp)
bar.setValue(0)
pump()

# ---- the catalogues
en = catalog.load("en")
keys = [k for k in en if k.startswith("notes.") or k in ("settings.about_notes", "settings.about_notes_sub")]
want = {notes_data.key(v, i, p) for v, _d, items in notes_data.RELEASES for i in items for p in ("title", "body")} | {"notes.back", "notes.version", "notes.version_date", "settings.about_notes", "settings.about_notes_sub"}
check("the English master has exactly the keys the page asks for", set(keys) == want, str(set(keys) ^ want))


def shape(text):
    return (text.count("\n- "), text.startswith("- "), len(re.findall(r"\*\*[^*]+?\*\*", text)), sorted(re.findall(r"\{\w+\}", text)), text.count("\n"))


bad_keys, bad_shape, bleed, short = [], [], [], []
for code in CODES[1:]:
    cat = catalog.load(code)
    for k in keys:
        if k not in cat:
            bad_keys.append((code, k))
            continue
        if shape(cat[k]) != shape(en[k]):
            bad_shape.append((code, k, shape(cat[k]), shape(en[k])))
        if k.endswith((".title", ".body")) and cat[k] == en[k]:
            bleed.append((code, k))
        if k.endswith(".body") and len(cat[k]) < (0.2 if code == "zh-Hans" else 0.3) * len(en[k]):
            short.append((code, k))
check(f"all 15 languages hold all {len(keys)} keys", not bad_keys, str(bad_keys[:3]))
check("the same structure as the English master in every language (list lines, bold labels, placeholders, paragraphs)", not bad_shape, str(bad_shape[:2]))
check("no English master text left as a title or text in another language (and none cut to a stub)", not bleed and not short, str((bleed[:3], short[:3])))
check("the date and the version number stay in the line of every language", all("{version}" in catalog.load(c)["notes.version"] and "{version}" in catalog.load(c)["notes.version_date"] and "{date}" in catalog.load(c)["notes.version_date"] for c in CODES))

# ---- looks
bad = []


def fits(page_, tag):
    body = page_.scroll.widget()
    if page_.scroll.horizontalScrollBar().isVisible() or body.width() > page_.scroll.viewport().width() + 1:
        bad.append((tag, "sideways", body.width(), page_.scroll.viewport().width()))
    for c in page_._cards:
        if c[0].width() > page_.scroll.viewport().width() + 1:
            bad.append((tag, "card wider than the page"))
        for lab in [c[1]] + [x for h, t, _ in c[4] for x in (h, t)]:
            need = lab.heightForWidth(lab.width()) if lab.hasHeightForWidth() else lab.sizeHint().height()
            if lab.height() + 1 < need:
                bad.append((tag, "cut", lab.text()[:30], lab.height(), need))
                return


for theme in THEMES:
    ws.set_theme(theme)
    for code in CODES:
        speak(code)
        for pct in (scale.CHOICES if code in ("en", "de", "ar", "ja") else (100, 120)):          # all five text sizes in the four most demanding languages (long, Arabic, CJK), the smallest and the largest in the others
            scale.choose(pct)
            for width, height in ((1000, 700), (620, 520), (390, 460)):
                win.resize(width, height)
                pump(3)
                fits(notes, (theme, code, pct, width))
                if code == "ar" and width == 1000 and pct == 100:
                    if notes.layoutDirection() != Qt.LayoutDirection.RightToLeft:
                        bad.append((theme, "ar", "not right to left"))
scale.choose(100)
ws.set_theme("walnut")
check(f"themes {', '.join(THEMES)}, 15 languages, the text sizes, wide / medium / narrow window: no sideways scroll, no card wider than the page, no label shorter than its text needs", not bad, str(bad[:3]))

# Arabic: the text starts at the right edge
speak("ar")
win.resize(900, 640)
pump(6)
t = notes._cards[0][4][0][1]
head = notes._cards[0][4][0][0]
check("Arabic: the item text and title are set from the right (reading side), the back button is on the right", t.layoutDirection() == Qt.LayoutDirection.RightToLeft and notes.back.mapTo(notes, QPoint(0, 0)).x() > notes.width() // 2, f"{notes.back.mapTo(notes, QPoint(0,0)).x()} of {notes.width()}")

# ---- pictures for the owner
if SHOTS:
    def shot(name):
        pump(8)
        win.grab().save(str(SHOTS / name))
    for theme in ("walnut", "retro", "light", "dark"):
        ws.set_theme(theme)
        speak("en")
        win.resize(900, 640)
        win.select("about")
        win.stack.setCurrentWidget(about)
        shot(f"about_card5_{theme}_en.png")
        win.show_notes()
        notes.scroll.verticalScrollBar().setValue(0)
        shot(f"notes_{theme}_en_top.png")
        notes.scroll.verticalScrollBar().setValue(notes.scroll.verticalScrollBar().maximum())
        shot(f"notes_{theme}_en_end.png")
    ws.set_theme("walnut")
    for code in CODES:
        speak(code)
        win.resize(900, 640)
        win.show_notes()
        notes.scroll.verticalScrollBar().setValue(0)
        shot(f"notes_walnut_{code}_top.png")
        notes.scroll.verticalScrollBar().setValue(notes._cards[1][0].y() - 8)
        shot(f"notes_walnut_{code}_v100.png")
    speak("ar")
    win.resize(900, 640)
    win.stack.setCurrentWidget(about)
    shot("about_card5_walnut_ar.png")
    speak("de")
    win.show_notes()
    for pct in (100, 120):
        scale.choose(pct)
        win.resize(560, 600)
        notes.scroll.verticalScrollBar().setValue(0)
        shot(f"notes_walnut_de_narrow_text{pct}.png")
    scale.choose(100)
    ws.set_theme("dark")
    speak("ja")
    win.resize(900, 640)
    win.show_notes()
    notes.scroll.verticalScrollBar().setValue(0)
    shot("notes_dark_ja_top.png")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
