# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Multi view lines, immediate selection frame, the five menus and the two per-phone settings (COKLU-MENU-POLISH-01):  python tools/menupolishtest.py
(no phone: made-up pictures and a made-up connection; nothing is connected to)."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtCore import QEvent, QObject, Qt, Signal  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.audio import AudioFeature  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.transfer import defaults  # noqa: E402
from kasamirror.arms.workspace import menus  # noqa: E402
from kasamirror.arms.workspace.multi_view import Cell, MultiView  # noqa: E402
from kasamirror.host import device_prefs  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

rig = Rig()
app, brain, win = rig.app, rig.brain, rig.window
brain.workspace.apply_look(app)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(seconds=0.2):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


class FakeTab(QWidget):
    def __init__(self, serial):
        super().__init__()
        self.device = Device(serial, "device", "SM-X", name=serial)
        self.canvas = QWidget(self)
        self.fit = type("F", (), {"peers": None})()

    def set_embedded(self, on, active):
        pass


class Paints(QObject):
    def __init__(self):
        super().__init__()
        self.count = 0

    def eventFilter(self, _o, e):
        if e.type() == QEvent.Type.Paint:
            self.count += 1
        return False


view = MultiView()
view.resize(900, 600)
for serial in ("PHONE-1", "PHONE-2", "PHONE-3", "PHONE-4"):
    view.add_tab(FakeTab(serial))
view.show()
pump(0.4)
rects = [view._cells[s].geometry() for s in view.serials()]
from kasamirror.arms.workspace import theme  # noqa: E402
from PySide6.QtWidgets import QTabWidget  # noqa: E402


def lum(c):
    f = lambda v: v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c.red()) + 0.7152 * f(c.green()) + 0.0722 * f(c.blue())


def contrast(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


host = QTabWidget()                                  # the multi view sits in a tab widget: its ground is what the lines must stand out from
bad, seen = [], 0
look = brain.workspace.look
for count in (2, 3, 4, 5, 6, 9):
    probe = MultiView()
    for n in range(count):
        probe.add_tab(FakeTab(f"SEP-{count}-{n}"))
    host.addTab(probe, str(count))
    host.setCurrentWidget(probe)
    for size in ((900, 640), (420, 900), (1500, 480)):
        host.resize(*size)
        host.show()
        for mode in ("dark", "light"):
            look.choose(mode)
            pump(0.15)
            shot = host.grab().toImage()
            r = shot.devicePixelRatio()
            found = probe.separators()
            if not found:
                bad.append((count, size, mode, "no lines"))
            for line in found:
                mid = probe.mapTo(host, (line.p1() + line.p2()) / 2)
                ox, oy = (2, 0) if line.dx() == 0 else (0, 2)
                on = shot.pixelColor(int(mid.x() * r), int(mid.y() * r))
                ground = shot.pixelColor(int((mid.x() + ox) * r), int((mid.y() + oy) * r))
                seen += 1
                if contrast(on, ground) < 1.8 or max(on.red(), on.green(), on.blue()) - min(on.red(), on.green(), on.blue()) > 12:
                    bad.append((count, size, mode, on.name(), ground.name()))
    host.removeTab(0)
check("the lines really show on screen: neutral, clearly apart from the ground, 2 to 9 phones, three shapes, dark and light", seen > 50 and not bad, f"{seen} lines checked; {bad[:5]}")
look.choose("dark")
host.close()
lines = view.separators()
check("thin lines in the gaps between the phones, inside the gaps only", lines and all(not any(r.contains(l.p1()) or r.contains(l.p2()) for r in rects) for l in lines), str(len(lines)))
view.resize(420, 900)
pump(0.3)
tall = view.separators()
view.resize(1600, 500)
pump(0.3)
wide = view.separators()
check("both directions: side-by-side layouts get vertical lines, stacked ones horizontal", any(l.dx() == 0 for l in wide) and any(l.dy() == 0 for l in tall + wide + lines), f"{[(l.dx(), l.dy()) for l in wide][:3]}")
before = [view._cells[s].geometry() for s in view.serials()]
view.repaint()
check("the lines take no room from the pictures (cell places are the layout's own)", before == [view._cells[s].geometry() for s in view.serials()])
view.focus("PHONE-2")
pump(0.2)
check("one phone focused: no lines", view.separators() == [])
view.focus(None)
view.resize(900, 600)
pump(0.3)
cell = view._cells["PHONE-3"]
watch = Paints()
cell.installEventFilter(watch)
pump(0.3)
watch.count = 0
view.select("PHONE-3")
app.processEvents()
app.processEvents()
check("selecting repaints the frame at once, without anything from the phone", watch.count >= 1 and cell.property("selected") is True, str(watch.count))
other = view._cells["PHONE-1"]
watch2 = Paints()
other.installEventFilter(watch2)
view.select("PHONE-1")
app.processEvents()
app.processEvents()
check("... both the new and the old frame", watch2.count >= 1 and watch.count >= 2 and cell.property("selected") is False, f"{watch.count} {watch2.count}")
from PySide6.QtTest import QTest  # noqa: E402

target = view._cells["PHONE-4"].tab.canvas
got = []


class Press(QObject):
    def eventFilter(self, _o, e):
        if e.type() == QEvent.Type.MouseButtonPress:
            got.append(1)
        return False


press = Press()
target.installEventFilter(press)
QTest.mouseClick(target, Qt.MouseButton.LeftButton)
pump(0.1)
check("the first touch selects the phone and still reaches its picture", view.selected == "PHONE-4" and got == [1], f"{view.selected} {got}")
view.close()

# ---- the names above the phones stay readable through a change of theme
from PySide6.QtGui import QPalette  # noqa: E402


def header_contrast(multi, host_widget):
    """For every phone's header: how far the strongest pixel of the name and of the close icon stands from the strip it is drawn on."""
    shot = host_widget.grab().toImage()
    r = shot.devicePixelRatio()
    worst = []
    for cell in multi._cells.values():
        for widget in (cell.header.label, cell.header.close_button):
            origin = widget.mapTo(host_widget, widget.rect().topLeft())
            width = min(widget.width(), 90)
            pixels = [shot.pixelColor(int((origin.x() + x) * r), int((origin.y() + y) * r)) for x in range(width) for y in range(2, widget.height() - 2)]
            ground = max(set(p.name() for p in pixels), key=[p.name() for p in pixels].count)
            from PySide6.QtGui import QColor
            worst.append(max(contrast(p, QColor(ground)) for p in pixels))
    return min(worst)


themed = MultiView()
for n in range(3):
    themed.add_tab(FakeTab(f"THEME-{n}"))
holder = QTabWidget()
holder.addTab(themed, "x")
holder.resize(900, 640)
look.choose("dark")
holder.show()
pump(0.3)
readings = [("dark", header_contrast(themed, holder))]
for mode in ("light", "dark", "light"):
    look.choose(mode)
    pump(0.3)
    readings.append((mode, header_contrast(themed, holder)))
check("the phone names and header buttons are readable in each theme, also after switching while the view is open", all(v >= 4.5 for _m, v in readings), str([(m, round(v, 1)) for m, v in readings]))
themed.select("THEME-2")
app.processEvents()
check("the turquoise selection frame is as before after a change of theme", themed._cells["THEME-2"].property("selected") is True and "palette(highlight)" in themed.styleSheet())
look.choose("dark")
holder.close()

# ---- the menus
from PySide6.QtWidgets import QApplication, QMenuBar, QWidgetAction  # noqa: E402

bar = {a.text().replace("&", ""): a.menu() for a in win.menuBar().actions()}
check("five menus: Görünüm, Cihaz, Yakalama, Dosyalar, Ayarlar", list(bar) == ["Görünüm", "Cihaz", "Yakalama", "Dosyalar", "Ayarlar"], str(list(bar)))


def words(menu):
    out = []
    for a in menu.actions():
        if a.isSeparator():
            continue
        out.append(a.defaultWidget().label.text() if isinstance(a, QWidgetAction) and hasattr(a.defaultWidget(), "label") else a.text())
    return [w for w in out if w]


def sub_of(key, name):
    return next(a.menu() for a in win._menus.menus[key].actions() if a.menu() and (a.menu().objectName() == name or a.text() == name))


expected = {
    "view": ["Ekrana sığdır", "Tam ekran", "Yakınlaştırma", "Görüntü kalitesi", "Görüntüyü döndür", "Çoklu görünüm", "Seçili cihaza odaklan", "Yerleşimi otomatiğe sıfırla", "Çoklu görünüm düzeni", "KASA Kontrol Merkezi'ni otomatik göster", "Ayrı pencerede aç", "Tümünü ayrı pencerelerde yansıt", "Çerçevesiz görünüm", "Pencere oranını kilitle", "Kaydırma yardımını göster", "Manyetik yapışma", "Manyetik pencere efektleri", "Gerçek ekran ölçüsü"],
    "device": ["Cihazlar", "Kablosuz bağla", "Cihaz listesini yenile", "Telefon sesi bu bilgisayarda", "Ses seviyesi", "Ekranı aç/kapat", "Telefon ekranı karanlık", "Cihazı döndür", "Telefon panosunu bilgisayara kopyala", "Telefon ekranını uyanık tut", "Cihaz bağlantı ayarları…", "Sekmeyi kapat"],
    "capture": ["Ekran görüntüsü al", "Bölge görüntüsü al", "Kaydı başlat", "Kaydı durdur", "Tüm telefonların ekran görüntüsü", "Tüm telefonları kaydet", "Ekran görüntüleri", "Video kayıtları"],
    "files": ["Dosya aktarımı…", "Bu telefondan dosya seç…", "Bu telefona dosya gönder…", "Bu bilgisayardaki klasör", "Telefondaki bırakma klasörü"],
    "settings": ["Tüm ayarlar…", "Dil", "Tema", "Yazı boyutu", "Genel görüntü kalitesi", "Yapay zekâ ajanları…", "Güncellemeler", "Tercihleri varsayılana döndür…", "Hakkında"],
}
for key, want in expected.items():
    have = words(win._menus.menus[key])
    ok = len(have) >= len(want) and all(h.startswith(w) for h, w in zip(have, want))
    check(f"menu '{key}' holds the approved entries in the approved order", ok, str(have))
check("quality keeps its five choices and has the general setting", len([a for a in sub_of("view", "Görüntü kalitesi").actions() if not a.isSeparator()]) == 6)
check("every choice is there: 15 languages, 5 themes, the default quality", len(sub_of("settings", "language").actions()) == 15 and len(sub_of("settings", "theme").actions()) == 5 and len(sub_of("settings", "default.quality").actions()) == 5)

# the menu and Settings read and write the same values
brain.settings.open("general")
pump(0.3)
general = brain.settings._window.pages["general"][1]


def pick(key, name, value):
    win._menus._build(key)
    next(a for a in sub_of(key, name).actions() if a.objectName() == value).trigger()
    pump(0.3)


pick("settings", "theme", "light")
check("a theme chosen in the menu: Settings shows it at once", brain.workspace.theme_mode() == "light" and general.rows["theme"].control.currentData() == "light")
pick("settings", "default.quality", "low")
check("the default quality chosen in the menu: Settings shows it", general.rows["quality"].control.currentData() == "low")
brain.workspace.set_scroll_hint(False)
win._menus._build("view")
hint = next(a for a in win._menus.menus["view"].actions() if a.objectName() == "scrollhint.menu")
check("a switch set in Settings shows in the menu", hint.isCheckable() and not hint.isChecked())
hint.trigger()
pump(0.2)
check("... and set in the menu shows in Settings", brain.workspace.scroll_hint() and general.rows["scroll"].control.isChecked())
win._menus._build("settings")
row = next(a.defaultWidget() for a in win._menus.menus["settings"].actions() if a.objectName() == "text.size")
before = brain.workspace.text_size()
row.plus.click()
pump(0.4)
check("the text size row steps the real setting and shows it", brain.workspace.text_size() > before and row.value.text() == f"{brain.workspace.text_size()} %" and general.rows["textsize"].control.currentData() == brain.workspace.text_size())
row.minus.click()
pump(0.4)
brain.settings._window.close()

check("menu words are 11 pt (times the chosen text size) in the bar and the menus", round(QApplication.font("QMenu").pointSizeF()) == 11 and round(win.menuBar().font().pointSizeF()) == 11, f"{QApplication.font('QMenu').pointSizeF()} {win.menuBar().font().pointSizeF()}")
for mode in ("walnut", "retro", "light", "dark", "system"):
    brain.workspace.set_theme(mode)
    pump(0.2)
    low = []
    top = win.menuBar()
    if round(QApplication.font("QMenu").pointSizeF()) != 11 or round(top.font().pointSizeF()) != 11:
        low.append(("font", QApplication.font("QMenu").pointSizeF(), top.font().pointSizeF()))
    if any(top.actionGeometry(a).height() < 30 for a in top.actions()):
        low.append(("bar", [top.actionGeometry(a).height() for a in top.actions()]))
    for key, menu in win._menus.menus.items():
        menu.popup(win.mapToGlobal(win.rect().topLeft()))
        pump(0.1)
        if round(menu.font().pointSizeF()) != 11:
            low.append((key, "font", menu.font().pointSizeF()))
        low += [(key, a.text(), menu.actionGeometry(a).height()) for a in menu.actions() if not a.isSeparator() and menu.actionGeometry(a).height() < 30]
        menu.hide()
    check(f"{mode}: the bar and every row are at least 30 px high", not low, str(low[:4]))
brain.workspace.set_theme("dark")


class Tab:
    def __init__(self):
        self.device = Device("MENUPHONE", "device", "X", name="X")
        self.fit = type("F", (), {"refresh_options": lambda self: None})()
        self.pressed = []
        self.acts = {k: QAction(k) for k in ("fit.lock", "scrollhint.menu", "audio.toggle", "nav.power", "nav.vol_down", "nav.vol_up")}
        for k in ("nav.vol_down", "nav.vol_up"):
            self.acts[k].triggered.connect(lambda _c=False, k=k: self.pressed.append(k))

    def action_map(self):
        return self.acts

    def menu_entries(self, group):
        return []


win._menus._zoom_action = lambda menu: QAction("zoom", menu)        # (the zoom row itself belongs to a real phone tab)
phone = Tab()
win._menus.set_tab(phone)
volume = next(a.defaultWidget() for a in win._menus.menus["device"].actions() if a.objectName() == "volume")
volume.plus.click()
volume.minus.click()
check("the volume line presses the phone's own volume keys (the sound switch is a separate entry)", phone.pressed == ["nav.vol_up", "nav.vol_down"] and phone.acts["audio.toggle"] in win._menus.menus["device"].actions() and not phone.acts["audio.toggle"].isChecked())
win._menus.set_tab(None)
opener = win._menus._globals["settings.open"]
check("Ctrl+, still opens Settings, Ctrl+W still closes the tab", opener.shortcut().toString() == "Ctrl+," and opener in win.actions() and win._close_act.shortcut().toString() == "Ctrl+W" and win._close_act in win._menus.menus["device"].actions())

float_menu_bar = QMenuBar()
own = menus.ActionMenus(float_menu_bar, QWidget(), files=lambda *a: None, settings=lambda *a: None)
own.set_tab(None)
own_texts = [a.text() for m in own.menus.values() for a in m.actions()]
check("a phone's own window: the same five menus without the entries that belong to the main window", list(own.menus) == ["view", "device", "capture", "files", "settings"] and not any(t in own_texts for t in ("Ayrı pencerede aç", "Çoklu görünüm", "Cihazlar", "Sekmeyi kapat")), str(own_texts[:12]))
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
clash = []
for code in codes:
    brain.language.choose(code)
    letters = [t[t.index("&") + 1].upper() for t in menus.titles([k for _, k in menus.GROUPS]) if "&" in t]
    if len(letters) != len(set(letters)) or set(letters) & menus.SHORTCUT_LETTERS:
        clash.append((code, letters))
check("no menu letter repeats or collides with a shortcut in any language", not clash, str(clash))
brain.language.choose("tr")

# ---- phone sound and drop folder in Settings
opened = []
brain.link.open = lambda device: opened.append(device)
brain.workspace.set_devices([Device("SOUNDPHONE1", "device", "A", name="Telefon A"), Device("SOUNDPHONE2", "device", "B", name="Telefon B")])
brain.devices.devices_changed.disconnect() if False else None
device_prefs.put("SOUNDPHONE2", "audio", "off")
device_prefs.put("SOUNDPHONE2", "transfer_folder", "/sdcard/DCIM")
brain.settings.open("general")
pump(0.3)
page = brain.settings._window.pages["general"][1]
check("the sound setting is no longer under Bağlantı", "sound" not in brain.settings._window.pages["connection"][1].rows and "sound_phone" not in brain.settings._window.pages["connection"][1].rows)
from PySide6.QtWidgets import QLabel  # noqa: E402
heads = [x.text() for x in page.findChildren(QLabel) if x.objectName() == "grouptitle"]
check("Genel: a card of its own under the heading 'Ses', after the picture card (and then only the reset card, 'Varsayılanlar')", heads[-3:] == ["Görüntü", "Ses", "Varsayılanlar"], str(heads))
pick, sound = page.rows["sound_phone"].control, page.rows["sound"].control
check("Genel > Ses: choose a phone and 'Telefon sesi bu bilgisayarda'", [pick.itemText(i) for i in range(pick.count())] == ["Telefon A", "Telefon B"] and sound.isChecked() and page.rows["sound"].title.text() == "Telefon sesi bu bilgisayarda")
pick.setCurrentIndex(1)
pick.activated.emit(1)
check("each phone has its own kept choice", not sound.isChecked())
sound.click()
check("switching it is kept for that phone only", device_prefs.get("SOUNDPHONE2", "audio") == "on" and device_prefs.get("SOUNDPHONE1", "audio", "on") == "on")


class Link(QObject):
    audio_state = Signal(int, int)
    stopped = Signal(str)
    serial = "SOUNDPHONE2"

    def subscribe(self, *a):
        pass

    def request_audio(self, *a):
        pass


class Player:
    def start(self):
        return True

    def stop(self):
        pass


feature = AudioFeature(Link(), lambda: False, player=Player(), on_changed=brain.audio.changed.emit)
button = QAction("speaker")
button.setCheckable(True)
button.setChecked(True)
button.toggled.connect(feature.set_enabled)


class Open:
    canvas = type("C", (), {"rotated_native_size": lambda self: (0, 0)})()

    device = Device("SOUNDPHONE2", "device", "B", name="Telefon B")

    def action_map(self):
        return {"audio.toggle": button}


win._tabs_by_serial["SOUNDPHONE2"] = Open()
sound.click()
pump(0.1)
check("the switch moves the toolbar speaker of an open phone at once", not button.isChecked() and not feature.enabled and device_prefs.get("SOUNDPHONE2", "audio") == "off")
button.setChecked(True)
pump(0.1)
check("... and the speaker button moves the switch at once", sound.isChecked() and device_prefs.get("SOUNDPHONE2", "audio") == "on")
win._tabs_by_serial.pop("SOUNDPHONE2")
brain.settings.open("files", "transfer")
pump(0.3)
page = brain.settings._window.pages["files"][1]
pick, field = page.rows["folder_phone"].control, page.rows["phone_folder"].control
check("Dosyalar: the phone's drop folder, Downloads unless chosen; a kept folder is shown", field.currentText() == "/sdcard/Download" and (pick.setCurrentIndex(1), pick.activated.emit(1), field.currentText())[2] == "/sdcard/DCIM", field.currentText())
defaults.set_default_folder("SOUNDPHONE2", "/sdcard/Movies")
pump(0.1)
check("a folder chosen in the file window shows in Settings at once", field.currentText() == "/sdcard/Movies", field.currentText())
asked = []
brain.transfer.choose_phone_folder = lambda *a: asked.append(a) or False
check("the untouched phone keeps Downloads", brain.transfer.phone_folder("SOUNDPHONE1") == "/sdcard/Download")
brain.workspace.set_devices([])
brain.settings.refresh()
pump(0.1)
check("no phone: the rows rest and say so; nothing was connected to", not pick.isEnabled() and not field.isEnabled() and field.currentText() == "" and page.rows["folder_phone"].desc.text() == "Bağlı cihaz yok." and opened == [])
need = ["settings.grp.sound", "settings.phone_drop", "xfer.choose_folder_title", "xfer.choose_this"]
check("the new texts are in all 15 languages", all(catalog.load(c).get(k) for c in codes for k in need))
brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
time.sleep(0.4)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
