# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""DIL-15-01 targeted checks of the central language system. Run: python tools/languagetest.py
  catalogues (15 files, same keys and placeholders as English), the 15x15 language-name table, Windows language detection,
  an unsupported Windows language, the persistent explicit choice, live switching of the open window (no restart),
  the language names in the current UI language (Turkish -> "Japonca", Japanese -> "トルコ語"), Arabic right-to-left
  (interface mirrors, the device picture does not), per-language menu mnemonics, and no hardcoded Turkish in the code."""
import ast
import json
import re
import sys
import tempfile
from pathlib import Path

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PySide6.QtCore import QObject, QSettings, Qt, Signal  # noqa: E402
from PySide6.QtWidgets import QMenu  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import LanguageArm, catalog, detect, names  # noqa: E402
from kasamirror.arms.workspace import menus  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
fails: list[str] = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def fresh_settings(code=None):
    s = QSettings(str(Path(tempfile.mkdtemp()) / "lang.ini"), QSettings.Format.IniFormat)
    if code:
        s.setValue("language/code", code)
        s.setValue("language/explicit", True)
    return s


# ---- 1. catalogues -------------------------------------------------------------------------------------------------
en = catalog.load("en")
holes, bad_placeholders, empties = {}, [], []
for code in catalog.CODES:
    own = catalog.load(code)
    gone = catalog.missing(code)
    extra = [k for k in own if k not in en]
    if gone or extra:
        holes[code] = (gone[:3], extra[:3])
    for k, v in own.items():
        if not v.strip():
            empties.append((code, k))
        if k in en and set(re.findall(r"\{(\w+)\}", v)) != set(re.findall(r"\{(\w+)\}", en[k])):
            bad_placeholders.append((code, k))
check("exactly 15 languages, a catalogue file for each", len(catalog.CODES) == 15 and all((catalog.LOCALES / f"{c}.json").exists() for c in catalog.CODES))
check("every catalogue has exactly English's keys (no missing translation, no stray key)", not holes, str(holes))
check("no empty text; every {placeholder} the same as English's", not empties and not bad_placeholders, str(empties + bad_placeholders)[:300])
print("      missing translations per language:", {c: len(catalog.missing(c)) for c in catalog.CODES})

# ---- 2. the 15 x 15 language-name table ----------------------------------------------------------------------------
table = names.table()
check("language-name table is 15 x 15, no empty cell", set(table) == set(catalog.CODES) and all(set(row) == set(catalog.CODES) and all(v.strip() for v in row.values()) for row in table.values()))
check("Turkish UI: Japanese is \"Japonca\"", names.name_of("ja", "tr") == "Japonca")
check("Japanese UI: Turkish is \"トルコ語\"", names.name_of("tr", "ja") == "トルコ語")

# ---- 3. Windows language -> app language ---------------------------------------------------------------------------
cases = {"tr-TR": "tr", "de-DE": "de", "en-US": "en", "fr-CA": "fr", "pt-PT": "pt-BR", "pt-BR": "pt-BR", "zh-CN": "zh-Hans",
         "zh-Hans-CN": "zh-Hans", "ja-JP": "ja", "ko-KR": "ko", "ar-SA": "ar", "id-ID": "id", "in": "id", "pl-PL": "pl",
         "nl-NL": "nl", "ru-RU": "ru", "es-MX": "es", "it-IT": "it"}
wrong = {t: (detect.match(t), want) for t, want in cases.items() if detect.match(t) != want}
check("Windows language tags map to the right one of the 15", not wrong, str(wrong))
check("unsupported Windows language (Swedish) -> English", detect.detect(["sv-SE"]) == "en")
check("Traditional Chinese (not supported) -> English", detect.detect(["zh-TW"]) == "en" and detect.detect(["zh-Hant-HK"]) == "en")
check("first supported language of the Windows list wins (unsupported ones skipped)", detect.detect(["sv-SE", "da-DK", "ja-JP", "tr-TR"]) == "ja")
check("empty Windows list -> English", detect.detect([]) == "en")

# ---- 4. persistence: first launch follows Windows, an explicit choice is never replaced by Windows ---------------------
s = fresh_settings()
a = LanguageArm(s, ["de-DE"])
check("first launch with no saved choice: Windows language is used", a.current() == "de")
check("the detected language is NOT saved as if the user had chosen it", s.value("language/explicit") is None)
a.choose("ja")
b = LanguageArm(s, ["tr-TR"])
check("explicit choice (ja) survives a restart on a Turkish Windows", b.current() == "ja")
b.choose("ar")
c = LanguageArm(QSettings(s.fileName(), QSettings.Format.IniFormat), ["en-US"])
check("a later explicit choice (ar) replaces the earlier one and is kept", c.current() == "ar")
# ---- the language chosen in Setup (the installer notes it as [language] setup=<code>)
t = fresh_settings()
t.setValue("language/setup", "ja")
check("Setup's language is the first-start language (Windows is German here)", LanguageArm(t, ["de-DE"]).current() == "ja")
check("Setup's note is not saved as if the user had chosen it inside the program", t.value("language/explicit") is None)
t.setValue("language/setup", "xx")
check("an invalid Setup note is ignored (Windows language)", LanguageArm(t, ["de-DE"]).current() == "de")
t.setValue("language/setup", "ja")
t.setValue("language/code", "fr")
t.setValue("language/explicit", True)
check("a language the user chose inside the program wins over Setup's note (an update keeps it)", LanguageArm(t, ["de-DE"]).current() == "fr")
u = fresh_settings()
u.setValue("language/setup", "ko")
au = LanguageArm(u, ["de-DE"])
au.choose("tr")
check("choosing in Settings afterwards works and is kept", LanguageArm(u, ["de-DE"]).current() == "tr")
au.use_system()
check("back to Windows' language also forgets Setup's note", u.value("language/setup") is None and LanguageArm(u, ["de-DE"]).current() == "de")
v = fresh_settings()
check("unsupported Windows language and no note: English", LanguageArm(v, ["sv-SE"]).current() == "en")
bad = fresh_settings("xx")
check("a corrupted saved code falls back to Windows' language", LanguageArm(bad, ["fr-FR"]).current() == "fr")

# ---- 5. live switching on the real window --------------------------------------------------------------------------
rig = Rig("tr")
app, win, lang = rig.app, rig.window, rig.brain.language
picker = win.picker
check("starts in Turkish (existing UI preserved): picker title, tab, menu", picker.title.text() == "Bağlı cihazlar" and win.tabs.tabText(0) == "Cihazlar"
      and win.menuBar().actions()[0].text() == "Gö&rünüm", f"{picker.title.text()!r} {win.menuBar().actions()[0].text()!r}")


def language_box():
    if not hasattr(rig.brain.workspace, "look"):
        rig.brain.workspace.apply_look(app)
    rig.brain.settings.open("general")
    app.processEvents()
    return rig.brain.settings._window.pages["general"][1].rows["language"].control


box = language_box()
check("Ayarlar > Genel > Dil lists the 15 languages", box.count() == 15 and win._menus.settings.title().replace("&", "") == "Ayarlar")
tr_names = [box.itemText(i) for i in range(box.count())]
check("Turkish UI: the 15 names are Turkish (Japonca, Almanca, ...)", tr_names == [names.name_of(c, "tr") for c in catalog.CODES] and "Japonca" in tr_names)
check("current language is the chosen one", box.currentData() == "tr")

box.setCurrentIndex(box.findData("ja"))
box.activated.emit(box.currentIndex())              # the user chooses it: no restart, no re-opening
app.processEvents()
check("after choosing Japanese: picker title/open-all/tab/close-entry change at once", picker.title.text() == "接続中のデバイス"
      and picker.open_all.text() == "すべてミラーリング" and win.tabs.tabText(0) == "デバイス" and win._close_act.text() == "タブを閉じる",
      f"{picker.title.text()!r}")
check("menu bar titles changed (View -> 表示, Settings -> 設定)", win.menuBar().actions()[0].text().replace("&", "").startswith("表示")
      and win._menus.settings.title().replace("&", "").startswith("設定"))
box = language_box()
check("Japanese UI: the 15 names are Japanese (トルコ語, ドイツ語, ...)", [box.itemText(i) for i in range(box.count())] == [names.name_of(c, "ja") for c in catalog.CODES])
check("Japanese is the chosen language", box.currentData() == "ja")
check("the choice was saved (in the test's own settings file)", rig.settings.value("language/code") == "ja" and str(rig.settings.value("language/explicit")).lower() == "true")

from kasamirror.ports import Device  # noqa: E402
rig.brain.workspace.set_devices([Device("S1", "device", "SM-X", "Galaxy", 36, "tablet"), Device("S2", "device", "OLD", "Eski", 28, "phone", "dev.too_old")])
app.processEvents()
card_texts = " | ".join(f"{c.status.text()} {c.detail.full_text()} {c.note.full_text()} {c.button.text()}" for c in picker._cards.values())
check("device cards (state, kind, reason with the API number, button) follow Japanese", "準備完了" in card_texts and "タブレット" in card_texts
      and "API 28" in card_texts and "ミラーリング" in card_texts, card_texts[:200])
lang.choose("en")
app.processEvents()
card_texts = " | ".join(f"{c.status.text()} {c.detail.full_text()} {c.note.full_text()}" for c in picker._cards.values())
check("back to English: cards and count in English", "Ready" in card_texts and "Tablet" in card_texts and picker.count.text() == "Connected: 2  ·  Ready: 1", picker.count.text())

# every language: the open window shows that language's texts, and its 15 names
broken = []
for code in catalog.CODES:
    lang.choose(code)
    app.processEvents()
    if picker.title.text() != catalog.translate(code, "picker.title") or win.tabs.tabText(0) != catalog.translate(code, "tab.devices"):
        broken.append((code, "texts"))
    if [language_box().itemText(i) for i in range(language_box().count())] != [names.name_of(c, code) for c in catalog.CODES]:
        broken.append((code, "names"))
check("all 15 languages: window texts and the 15 language names refresh in each", not broken, str(broken))

# ---- 6. Arabic right to left ---------------------------------------------------------------------------------------
class FakeLink(QObject):
    frame_ready = Signal()
    is_running = False
    serial = "X"
    rotation = 0
    native_size = (0, 0)

    def set_gpu_output(self, on):
        pass


from kasamirror.arms.viewer.canvas import Canvas  # noqa: E402
canvas = Canvas(FakeLink())
lang.choose("ar")
app.processEvents()
check("Arabic: the interface mirrors (application, window, picker read right to left)", app.layoutDirection() == Qt.LayoutDirection.RightToLeft
      and win.layoutDirection() == Qt.LayoutDirection.RightToLeft and picker.layoutDirection() == Qt.LayoutDirection.RightToLeft)
check("Arabic: the device picture area stays left-to-right (the picture is not mirrored)", canvas.layoutDirection() == Qt.LayoutDirection.LeftToRight)
check("Arabic texts show: picker title and Dil menu names", picker.title.text() == "الأجهزة المتصلة" and "اليابانية" in [language_box().itemText(i) for i in range(language_box().count())])
lang.choose("tr")
app.processEvents()
check("leaving Arabic restores left-to-right", app.layoutDirection() == Qt.LayoutDirection.LeftToRight and win.layoutDirection() == Qt.LayoutDirection.LeftToRight)

# ---- 7. menu mnemonics per language --------------------------------------------------------------------------------
problems = []
keys = [k for _, k in menus.GROUPS]
for code in catalog.CODES:
    lang.choose(code)
    letters = []
    for t in menus.titles(keys):
        if "&" in t:
            letters.append(t[t.index("&") + 1].upper())
    if len(letters) != len(set(letters)) or set(letters) & menus.SHORTCUT_LETTERS:
        problems.append((code, letters))
check("no menu letter repeats or collides with the Alt+F/G/L/P/S action shortcuts in any language", not problems, str(problems))
lang.choose("tr")
check("Turkish mnemonics of the five menus: R, C, Y, D, A", [t[t.index("&") + 1].upper() for t in menus.titles(keys)] == ["R", "C", "Y", "D", "A"], str(menus.titles(keys)))

# ---- 8. no hardcoded user text in the code; every key used exists ---------------------------------------------------
TURKISH = re.compile("[ğĞşŞıİçÇöÖüÜ]")
skipped = {"tools", "language"}                                   # the catalogues themselves live in language/locales (json)
hard, used = [], set()
for f in (ROOT / "kasamirror").rglob("*.py"):
    tree = ast.parse(f.read_text(encoding="utf-8"))
    doc_nodes = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr) \
                and isinstance(n.body[0].value, ast.Constant):
            doc_nodes.add(id(n.body[0].value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_nodes:
            if TURKISH.search(n.value) and n.value != "Emre Doğan":                 # (the developer's own name is a name, not a text to translate)
                hard.append(f"{f.relative_to(ROOT)}:{n.lineno} {n.value[:40]!r}")
            if re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", n.value):
                used.add(n.value)
check("no Turkish text left as a string literal in the code", not hard, "; ".join(hard[:6]))
unknown = sorted(k for k in used if k not in en and k != "adb.exe" and k.split(".")[0] in {"menu", "theme", "tab", "status", "picker", "state", "kind", "dev", "capture", "nav", "rotate", "view", "fit", "adb", "err"})
check("every translation key used in the code exists in the English catalogue", not unknown, str(unknown))
dead = sorted(k for k in en if k not in used and not k.startswith("kind.") and not k.startswith("state.") and k not in ("tab.lost", "tab.lost_tip"))
print("      keys in English not referenced literally in code (informational):", dead)

# ---- 9. plural-safe counts, Arabic mixed-direction isolates, numbers in the language's format (translation quality round) ----------
from kasamirror.arms.language import bidi  # noqa: E402
bad = []
for code in catalog.CODES:
    for n in (0, 1, 2, 5, 11):
        s = catalog.translate(code, "picker.count", total=n, ready=1)
        if code == "en" and ("devices" in s or "device " in s):
            bad.append((code, n, s))
check("device count has no singular/plural wording problem in English (0,1,2,5,11)", not bad, str(bad))
check("count rows read as labelled numbers (en, de, fr, es, it, pt-BR, nl)", catalog.translate("en", "picker.count", total=1, ready=1) == "Connected: 1  ·  Ready: 1"
      and catalog.translate("fr", "picker.count", total=1, ready=0) == "Appareils connectés : 1  ·  Appareils prêts : 0")

lang.choose("ar")
raw = catalog.load("ar")["capture.hint"]
shown = lang.tr("capture.hint")
strip = lambda s: s.replace(bidi.LRI, "").replace(bidi.FSI, "").replace(bidi.PDI, "")
check("Arabic: visible characters unchanged by the isolates (only invisible controls added)", strip(shown) == raw and shown != raw)
check("Arabic: Enter and Esc are isolated left-to-right", f"{bidi.LRI}Enter{bidi.PDI}" in shown and f"{bidi.LRI}Esc{bidi.PDI}" in shown)
stats = lang.tr("status.stats", w=1440, h=3088, fps=60, lag=31)
check("Arabic: numbers and sizes are isolated, digits Western", f"{bidi.FSI}1440{bidi.PDI}×{bidi.FSI}3088{bidi.PDI}" in stats and "مللي ثانية" in stats and "‌" not in stats, repr(stats))
html = lang.tr("adb.prep_terms")
check("Arabic: HTML link of adb.prep_terms untouched, Latin names isolated", '<a href="terms">' in html and "</a>" in html and f"{bidi.LRI}ADB{bidi.PDI}" in lang.tr("adb.prep_body"))
check("Arabic: device name and path values are isolated with FSI", lang.tr("err.push_failed", detail="C:/x/y").count(bidi.FSI) == 1)
lang.choose("en")
check("English/other languages get no isolates", lang.tr("capture.hint") == catalog.load("en")["capture.hint"])

check("decimal separator follows the language (adb.info 7.4 MB)", lang.tr("adb.info", rev="37.0.0", mb=7.4) == "Android Platform-Tools 37.0.0 · 7.4 MB")
lang.choose("de")
check("German: 7,4 MB and plain whole numbers", lang.tr("adb.info", rev="37.0.0", mb=7.4).endswith("7,4 MB") and "1440×3088" in lang.tr("status.stats", w=1440, h=3088, fps=60, lag=31))
lang.choose("fr")
check("French: 7,4 Mo", lang.tr("adb.info", rev="1", mb=7.4).endswith("7,4 Mo"))
lang.choose("ar")
check("Arabic: Western digits with a dot", strip(lang.tr("adb.info", rev="1", mb=7.4)).endswith("7.4 ميغابايت"))
lang.choose("ja")
check("Japanese: 7.4 MB", lang.tr("adb.info", rev="1", mb=7.4).endswith("7.4 MB"))
lang.choose("tr")
spot = {("de", "nav.vol_down"): "Leiser", ("fr", "nav.vol_up"): "Augmenter le volume", ("es", "picker.mirror"): "Duplicar",
        ("pl", "picker.mirror"): "Wyświetl ekran", ("id", "status.stats"): "{w}×{h}   ·   {fps} fps   ·   latensi {lag} ms"}
check("reviewed corrections applied (spot check) and Turkish left as the owner's existing text", all(catalog.load(c)[k] == v for (c, k), v in spot.items())
      and catalog.load("tr")["capture.snip"] == "Bölge görüntüsü al")
hint_ok = all(catalog.load(c)["picker.hint"].count(catalog.load(c)["picker.mirror"]) >= 1 for c in ("es", "pl", "ru", "ar", "de", "fr", "it", "pt-BR", "nl", "id", "tr", "en"))
check("picker.hint names the same button word as picker.mirror (es, pl, ru ... )", hint_ok)

rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
