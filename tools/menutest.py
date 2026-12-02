# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The four menus of the owner-approved layout (MENU-DUZENI-01, changed 26.11.2026: Görünüm, Yakalama, Dosyalar, Ayarlar; what lives in the Settings window is in no menu):
python tools/menutest.py <serial of a connected phone>
Checks, in the real program's own code path (settings in a temporary folder):
  1. no phone open: the four menus; phone entries (also those inside the Döndürme and Görüntü kalitesi submenus) are greyed; Ayarlar… works
  2. phone mirrored: every entry of the layout, the kept shortcuts, the two submenus, Ayrı pencerede aç, the toolbar
  3. recording entries follow the recording state; the toolbar button is the same entry
  4. the phone's auto-rotate: given back on "Otomatik döndürmeyi geri aç", when the tab closes (Ctrl+W), and after a lost session (note kept)
  5. About window facts, privacy policy, licence notices (opened through the legal arm, as the Settings window's Hakkında page does)
  6. all 15 languages: no key or placeholder leaks into any menu entry, the bar follows the language at once
It turns the phone's screen a few times (its auto-rotate is put back) and records ~2 s into a temporary folder; no sound is played."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if REAL_ADB:
    os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()
from kasamirror.host import userdata as _ud  # noqa: E402
from PySide6.QtCore import QSettings as _QS  # noqa: E402
_s = _QS(str(_ud.settings_file()), _QS.Format.IniFormat)
_s.setValue("resolution/default", "full")       # an installation that already had settings keeps Full as its default
_s.sync()
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QToolButton  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.host import adb, device_prefs  # noqa: E402

serial = sys.argv[1]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win = rig.app, rig.window
rig.brain.workspace.apply_look(app)                       # Ayarlar > Tema exists once the program has started (Brain.run does this)


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def sh(*a):
    return adb.run(["shell", *a], serial).stdout.strip()


def bar():
    return {a.text().replace("&", ""): a.menu() for a in win.menuBar().actions()}


def entries(menu):
    """(text without tab, enabled, checked-or-None, shortcut) of every real entry, submenus as ('>', title, [...])."""
    out = []
    for a in menu.actions():
        if a.isSeparator():
            out.append(("==", a.text()) if a.text() else ("--",))
        elif a.menu() is not None:
            out.append((">", a.text(), entries(a.menu())))
        else:
            out.append((a.text().split("\t")[0], a.isEnabled(), a.isChecked() if a.isCheckable() else None, a.shortcut().toString()))
    return out


def flat(menu):
    return [e for e in entries(menu) if e[0] not in ("--", "==", ">")]


def deep(menu):
    """Every real entry of a menu, the ones inside its submenus too."""
    out = []
    for e in entries(menu):
        if e[0] == ">":
            out += [x for x in e[2] if x[0] not in ("--", "==")]
        elif e[0] not in ("--", "=="):
            out.append(e)
    return out


def find(text):
    """The QAction of this text in any menu or submenu of the bar."""
    def walk(menu):
        for a in menu.actions():
            if a.menu() is not None:
                hit = walk(a.menu())
                if hit is not None:
                    return hit
            elif a.text().split("\t")[0] == text:
                return a
        return None
    for m in bar().values():
        hit = walk(m)
        if hit is not None:
            return hit
    return None


# ---------------------------------------------------------------------------------------------------------------- 1. no phone
titles = list(bar())
check("1. the bar is Görünüm, Yakalama, Dosyalar, Ayarlar (the four menus of the 26.11 owner decision; no Cihaz, no Sekme, no Kablosuz or Hakkında menu)", titles == ["Görünüm", "Yakalama", "Dosyalar", "Ayarlar"], str(titles))
check("1. every menu can be opened (none is greyed as a whole)", all(a.isEnabled() for a in win.menuBar().actions()))
b = bar()
MULTI = ("Çoklu görünüm", "Seçili cihaza odaklan", "Yerleşimi otomatiğe sıfırla", "Çoklu görünüme dön")           # the multi view entries belong to the window, not to a phone
phone_bound = [e for m in ("Görünüm", "Yakalama") for e in deep(b[m]) if e[0] not in MULTI]
check("1. no phone: every Görünüm and Yakalama entry, the submenu entries (Döndürme, Görüntü kalitesi) included, is greyed", len(phone_bound) >= 15 and not any(e[1] for e in phone_bound), str([e[0] for e in phone_bound if e[1]]))
check("1. no phone: Ayrı pencerede aç is greyed, not missing", ("Ayrı pencerede aç", False, None, "") in flat(b["Görünüm"]))
check("1. no phone: Dosyalar: the file window opens, picking from / sending to a phone are greyed", [(e[0], e[1]) for e in flat(b["Dosyalar"])] == [("Dosya aktarımı…", True), ("Bu telefondan dosya seç…", False), ("Bu telefona dosya gönder…", False)], str(flat(b["Dosyalar"])))
check("1. Ayarlar holds one entry, Ayarlar… (Ctrl+,), usable without a phone: language, theme, sound, About and the rest live in the Settings window", [(e[0], e[1], e[3]) for e in flat(b["Ayarlar"])] == [("Ayarlar…", True, "Ctrl+,")], str(flat(b["Ayarlar"])))
check("1. Alt letters: Görünüm R, Yakalama Y, Dosyalar D, Ayarlar A", [a.text()[a.text().index("&") + 1].upper() for a in win.menuBar().actions()] == ["R", "Y", "D", "A"], str([a.text() for a in win.menuBar().actions()]))
check("1. Ctrl+W is a window shortcut (no menu entry), the Cihaz and Sekme menus are gone", win._close_act.shortcut().toString() == "Ctrl+W" and win._close_act in win.actions()
      and win._close_act.shortcutContext() == Qt.ShortcutContext.WindowShortcut)

# ---------------------------------------------------------------------------------------------------------------- 2. phone mirrored
before_auto = sh("settings", "get", "system", "accelerometer_rotation")
before_user = sh("settings", "get", "system", "user_rotation")
device = next(d for d in adb.list_devices() if d.serial == serial)
tab = rig.open(device)
pause(6)
check("2. the phone is mirrored", rig.brain._phones[serial][0].native_size[0] > 0)
b = bar()
v = entries(b["Görünüm"])
check("2. Görünüm: Ekrana sığdır, the zoom row, Tam ekran, Döndürme ▸, Görüntü kalitesi ▸, the multi view entries, Ayrı pencerede aç (the aspect lock and the scrolling help live in Settings)",
      [e[0] if e[0] != ">" else "> " + e[1] for e in v if e[0] not in ("--", "==")] ==
      ["Ekrana sığdır", "", "Tam ekran", "> &Döndürme", "> Görüntü kalitesi", "Çoklu görünüm", "Seçili cihaza odaklan", "Yerleşimi otomatiğe sıfırla", "Ayrı pencerede aç"], str([e[0] for e in v]))
sc = {e[0]: e[3] for e in deep(b["Görünüm"]) + deep(b["Yakalama"])}
want = {"Ekrana sığdır": "Alt+F", "Tam ekran": "F11", "Cihazı sola döndür": "Alt+Left",
        "Cihazı sağa döndür": "Alt+Right", "Yalnız görüntüyü sola döndür": "Alt+Shift+Left", "Yalnız görüntüyü sağa döndür": "Alt+Shift+Right",
        "Ekran görüntüsü al": "Alt+P", "Bölge görüntüsü al": "Alt+S"}
check("2. every shortcut of an entry that is still in a menu is kept", all(sc.get(k) == x for k, x in want.items()), str({k: sc.get(k) for k in want if sc.get(k) != want[k]}))
quality = next(e for e in v if e[0] == ">" and e[1] == "Görüntü kalitesi")[2]
check("2. Görüntü kalitesi: 5 radio entries in the expected order (Otomatik, Tam, Yüksek, Orta, Düşük), exactly one checked (Tam: this test's own default)",
      [(e[0], e[2]) for e in quality] == [("Otomatik (önerilen)", False), ("Tam (en keskin)", True), ("Yüksek", False), ("Orta", False), ("Düşük (en akıcı)", False)] and all(e[1] for e in quality), str(quality))
r = next(e for e in v if e[0] == ">" and e[1].replace("&", "") == "Döndürme")[2]
check("2. Döndürme ▸: two headed groups, phone's screen first, picture-only second",
      [e[1] if e[0] == "==" else e[0] for e in r] == ["Telefonun ekranı", "Cihazı sola döndür", "Cihazı sağa döndür", "Otomatik döndürmeyi geri aç",
                                                     "Yalnız bilgisayardaki görüntü", "Yalnız görüntüyü sola döndür", "Yalnız görüntüyü sağa döndür"], str(r))
check("2. Otomatik döndürmeyi geri aç is greyed while nothing was turned", ("Otomatik döndürmeyi geri aç", False, None, "") in deep(b["Görünüm"]))
c = flat(b["Yakalama"])
check("2. Yakalama: Ekran görüntüsü al, Bölge görüntüsü al, Kaydı başlat, Kaydı durdur (the folders and the picture-save choice live in Settings)",
      [e[0] for e in c] == ["Ekran görüntüsü al", "Bölge görüntüsü al", "Kaydı başlat", "Kaydı durdur"], str(c))
check("2. Dosyalar: the file window, picking from and sending to the phone in front are usable", [(e[0], e[1]) for e in flat(b["Dosyalar"])] == [("Dosya aktarımı…", True), ("Bu telefondan dosya seç…", True), ("Bu telefona dosya gönder…", True)], str(flat(b["Dosyalar"])))
check("2. Ayarlar: Ayarlar… (Ctrl+,) only", [(e[0], e[3]) for e in flat(b["Ayarlar"])] == [("Ayarlar…", "Ctrl+,")])
check("2. Ayrı pencerede aç is usable with a phone in front", ("Ayrı pencerede aç", True, None, "") in flat(b["Görünüm"]))
from kasamirror.arms.workspace.toolbar_layout import PairButton  # noqa: E402
buttons = {}          # text -> the QAction a toolbar button (or the fly-out / the start-stop button) runs: the toolbar has nine buttons (ARAYUZ-KOMPAKT-01)
for x in tab.findChildren(QToolButton):
    if x.defaultAction() is not None:
        buttons[x.defaultAction().text()] = x.defaultAction()
    if isinstance(x, PairButton):
        buttons.update({x._first.text(): x._first, x._second.text(): x._second})
check("2. toolbar: Ekranı aç/kapat, Sesi kıs, Sesi artır, rotate, screenshots, sound, recording; no Geri / Ana ekran / Son uygulamalar / Kontrol anywhere",
      all(k in buttons for k in ("Ekranı aç/kapat", "Sesi kıs", "Sesi artır", "Cihazı sola döndür", "Ekran görüntüsü al"))
      and not {"Geri", "Ana ekran", "Son uygulamalar", "Kontrol"} & (set(buttons) | {x.text() for m in bar().values() for x in m.actions()}), str(sorted(buttons)))
from PySide6.QtWidgets import QToolBar  # noqa: E402
tb = tab.findChildren(QToolBar)[0]
kinds = ["sep" if x.isSeparator() else "btn" for x in tb.actions()]
check("2. toolbar: nine buttons side by side (power, volume down/up, rotate left/right, picture, region picture, sound, ONE record button), no separator, no empty stretch",
      kinds == ["btn"] * 9, ",".join(kinds))
check("2. nothing in the program hands the mouse/keyboard on or off any more (no control switch on the picture)", not hasattr(tab.canvas, "control_enabled"))
check("2. the toolbar button and the menu entry are one action (audio, record, rotate)",
      find("Kaydı başlat") is buttons["Kaydı başlat"] and find("Cihazı sola döndür") is buttons["Cihazı sola döndür"])
check("2. the phone sound is in no menu: its toolbar button and the Settings switch are the same choice", find("Telefon sesi bu bilgisayarda") is None, str(sorted(buttons)))

# ---------------------------------------------------------------------------------------------------------------- 3. recording state
rec = rig.brain._media[serial][1]
start = next(x for x in b["Yakalama"].actions() if x.text() == "Kaydı başlat")
stop = next(x for x in b["Yakalama"].actions() if x.text() == "Kaydı durdur")
check("3. idle: Kaydı başlat usable, Kaydı durdur greyed (menu and toolbar)", start.isEnabled() and not stop.isEnabled() and buttons["Kaydı başlat"].isEnabled() and not buttons["Kaydı durdur"].isEnabled())
folder = Path(tempfile.mkdtemp())
done = []
rec.finished.connect(lambda paths: done.append(paths))
rec.start(folder)
pause(0.5)
check("3. recording: Kaydı başlat greyed, Kaydı durdur usable", not start.isEnabled() and stop.isEnabled() and not buttons["Kaydı başlat"].isEnabled() and buttons["Kaydı durdur"].isEnabled())
check("3. the screenshot entries stay usable while recording", all(x.isEnabled() for x in b["Yakalama"].actions() if x.text() in ("Ekran görüntüsü al", "Bölge görüntüsü al")))
pause(2.0)
stop.trigger()
pause(1.5)
check("3. stopped: back to Kaydı başlat usable / Kaydı durdur greyed, a file exists", start.isEnabled() and not stop.isEnabled() and len(done) == 1 and done[0] and done[0][0].exists(), str(done))

# ---------------------------------------------------------------------------------------------------------------- 4. auto-rotate
auto_entry = find("Otomatik döndürmeyi geri aç")
left = find("Cihazı sola döndür")
check("4. start: phone's auto-rotate is on (so there is something worth protecting)", before_auto == "1", before_auto)
left.trigger()
pause(3.0)
check("4. after turning the phone: auto-rotate is off on the phone, the give-back entry is usable", sh("settings", "get", "system", "accelerometer_rotation") == "0" and auto_entry.isEnabled(),
      sh("settings", "get", "system", "accelerometer_rotation"))
check("4. a note is kept for this phone (it survives a crash)", device_prefs.get(serial, "rotation_restore", "") == "1")
auto_entry.trigger()
pause(3.0)
check("4. Otomatik döndürmeyi geri aç: auto-rotate on again, entry greyed, note cleared", sh("settings", "get", "system", "accelerometer_rotation") == "1" and not auto_entry.isEnabled()
      and device_prefs.get(serial, "rotation_restore", "") == "")
left.trigger()
pause(3.0)
check("4. turned again: off", sh("settings", "get", "system", "accelerometer_rotation") == "0")
win.tabs.setCurrentWidget(tab)
win._close_act.trigger()                                   # Ctrl+W
pause(3.0)
check("4. closing the tab (Ctrl+W) gives auto-rotate back and clears the note", sh("settings", "get", "system", "accelerometer_rotation") == "1" and device_prefs.get(serial, "rotation_restore", "") == "" and not win.has_phone(serial),
      sh("settings", "get", "system", "accelerometer_rotation"))
# a lost session: the setting is off and the note is there (as after a pulled cable or a crash); opening the phone again repairs it
sh("settings", "put", "system", "accelerometer_rotation", "0")
device_prefs.put(serial, "rotation_restore", "1")
tab = rig.open(device)
pause(6)
check("4. next session after a lost one: auto-rotate given back first, note cleared", sh("settings", "get", "system", "accelerometer_rotation") == "1" and device_prefs.get(serial, "rotation_restore", "") == "")
# a phone whose auto-rotate the USER had switched off is left alone
sh("settings", "put", "system", "accelerometer_rotation", "0")
win.tabs.setCurrentWidget(tab)
b = bar()
find("Cihazı sağa döndür").trigger()
pause(3.0)
check("4. user had auto-rotate off: turning the phone does not claim it (no note)", device_prefs.get(serial, "rotation_restore", "") == "")
win._close_act.trigger()
pause(3.0)
check("4. ... and closing leaves it as the user had it (off)", sh("settings", "get", "system", "accelerometer_rotation") == "0")
sh("settings", "put", "system", "accelerometer_rotation", before_auto)
sh("settings", "put", "system", "user_rotation", before_user or "0")

# ---------------------------------------------------------------------------------------------------------------- 5. About, privacy, licences (the Settings window's Hakkında page calls the same legal arm)
tab = rig.open(device)
pause(6)
b = bar()
rig.brain.legal.show_about(win)
pause(0.5)
dlg = rig.brain.legal._about
from kasamirror import __version__  # noqa: E402
texts = [dlg.name.text(), dlg.version.text(), dlg.publisher.text(), dlg.support.text(), dlg.licences.text()]
check("5. About shows name, the program's real version, KASA Family Apps, the privacy-policy contact", dlg is not None and dlg.isVisible() and texts[0] == "KASA Mirror"
      and texts[1] == f"Sürüm {__version__}" and "KASA Family Apps" in texts[2] and "kasafamilyapps@gmail.com" in texts[3], str(texts))
check("5. About points to the third-party licences in the install folder (the own licence, GPL-3.0-or-later, is stated on the Settings window's Hakkında page)", "lisans" in texts[4].lower(), str(texts))
check("5. the licence notices open from About (this folder has the file)", dlg.open_button.isVisible())
dlg.open_button.click()
pause(0.4)
check("5. the notices window shows the notices text", dlg._notices is not None and "Third-Party Components" in dlg._notices.view.toPlainText()[:200], dlg._notices.view.toPlainText()[:60] if dlg._notices else "")
rig.brain.legal.show_privacy(win)
pause(0.4)
check("5. the privacy policy opens (the existing offline window)", rig.brain.legal._dialog is not None and rig.brain.legal._dialog.isVisible())
check("5. no menu holds About, the privacy policy or the notices any more (the Settings window's Hakkında page does)", not any(e[0] in ("KASA Mirror hakkında…", "Gizlilik politikası", "Lisanslar ve bildirimler") for m in bar().values() for e in deep(m)))
dlg.close()
dlg._notices.close()
rig.brain.legal._dialog.close()

# ---------------------------------------------------------------------------------------------------------------- Ayrı pencerede aç
detach = find("Ayrı pencerede aç")
detach.trigger()
pause(1.0)
check("2. Ayrı pencerede aç moves the phone to a window of its own (the tab list keeps only Cihazlar)", len(win._floating) == 1 and win.tabs.count() == 1)
fw = win._floating[0]
fb = {a.text().replace("&", ""): a.menu() for a in fw.menuBar().actions()}
check("2. the separate window has the same four menus, no Ayrı pencerede aç entry", list(fb) == ["Görünüm", "Yakalama", "Dosyalar", "Ayarlar"] and "Ayrı pencerede aç" not in [e[0] for e in flat(fb["Görünüm"])])
check("2. its entries are usable (the phone is in it)", all(e[1] for e in flat(fb["Yakalama"]) if e[0] in ("Ekran görüntüsü al", "Kaydı başlat")))
pause(0.5)
check("2. back in the main window with no phone in front: phone entries greyed again", not any(e[1] for e in flat(bar()["Yakalama"])))
fw.close()
pause(2.0)

# ---------------------------------------------------------------------------------------------------------------- 6. languages
problems = []
for code in catalog.CODES:
    rig.brain.language.choose(code)
    pause(0.3)
    texts_now = []
    for ma in win.menuBar().actions():
        texts_now.append(ma.text())
        for e in entries(ma.menu()):
            if e[0] == ">":
                texts_now.append(e[1])
                texts_now += [x[0] for x in e[2] if x[0] not in ("--", "==")]
            elif e[0] == "==":
                texts_now.append(e[1])
            elif e[0] != "--":
                texts_now.append(e[0])
    bad = [t for t in texts_now if not t.strip() or "{" in t or "menu." in t or "about." in t or "section." in t or "quality." in t or "rec." in t or t.startswith(("fit.", "rotate.", "capture.", "audio."))]
    if bad:
        problems.append((code, bad[:3]))
check("6. in all 15 languages no menu text is empty, a raw key or an open placeholder", not problems, str(problems))
rig.brain.language.choose("ja")
pause(0.4)
ja = catalog.load("ja")
check("6. language change is live: the four menus are in Japanese at once", [x.text().replace("&", "")[:2] for x in win.menuBar().actions()] == [ja["menu.view"][:2], ja["menu.capture"][:2], ja["menu.files"][:2], ja["menu.settings"][:2]], str([x.text() for x in win.menuBar().actions()]))
rig.brain.language.choose("tr")

print("\nALL OK" if not fails else f"\nFAILED: {fails}")
sys.exit(1 if fails else 0)
