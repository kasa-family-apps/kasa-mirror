# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Settings window (AYARLAR-POLISH-02):  python tools/settingstest.py   (no phone; the values behind it are made up, no real folder is written to)
  * five categories in the owner's order, each page holding the existing settings in their cards
  * every change reaches the arm that keeps the value at once; a value changed elsewhere shows when the window is shown again
  * the real screen size is typed on the page itself (invalid values are not applied; no phone: nothing is claimed); one plain drop-down arrow everywhere
  * Files and recordings: three independent folder cards with Open; Connection: the awake switch, the phones as cards and the wireless sections on one page
  * Updates: daily or weekly with day and time (resting while the check is off), the last check and its real result
  * the theme and window width are followed while it is open; nothing needs a sideways scroll in any of the 15 languages
  * the real brain wires it: the menus open the right page and part, the hooks are the arms' own"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtCore import QDateTime, QLocale, Qt  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import QComboBox, QFileDialog, QLabel, QPushButton  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.settings import SettingsArm  # noqa: E402
from kasamirror.arms.settings import look as slook  # noqa: E402
from kasamirror.arms.settings.widgets import Combo, DiagInput, FolderControl, Switch  # noqa: E402
from kasamirror.arms.viewer import quality  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402
from kasamirror.arms.workspace.titanium_style import TitaniumStyle  # noqa: E402
from kasamirror.host import adb, device_prefs, save_places, windows  # noqa: E402
from kasamirror.ports import Device, SettingsHooks, texts  # noqa: E402

adb.mdns_services = lambda: ""                        # (nothing is asked of any network or phone)
rig = Rig()                                           # the real brain first (it makes the application)
app = rig.app
rig.brain.workspace.apply_look(app)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(n=8):
    for _ in range(n):
        app.processEvents()


CODES = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
state = {"lang": "tr", "theme": "system", "lock": True, "scroll": True, "quality": "auto", "awake": False, "pc": str(Path(tempfile.mkdtemp(prefix="kasa_pc_"))), "auto": True,
         "schedule": ("daily", 0, "12:00"), "last": (0.0, "", ""), "monitor": None, "phones": {"P1": None, "P2": 6.1}, "online": ["P1", "P2"]}
calls = []


class FakeLanguage:
    def languages(self):
        return [(c, catalog.load(state["lang"]).get(f"lang.{c}", c)) for c in CODES]

    def current(self):
        return state["lang"]

    def choose(self, code):
        state["lang"] = code
        texts.changed.emit()


class FakeLegal:
    def show_about(self, parent=None):
        calls.append("about")

    def show_privacy(self, parent=None):
        calls.append("privacy")

    def open_licences(self):
        calls.append("licences")
        return True

    def has_licences(self):
        return True


def put(key):
    def inner(value):
        state[key] = value
        calls.append((key, value))
    return inner


def sizes():
    return {"monitor": {"name": "MON", "value": state["monitor"], "detected": 27.0}, "range": (1.0, 120.0), "front": "P2" if "P2" in state["online"] else "",
            "phones": [{"serial": s, "title": f"Phone {s}", "value": state["phones"][s], "detected": 6.8 if s == "P1" else None} for s in state["online"]]}


def set_monitor(name, value):
    state["monitor"] = value
    calls.append(("monitor", name, value))


def set_phone(serial, value):
    state["phones"][serial] = value
    calls.append(("phone", serial, value))


wireless_made, cards_made = [], []


def wireless_panel():
    wireless_made.append(rig.brain.wireless.panel())
    return wireless_made[-1]


def device_cards():
    cards_made.append(rig.brain.workspace.device_cards())
    return cards_made[-1]


texts.install(lambda key, **v: catalog.load(state["lang"]).get(key, key).format(**v))
hooks = SettingsHooks(
    language=FakeLanguage(), legal=FakeLegal(),
    theme_choices=theme.CHOICES, theme_get=lambda: state["theme"], theme_set=put("theme"),
    aspect_lock_get=lambda: state["lock"], aspect_lock_set=put("lock"),
    scroll_hint_get=lambda: state["scroll"], scroll_hint_set=put("scroll"),
    screen_sizes=sizes, monitor_diag_set=set_monitor, phone_diag_set=set_phone,
    quality_choices=rig.brain.viewer.level_choices(), quality_get=lambda: state["quality"], quality_set=put("quality"),
    pc_folder_get=lambda: state["pc"], pc_folder_set=put("pc"),
    awake_get=lambda: state["awake"], awake_set=put("awake"), wireless_panel=wireless_panel, device_cards=device_cards,
    update_auto_get=lambda: state["auto"], update_auto_set=put("auto"), update_check=lambda: calls.append("check"),
    update_schedule_get=lambda: state["schedule"], update_schedule_set=lambda *a: state.__setitem__("schedule", a), update_last=lambda: state["last"])
arm = SettingsArm(hooks)
arm.open("general")
pump()
win = arm._window


def page(key):
    return win.pages[key][1]


def heads(key):
    return [x.text() for x in page(key).findChildren(QLabel) if x.objectName() == "grouptitle"]


def choose(box, value):
    box.setCurrentIndex(box.findData(value))
    box.activated.emit(box.currentIndex())
    pump(2)


# ---- categories
keys = [win.nav.item(i).data(Qt.ItemDataRole.UserRole) for i in range(win.nav.count())]
check("five categories in the owner's order", keys == ["general", "files", "connection", "updates", "about"], str(keys))
names = [win.nav.item(i).text() for i in range(win.nav.count())]
check("their Turkish names", names == ["Genel", "Dosyalar ve kayıtlar", "Bağlantı", "Güncellemeler", "Hakkında"], str(names))
check("each has its own drawn 24 px icon", len({bytes(win.nav.item(i).icon().pixmap(24, 24).toImage().constBits()) for i in range(5)}) == 5 and slook.ICON == 24)
check("one window only; the joined categories still open at the right page", (arm.open("video"), arm._window is win and win.current_key() == "files")[1] and (arm.open("capture"), win.current_key() == "files")[1])
rows = {k: set(p.rows) for k, (_i, p) in win.pages.items()}
check("the pages hold their settings", rows == {"general": {"language", "theme", "lock", "scroll", "monitor", "which_phone", "phone", "quality"}, "files": {"shots", "videos", "pc_folder"},
      "connection": {"awake"}, "updates": {"auto", "frequency", "weekday", "time", "last", "check"}, "about": {"privacy", "licences"}}, str(rows))
win.select("general")
pump()

# ---- general
check("Genel: cards under their headings, the real screen size directly on the page", heads("general") == ["Dil ve tema", "Pencere", "Gerçek ekran ölçüsü", "Görüntü"], str(heads("general")))
choose(page("general").rows["language"].control, "de")
check("language applies at once, the window speaks it", state["lang"] == "de" and win.nav.item(0).text() == "Allgemein")
choose(page("general").rows["language"].control, "tr")
choose(page("general").rows["theme"].control, "dark")
page("general").rows["lock"].control.click()
page("general").rows["scroll"].control.click()
check("theme and the two window switches apply at once", state["theme"] == "dark" and state["lock"] is False and state["scroll"] is False and isinstance(page("general").rows["lock"].control, Switch))
check("the scrolling help text is the owner's wording", page("general").rows["scroll"].desc.text() == "Boşluk tuşuna basılı tutarak sürükleyin veya fare tekerleğini çevirin", page("general").rows["scroll"].desc.text())
q = page("general").rows["quality"]
items = [q.control.itemText(i) for i in range(q.control.count())]
check("'Varsayılan görüntü kalitesi' with all five choices in the owner's order", q.title.text() == "Varsayılan görüntü kalitesi" and items == ["Otomatik (önerilen)", "Tam (en keskin)", "Yüksek", "Orta", "Düşük (en akıcı)"], str(items))
check("the explanation says what really happens (next opening, own choice kept)", "bir sonraki açılışında" in q.desc.text() and "kendi seçimini korur" in q.desc.text())
chosen = []
for level in ("full", "high", "medium", "low", "auto"):
    choose(q.control, level)
    chosen.append(state["quality"])
check("each of the five can be chosen", chosen == ["full", "high", "medium", "low", "auto"], str(chosen))
mon, ph, pick = (page("general").rows[k] for k in ("monitor", "phone", "which_phone"))
check("the size fields are plain inputs (no little up/down buttons, no Save/Cancel)", isinstance(mon.control, DiagInput) and isinstance(ph.control, DiagInput) and not [b for b in page("general").findChildren(QPushButton) if b.text() in ("Kaydet", "Vazgeç")])
check("the detected size is shown, an empty field means automatic", "27.0" in mon.desc.text() and mon.control.text() == "" and mon.control.placeholderText() == "Otomatik")
check("two phones: one can be picked; the phone in front first, its remembered size in the field; unknown is said", not pick.isHidden() and pick.control.currentData() == "P2" and ph.control.text() == "6.1" and "Algılanamadı" in ph.desc.text(), f"{pick.control.currentData()} {ph.control.text()} {ph.desc.text()}")


def type_in(field, text):
    field.setText(text)
    field.setModified(True)
    field.editingFinished.emit()
    pump(2)


type_in(mon.control, "27,5")
check("a typed size is applied at once (comma accepted)", state["monitor"] == 27.5 and mon.control.text() == "27.5", str(state["monitor"]))
warn = next(x for x in page("general").findChildren(QLabel) if x.objectName() == "warn")
kept = []
for bad_text in ("abc", "500", "0", "-3"):
    type_in(mon.control, bad_text)
    kept.append(state["monitor"])
check("values that are no believable size are not applied, stay in the field and are explained", kept == [27.5] * 4 and not warn.isHidden() and "1 ile 120" in warn.text() and mon.control.text() == "-3", f"{kept} {warn.text()}")
type_in(mon.control, "")
check("an empty field gives the monitor back to automatic; the warning goes", state["monitor"] is None and warn.isHidden())
choose(pick.control, "P1")
check("another phone shows its own values", ph.control.text() == "" and "6.8" in ph.desc.text(), f"{ph.control.text()}|{ph.desc.text()}")
type_in(ph.control, "6.7")
check("... and its size is kept for that phone only", state["phones"] == {"P1": 6.7, "P2": 6.1}, str(state["phones"]))
state["online"] = []
win.refresh()
check("no phone connected: the field rests, no value is claimed, no list", not ph.control.isEnabled() and ph.control.text() == "" and ph.desc.text() == "Bağlı cihaz yok." and pick.isHidden(), f"{ph.desc.text()}|{ph.control.text()}")
state["online"] = ["P1"]
win.refresh()
check("one phone: no list, its field again", ph.control.isEnabled() and pick.isHidden() and ph.control.text() == "6.7", ph.control.text())

# ---- one arrow everywhere
settings_boxes = [b for key in ("general", "files", "updates") for b in page(key).findChildren(QComboBox)]
check("every list and folder field of the settings pages is the shared drop-down", len(settings_boxes) >= 8 and all(isinstance(b, Combo) for b in settings_boxes), str(len(settings_boxes)))
# the original looks take the built-in button away with the window's own sheet; a theme that draws everything gives the window no sheet and leaves the arrow to the field
look = rig.brain.workspace.look
worn = look.mode
bare = []
for mode in (theme.LIGHT, theme.DARK, theme.SYSTEM):
    look.choose(mode)
    pump()
    css = win.styleSheet()
    if not ("QComboBox::drop-down { border: none; background: transparent;" in css and "QComboBox::down-arrow { image: none;" in css):
        bare.append(mode)
check("the built-in button, its background and divider are taken away (only the drawn arrow remains): follow Windows, light, dark", not bare, str(bare))
drawn, plain_drawn = {}, {}
real_arrow = TitaniumStyle._arrow
for mode in (theme.WALNUT, theme.RETRO):
    look.choose(mode)
    pump()
    arrows = []
    TitaniumStyle._arrow = lambda self, *a, _seen=arrows: (_seen.append(1), real_arrow(self, *a))[1]
    try:
        for box in settings_boxes:
            box.grab()
        drawn[mode] = len(arrows)
        plain = QComboBox()                                # the control: the theme does draw its arrow on an ordinary drop-down
        plain.addItem("x")
        plain.resize(160, 32)
        plain.grab()
        plain_drawn[mode] = len(arrows) - drawn[mode]
    finally:
        TitaniumStyle._arrow = real_arrow
check("... and in the themes that draw everything the theme adds no second arrow to these fields (it does to an ordinary one)",
      set(drawn.values()) == {0} and all(plain_drawn.values()) and len(drawn) == 2, f"{drawn} {plain_drawn}")
look.choose(worn)
pump()

# ---- files and recordings
win.select("files")
pump()
check("three cards: screenshots, video recordings, file transfer", heads("files") == ["Ekran görüntüleri", "Video kayıtları", "Dosya aktarımı"] and len(page("files").cards) == 3, str(heads("files")))
fc, vc, pc = (page("files").rows[k].control for k in ("shots", "videos", "pc_folder"))
check("each is a folder field with its Open button", all(isinstance(c, FolderControl) and c.open_btn.text() == "Aç" for c in (fc, vc, pc)))
check("defaults come from Windows: Pictures/Screenshots and Videos", fc.field.currentText() == str(save_places.default_folder(save_places.SHOTS)) and vc.field.currentText() == str(save_places.default_folder(save_places.VIDEOS)))
check("the transfer folder starts at Windows' Downloads", rig.brain.transfer.pc_folder() == windows.downloads_folder(), rig.brain.transfer.pc_folder())
shots_dir, video_dir, drop_dir = (Path(tempfile.mkdtemp(prefix=f"kasa_{n}_")) for n in ("s", "v", "d"))
for control, target in ((fc, shots_dir), (vc, video_dir), (pc, drop_dir)):
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, t=target, **k: str(t))
    control.field.showPopup()
check("three independent choices, kept at once", save_places.folder(save_places.SHOTS) == shots_dir and save_places.folder(save_places.VIDEOS) == video_dir and state["pc"] == str(drop_dir))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
fc.field.showPopup()
check("cancelling changes nothing", save_places.folder(save_places.SHOTS) == shots_dir)
opened = []
real_folder, real_path = save_places.open_folder, save_places.open_path
save_places.open_folder = lambda kind: opened.append(kind) or kind == "shots"
save_places.open_path = lambda p: opened.append(str(p)) or False
for c in (fc, vc, pc):
    c.open_btn.click()
check("each Open opens its own folder; a failure is told", opened == ["shots", "videos", str(drop_dir)] and fc.note.isHidden() and not vc.note.isHidden(), str(opened))
save_places.open_folder, save_places.open_path = real_folder, real_path

# ---- connection
win.select("connection")
pump()
check("Bağlantı: the phones and the three wireless sections are on the one page", heads("connection") == ["Bağlı cihazlar (0)", "QR kod", "Eşleştirme kodu", "Bu ağda"], str(heads("connection")))
page("connection").rows["awake"].control.click()
check("the awake switch is here and applies at once", state["awake"] is True and isinstance(page("connection").rows["awake"].control, Switch))
check("its explanation is the owner's", page("connection").rows["awake"].desc.text() == "Bağlı telefonların ekranlarının otomatik olarak kapanmasını önler. Ekranı manuel olarak kapatmanızı engellemez.")
panel = wireless_made[-1]
from kasamirror.arms.wireless import flows as _flows, panel as _wp  # noqa: E402
_wp.flows.pair_with_qr = lambda pairing, cancel, *a, **k: (cancel.wait(20), _flows.Outcome("cancelled"))[1]      # waits like a real pairing (the stand-in adb has no mDNS, the real one would end at once)
check("the wireless part starts nothing by itself", panel._pairing is None and panel.qr_image.isHidden())
arm.open("connection", "qr")
time.sleep(0.4)
pump(20)
check("QR code asked for from the first screen: Settings opens and the new code is already there (no second button)", panel._pairing is not None and not panel.qr_image.isHidden() and not panel.qr_cancel.isHidden())
panel.cancel_qr()
arm.open("connection", "code")
time.sleep(0.5)
pump(20)
scroll = page("connection")
section = scroll.widget().findChild(type(panel.sections["code"]), "section_code")
top = section.mapTo(scroll.widget(), section.rect().topLeft()).y() - scroll.verticalScrollBar().value()
check("pairing code asked for: its section is brought into view and the address field waits for the cursor", 0 <= top < scroll.viewport().height() and win.focusWidget() is panel.address and panel._pairing is None, f"top {top} of {scroll.viewport().height()}")
scroll.verticalScrollBar().setValue(0)
pump()
panel.changed.emit()
time.sleep(0.5)
pump(20)
devs = scroll.widget().findChild(type(panel.sections["code"]), "section_devices")
top = devs.mapTo(scroll.widget(), devs.rect().topLeft()).y() - scroll.verticalScrollBar().value()
check("after a successful pairing or connection the view goes to the connected phones", -2 <= top < scroll.viewport().height(), f"top {top}")
panel.qr_new.click()
pump()
check("a code appears only when asked", panel._pairing is not None and not panel.qr_image.isHidden() and not panel.qr_cancel.isHidden())
win.select("general")
pump()
check("leaving the page ends the waiting pairing and forgets the secret", panel._pairing is None and panel._cancel.is_set() and panel.qr_image.isHidden())
win.select("connection")
cards = cards_made[-1]
ws = rig.brain.workspace
one = Device("TSTB123456", "device", "SM-S908B", name="S22", kind="phone")
ws.set_devices([one])
pump()
check("a connected phone is a compact card with its real state and the first screen's own action (Yansıt)", list(cards.cards) == [one.serial] and cards.cards[one.serial].status.text() == "Hazır" and cards.cards[one.serial].button.text() == "Yansıt" and cards.cards[one.serial].button.isEnabled() and cards.empty.isHidden())
check("with one phone only the card's own action is there: 'Hepsini yansıt' and 'Çoklu görünüm' mean nothing (as on the first screen)", cards.bar.isHidden())
asked = {"one": [], "all": 0, "multi": 0}
doors = []
ws._from_settings = lambda action: doors.append(action)
cards.open_requested.connect(lambda d: asked["one"].append(d.serial))
cards.open_all_requested.connect(lambda: asked.__setitem__("all", asked["all"] + 1))
cards.open_multi_requested.connect(lambda: asked.__setitem__("multi", asked["multi"] + 1))
cards.cards[one.serial].button.click()
check("the card's Yansıt asks for exactly that phone", asked["one"] == [one.serial] and len(doors) == 1 and callable(doors[0]))
two = Device("TSTB777777", "device", "SM-S938B", name="S25", kind="phone")
ws.set_devices([one, two])
pump()
check("with two ready phones the two shared actions appear, in the first screen's words", not cards.bar.isHidden() and cards.open_all.text() == "Hepsini yansıt" and cards.open_multi.text() == "Çoklu görünüm", f"{cards.open_all.text()} / {cards.open_multi.text()}")
cards.open_all.click()
cards.open_multi.click()
check("'Hepsini yansıt' and 'Çoklu görünüm' ask for what the first screen's buttons ask for", asked["all"] == 1 and asked["multi"] == 1 and len(doors) == 3, "(each goes through the main window's own handler and then brings it to the front)")
cards.set_open({one.serial})
check("a mirrored phone's card says 'Göster' and 'Hepsini yansıt' still counts the other one", cards.cards[one.serial].button.text() == "Göster" and cards.cards[two.serial].button.text() == "Yansıt" and cards.open_all.isEnabled())
cards.set_open({one.serial, two.serial})
check("everything mirrored: 'Hepsini yansıt' has nothing left to do, 'Çoklu görünüm' still shows them together", not cards.open_all.isEnabled() and cards.open_multi.isEnabled())
cards.set_open(set())
ws.set_devices([one])
pump()
off = Device("192.168.1.9:40000", "offline")
ws.set_devices([one, off])
pump()
check("a Wi-Fi connection that was offline from the start has no card", len(cards.cards) == 1 and off.serial not in cards.cards, str(sorted(cards.cards)))
ws.set_devices([one, Device(off.serial, "device", name="Wi-Fi phone", kind="phone")])
pump()
ws.set_devices([one, off])
pump()
check("an offline wireless phone says so (never shown as connected); the list follows live", len(cards.cards) == 2 and "Çevrimdışı" in cards.cards[off.serial].status.text(), cards.cards[off.serial].status.text())
both = Device("TSTB123456", "device", "SM-S908B", name="S22", kind="phone", via=("192.168.1.9:40000",))
ws.set_devices([both])
pump()
check("a phone on cable and Wi-Fi is one card that says both", len(cards.cards) == 1 and "USB ve Wi-Fi" in cards.cards[both.serial].detail.text())
ws.set_devices([])
pump()
check("no phone: a plain sentence, no card", not cards.cards and not cards.empty.isHidden() and cards.empty.text() == "Bağlı cihaz yok.")
check("no phone was opened for mirroring by any of this", rig.brain._phones == {})

# ---- updates
win.select("updates")
pump()
r = page("updates").rows
check("daily by default: frequency and time; no day", [r["frequency"].control.itemText(i) for i in range(r["frequency"].control.count())] == ["Günlük", "Haftalık"] and r["weekday"].isHidden() and r["time"].control.currentData() == "12:00")
choose(r["frequency"].control, "weekly")
check("weekly: the day can be chosen (Turkish day names)", state["schedule"][0] == "weekly" and not r["weekday"].isHidden() and r["weekday"].control.itemText(0) == "Pazartesi" and r["weekday"].control.count() == 7, r["weekday"].control.itemText(0))
choose(r["weekday"].control, 4)
choose(r["time"].control, "18:30")
check("day and time are kept at once", state["schedule"] == ("weekly", 4, "18:30"), str(state["schedule"]))
r["auto"].control.click()
check("automatic check off: the schedule fields rest and keep their values", state["auto"] is False and not r["frequency"].isEnabled() and not r["time"].isEnabled() and not r["weekday"].isEnabled() and state["schedule"] == ("weekly", 4, "18:30"))
r["auto"].control.click()
check("on again: they work again", state["auto"] is True and r["frequency"].isEnabled())
last = r["last"].control
check("never checked: it says so", last.text() == "Henüz kontrol edilmedi.", last.text())
when = QDateTime.currentDateTime().toSecsSinceEpoch()
stamp = QLocale("tr").toString(QDateTime.fromSecsSinceEpoch(when), QLocale.FormatType.ShortFormat)
for status, version, words in (("current", "", "Güncel"), ("update", "9.9.9", "9.9.9 yayımlandı"), ("failed", "", "tamamlanamadı")):
    state["last"] = (when, status, version)
    win.refresh()
    check(f"last check '{status}': the time and the real result", stamp in last.text() and words in last.text() and (status == "current" or "Güncel" not in last.text()), last.text())
button = r["check"].control.findChildren(QPushButton)[0]
button.click()
check("'Şimdi kontrol et' asks for a check", "check" in calls and button.text() == "Şimdi kontrol et")
check("no 'about once a day' wording and no monthly choice", "yaklaşık" not in r["auto"].desc.text() and r["frequency"].control.count() == 2)

# ---- about (accepted by the owner: unchanged)
lines = [x.text() for x in page("about").findChildren(QLabel) if x.text()]
check("Hakkında is as accepted", lines[lines.index("KASA Mirror"):][:6] == ["KASA Mirror", "Sürüm 1.0.0", "Geliştirici: Emre Doğan", "© 2026 KASA Family Apps", "Lisans: GPL-3.0-or-later", "İletişim: kasafamilyapps@gmail.com"], str(lines))
for key in ("privacy", "licences"):
    page("about").rows[key].control.findChildren(QPushButton)[0].click()
check("privacy and licences open", calls[-2:] == ["privacy", "licences"])

# ---- elsewhere changes, languages and width, theme
state["lock"], state["quality"] = True, "medium"
win.hide()
win.show()
pump()
check("a value changed elsewhere shows when the window is shown again", page("general").rows["lock"].control.isChecked() and page("general").rows["quality"].control.currentData() == "medium")
too_wide = []
for code in CODES:
    state["lang"] = code
    texts.changed.emit()
    for width in (380, 520, 860):
        win.resize(width, 600)
        for key, (_i, p) in win.pages.items():
            win.select(key)
            pump(8)                        # (the layout is finished: after a change of theme it takes one pass more than 4; a page that is really too wide stays so)
            if p.horizontalScrollBar().maximum() > 0:
                too_wide.append((code, width, key, p.horizontalScrollBar().maximum()))
check("nothing needs a sideways scroll in any language, from 380 pixels up", not too_wide, str(too_wide[:6]))
state["lang"] = "tr"
texts.changed.emit()
seen = []
for mode in (theme.LIGHT, theme.DARK, theme.WALNUT, theme.RETRO, theme.SYSTEM, theme.LIGHT):
    look.choose(mode)
    pump()
    original = mode not in (theme.WALNUT, theme.RETRO)
    seen.append((mode, win.styleSheet(), win.styleSheet() == (slook.sheet() if original else "")))
check("the theme is followed while open", all(right for _m, _css, right in seen) and seen[0][1] != seen[1][1] and seen[-1][1] == seen[0][1],
      str([(m, len(css), right) for m, css, right in seen]))
look.choose(worn)
pump()

# ---- the Store copy's update page: no switch, schedule or last result of ours, one line and the button
from dataclasses import replace  # noqa: E402
from kasamirror.arms.settings import pages as _pages  # noqa: E402
stored = _pages._updates(replace(hooks, update_auto_get=None, update_auto_set=None, update_schedule_get=None, update_schedule_set=None, update_last=None))
stored.retranslate()
words = [x.text() for x in stored.findChildren(QLabel)]
calls.clear()
stored.findChildren(QPushButton)[0].click()
check("a Store copy offers only the check that opens the Store, and says where updates come from", set(stored.rows) == {"check"} and len(stored.findChildren(QPushButton)) == 1
      and not stored.findChildren(Switch) and not stored.findChildren(QComboBox) and catalog.load(state["lang"])["settings.updates_store"] in words and calls == ["check"], f"{set(stored.rows)} {words} {calls}")
keys_store = [k for k, _i, _p in _pages.build_pages(replace(hooks, update_auto_get=None, update_auto_set=None, update_schedule_get=None, update_schedule_set=None, update_last=None))]
check("... and a Store copy keeps the Updates category in its place", keys_store == ["general", "files", "connection", "updates", "about"], str(keys_store))
from kasamirror.arms.updates import channel as _channel  # noqa: E402
_real_channel = _channel.install_channel
_channel.install_channel = lambda: "store"
store_hooks = rig.brain._settings_hooks()
_channel.install_channel = _real_channel
own_hooks = rig.brain._settings_hooks()
check("the brain hands a Store copy no update switch or schedule, and a Setup copy all of them",
      (store_hooks.update_auto_get, store_hooks.update_schedule_get, store_hooks.update_last) == (None, None, None) and store_hooks.update_check is not None
      and None not in (own_hooks.update_auto_get, own_hooks.update_schedule_get, own_hooks.update_last))

# ---- texts
need = ["settings.updates_store", "settings.cat.files_records", "settings.grp.videos", "settings.default_quality", "settings.quality_desc", "settings.size_desc", "settings.size_invalid", "settings.which_phone", "settings.devices", "settings.no_devices", "wifi.qr_start",
        "settings.frequency", "settings.daily", "settings.weekly", "settings.day", "settings.time", "settings.last_check", "settings.last_never", "settings.last_current", "settings.last_found", "settings.last_failed", "settings.updates_desc", "awake.tip"]
check("the new texts exist in all 15 languages", all(catalog.load(c).get(k) for c in CODES for k in need), str([(c, k) for c in CODES for k in need if not catalog.load(c).get(k)][:4]))
check("their placeholders survive", all("{time}" in catalog.load(c)[k] for c in CODES for k in ("settings.last_current", "settings.last_found", "settings.last_failed")) and all("{version}" in catalog.load(c)["settings.last_found"] and "{min}" in catalog.load(c)["settings.size_invalid"] for c in CODES))
gone = ("settings.cat.capture_video", "size.save", "size.cancel", "size.hint", "size.no_phone", "wifi.close", "wifi.title", "settings.wireless_desc")
check("the texts of the removed windows are gone", all(k not in catalog.load(c) for c in CODES for k in gone))
win.close()

# ---- the real brain
texts.install(lambda key, **v: catalog.load("tr").get(key, key).format(**v))
brain = rig.brain
opened_at = []
brain.settings.open = lambda p="general", part="": opened_at.append((p, part))
bar = {a.text().replace("&", ""): a.menu() for a in brain.workspace.window.menuBar().actions()}
brain.workspace.settings_requested.disconnect()
brain.workspace.settings_requested.connect(brain.settings.open)
next(a for a in bar["Ayarlar"].actions() if a.text() == "Ayarlar…").trigger()
check("the menu bar has four menus and Ayarlar holds only the Settings window", list(bar) == ["Görünüm", "Yakalama", "Dosyalar", "Ayarlar"] and [a.text() for a in bar["Ayarlar"].actions()] == ["Ayarlar…"] and opened_at == [("general", "")], f"{list(bar)} {opened_at}")
h = brain._settings_hooks()
check("the real hooks are the arms' own", [v for v, _k in h.quality_choices] == ["auto", "full", "high", "medium", "low"] and h.wireless_panel == brain.wireless.panel and h.update_schedule_get()[0] in ("daily", "weekly") and h.awake_get() is False)
kept = []
for level in ("high", "medium", "low", "full", "auto"):
    h.quality_set(level)
    kept.append(brain.viewer.default_level())
check("every one of the five is really kept as the default", kept == ["high", "medium", "low", "full", "auto"], str(kept))
h.quality_set("medium")
device_prefs.put("OWN-PHONE", quality.PREF, "low")
check("a phone without its own choice gets the default, one with its own keeps its own", quality.saved_level("NEW-PHONE") == "medium" and quality.saved_level("OWN-PHONE") == "low")
now = h.screen_sizes()
check("the real size hook reports the monitor, and no phone when none is connected", now["monitor"]["name"] and now["phones"] == [])
brain.workspace.set_devices([Device("TSTB123456", "device", "SM-S908B", name="S22", kind="phone", panels=((1440, 3088, 500.0, 500.0),))])
found = h.screen_sizes()["phones"]
check("a connected (not mirrored) phone: its size is detected from what it reports", len(found) == 1 and found[0]["detected"] and 6.4 < found[0]["detected"] < 7.2, str(found))
h.phone_diag_set("TSTB123456", 6.5)
h.monitor_diag_set(now["monitor"]["name"], 24.0)
now = h.screen_sizes()
check("typed sizes are kept per phone and per monitor by the workspace arm", now["phones"][0]["value"] == 6.5 and now["monitor"]["value"] == 24.0)


class FakeTab:
    def __init__(self):
        self.act = QAction("x")
        self.act.setCheckable(True)
        self.act.setChecked(True)

    def action_map(self):
        return {"fit.lock": self.act}


tab_a, tab_b = FakeTab(), FakeTab()
brain.workspace.window._tabs_by_serial = {"A": tab_a, "B": tab_b}
saved = []
brain.workspace.window.set_phone_option("fit.lock", False, saved.append)
check("a window option set in Settings is saved and every open phone's menu entry follows", saved == [False] and not tab_a.act.isChecked() and not tab_b.act.isChecked())
brain.workspace.window._tabs_by_serial = {}
# ---- the device cards at a large Windows text size (the state and the action are never cut; they stack when the card is too narrow for both)
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication as _QApp  # noqa: E402
big = _QApp.font()
_normal = QFont(big)
big.setPointSizeF(big.pointSizeF() * 1.6)
_QApp.setFont(big)
long_a = Device("TSTB555551", "device", "SM-S908B", name="Galaxy S22 Ultra", kind="phone")
long_b = Device("192.168.0.31:40000", "device", "SM-S938B", name="Emre Dogan'in cok uzun adli Galaxy S25 Ultra telefonu", kind="phone")
rig.brain.language.choose("ru")                                                      # (the longest words of the 15)
pump(8)
cards_big = rig.brain.workspace.device_cards()
cards_big.resize(480, 400)
cards_big.set_devices([long_a, long_b])
cards_big.show()
pump(12)
bad = []
for width in (480, 360, 300):
    cards_big.resize(width, 400)
    pump(12)
    for card in cards_big.cards.values():
        s_, b_ = card.status, card.button
        sg, bg = s_.geometry(), b_.geometry()
        inside = sg.left() >= 0 and bg.right() <= card.width() and sg.right() <= card.width() and bg.left() >= 0
        apart = sg.right() < bg.left() or sg.bottom() < bg.top() or bg.right() < sg.left() or bg.bottom() < sg.top()
        shown = s_.width() >= s_.sizeHint().width() and b_.width() >= b_.sizeHint().width()
        stacked = card._foot.direction() == card._foot.Direction.TopToBottom
        if (card.width() >= card.needed_width()) == stacked:                      # side by side exactly when both fit, one under the other when they do not
            bad.append((width, card.device.serial[:6], "direction", card.width(), card.needed_width()))
        if not (inside and apart and shown):
            bad.append((width, card.device.serial[:6], sg.getRect(), bg.getRect(), card.width()))
check("device cards at a large text size: the state and the action are whole, inside the card and never on top of each other (480/360/300 px)", not bad, str(bad[:2]))
_QApp.setFont(_normal)
rig.brain.language.choose("tr")
cards_big.close()
brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
time.sleep(0.5)                        # the last worker threads finish before the interpreter goes
os._exit(1 if fails else 0)
