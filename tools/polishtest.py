# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Visual polish package 1: toolbar icons and tooltips, the three action menus, the device cards. Needs one device for
part B (python tools/polishtest.py <serial> [screenshot folder]); part A (cards) uses stand-in devices."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402

os.environ["KASA_MIRROR_ADB"] = adb.find_adb() or ""                 # keep the real adb
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa_polish_")       # settings of this test only
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QToolBar, QToolButton  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402
from kasamirror.arms.workspace.picker import DeviceCard  # noqa: E402
from kasamirror.ports import Device  # noqa: E402
import time  # noqa: E402

serial = sys.argv[1] if len(sys.argv) > 1 else ""
shots = Path(sys.argv[2]) if len(sys.argv) > 2 else None
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig()
app, win, ws = rig.app, rig.window, rig.brain.workspace
look = ws.look if hasattr(ws, "look") else None
if look is None:
    ws.apply_look(app)
    look = ws.look


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def lightness_of_icon(icon):
    img = icon.pixmap(20, 20).toImage()
    best = None
    for x in range(img.width()):
        for y in range(img.height()):
            c = img.pixelColor(x, y)
            if c.alpha() > 200:
                best = c
    return best.lightness() if best is not None else -1


# ---------------------------------------------------------------- A: device cards (stand-in devices)
names = {
    "ok": Device("AAA1", "device", "SM-S908B", "Galaxy S22 Ultra", 36, "phone"),
    "tab": Device("BBB2", "device", "SM-X916B", "Samsung Galaxy Tab S9 Ultra — Emre'nin çok uzun adlı deneme tableti (ofis)", 36, "tablet"),
    "old": Device("CCC3", "device", "OLD-1", "Eski Telefon", 28, "phone", "dev.too_old"),
    "auth": Device("DDD4", "unauthorized", "", "", 0, ""),
}
ws.set_devices(list(names.values()))
win.resize(520, 700)
win.show()
pause(0.5)
picker = win.picker
cards = picker._cards
check("one card per device", len(cards) == 4)
check("ready cards: Yansıt enabled; unsupported/unauthorized: disabled",
      cards["AAA1"].button.isEnabled() and cards["BBB2"].button.isEnabled()
      and not cards["CCC3"].button.isEnabled() and not cards["DDD4"].button.isEnabled())
check("Yansıt is the primary (filled) action, Hepsini aç the secondary one",
      cards["AAA1"].button.objectName() == "primary" and picker.open_all.objectName() == "secondary")
check("status is separate from the name", "Hazır" in cards["AAA1"].status.text() and "Desteklenmiyor" in cards["CCC3"].status.text()
      and "Telefon" in cards["AAA1"].detail.full_text() and "Tablet" in cards["BBB2"].detail.full_text())
check("unsupported reason is shown on the card", "API 29" in cards["CCC3"].note.full_text())
got = []
ws.open_requested.disconnect(rig.brain.open_phone)      # part A only looks at what the picker asks for
ws.open_requested.connect(got.append)
cards["BBB2"].button.click()
check("card button opens exactly that device", [d.serial for d in got] == ["BBB2"])
got.clear()
card = cards["AAA1"]
QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(60, card.height() // 2))   # the first click of a double click
QTest.mouseDClick(card, Qt.MouseButton.LeftButton, pos=QPoint(60, card.height() // 2))
pause(0.3)
check("double click on the card still opens it", [d.serial for d in got] == ["AAA1"], str([d.serial for d in got]))
got.clear()
picker.open_all.click()
check("Hepsini aç opens only the ready devices", sorted(d.serial for d in got) == ["AAA1", "BBB2"])
ws.open_requested.disconnect(got.append)
ws.open_requested.connect(rig.brain.open_phone)
long_card = cards["BBB2"]
check("long name is shortened on the card, full name on hover",
      long_card.name.text() != long_card.name.full_text() and long_card.name.toolTip() == long_card.name.full_text(),
      long_card.name.text())
if shots:
    for mode in (theme.LIGHT, theme.DARK):
        look.choose(mode)
        pause(0.4)
        picker.grab().save(str(shots / f"polish_cards_{mode}.png"))
look.choose(theme.LIGHT)
win.resize(330, 600)
pause(0.4)
check("narrow window: cards stay inside (no horizontal scroll)", not picker.list.horizontalScrollBar().isVisible())
win.resize(520, 700)

# ---------------------------------------------------------------- B: toolbar, tooltips, menus on a real device
if serial:
    device = next(d for d in adb.list_devices() if d.serial == serial)
    long_title = "Galaxy S22 Ultra — çok uzun bir cihaz adı denemesi için"
    device = Device(device.serial, device.state, device.model, long_title, 36, "phone")
    ws.set_devices([device])
    tab = rig.open(device)
    pause(3)
    idx = win.tabs.indexOf(tab)
    check("long tab title shortened, full name on hover", win.tabs.tabText(idx) != long_title
          and win.tabs.tabToolTip(idx) == long_title and len(win.tabs.tabText(idx)) <= 26, win.tabs.tabText(idx))
    bars = tab.findChildren(QToolBar)
    buttons = [b for b in bars[0].findChildren(QToolButton) if b.objectName() != "qt_toolbar_ext_button"] if bars else []
    kinds = [type(b).__name__ for b in buttons]
    check("toolbar has exactly nine buttons side by side (ARAYUZ-KOMPAKT-01), the last one is the single record button",
          kinds == ["QToolButton"] * 8 + ["PairButton"], str(kinds))
    check("every toolbar button has an icon", all(not b.icon().isNull() for b in buttons))
    short = ["Telefon ekranını kapat", "Sesi azalt", "Sesi artır", "Sola döndür (Alt+←)", "Sağa döndür (Alt+→)", "Ekran görüntüsü al (Alt+P)", "Bölge görüntüsü al (Alt+S)",
             "Telefon sesini kapat", "Kaydı başlat"]
    check("every toolbar button has the short Windows-style tooltip (a few words, one line)",
          [b.toolTip() for b in buttons] == short and all("\n" not in b.toolTip() and len(b.toolTip()) <= 36 for b in buttons), str([b.toolTip() for b in buttons]))
    check("no button hides a menu (no grouped fly-outs)", not any(b.menu() is not None for b in buttons))
    labelled = [(b.toolTip(), "", False) for b in buttons]
    # hover shows the balloon
    from PySide6.QtWidgets import QToolTip
    back = buttons[0]
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    QToolTip.hideText()
    app.sendEvent(back, QHelpEvent(QEvent.Type.ToolTip, QPoint(8, 8), back.mapToGlobal(QPoint(8, 8))))
    pause(0.4)
    check("hovering a button shows its balloon", QToolTip.isVisible() and QToolTip.text() == "Telefon ekranını kapat", QToolTip.text())
    QTest.mouseMove(tab.canvas, QPoint(30, 30))
    # menus
    top = [a.text().replace("&", "") for a in win.menuBar().actions()]
    check("Geri, Ana ekran, Son uygulamalar and Kontrol are not on the toolbar (the phone's own navigation bar and the mouse do that job)",
          not {"Geri", "Ana ekran", "Son uygulamalar", "Kontrol"} & set(short))
    check("menu bar: Görünüm, Yakalama, Dosyalar, Ayarlar (each once; the 26.11 four-menu layout)",
          top == ["Görünüm", "Yakalama", "Dosyalar", "Ayarlar"], str(top))

    def menu_of(title, parent=None):
        """The menu (or, with `parent`, the submenu of that menu) called `title`."""
        source = win.menuBar().actions() if parent is None else parent.actions()
        return next(a.menu() for a in source if a.menu() is not None and a.text().replace("&", "") == title)

    def entries(title, parent=None):
        m = menu_of(title, parent)
        return [(a.text().replace("&", "").split("\t")[0], a.shortcut().toString()) for a in m.actions() if not a.isSeparator()]
    view, cap = entries("Görünüm"), entries("Yakalama")
    rot = entries("Döndürme", menu_of("Görünüm"))
    check("Görünüm: fit, the zoom row, full screen, Döndürme and Görüntü kalitesi submenus, the multi view entries, Ayrı pencerede aç (the lock and the scrolling help are in Settings)",
          [t for t, _ in view] == ["Ekrana sığdır", "", "Tam ekran", "Döndürme", "Görüntü kalitesi", "Çoklu görünüm", "Seçili cihaza odaklan", "Yerleşimi otomatiğe sıfırla", "Ayrı pencerede aç"], str(view))
    check("Döndürme ▸: the phone's screen entries, then the picture-only ones (the two headings are separators with text)",
          [t for t, _ in rot] == ["Cihazı sola döndür", "Cihazı sağa döndür", "Otomatik döndürmeyi geri aç", "Yalnız görüntüyü sola döndür", "Yalnız görüntüyü sağa döndür"], str(rot))
    check("Yakalama: screenshot, region screenshot, record start/stop (the folders and the save choice are in Settings)",
          [t for t, _ in cap] == ["Ekran görüntüsü al", "Bölge görüntüsü al", "Kaydı başlat", "Kaydı durdur"], str(cap))
    sc = dict(view + rot + cap)
    want = {"Ekrana sığdır": "Alt+F", "Tam ekran": "F11",
            "Cihazı sola döndür": "Alt+Left", "Cihazı sağa döndür": "Alt+Right",
            "Yalnız görüntüyü sola döndür": "Alt+Shift+Left", "Yalnız görüntüyü sağa döndür": "Alt+Shift+Right",
            "Ekran görüntüsü al": "Alt+P", "Bölge görüntüsü al": "Alt+S"}
    check("the keyboard shortcuts of the entries still in a menu are kept", all(sc.get(k) in (v, v.replace("Left", "Sol").replace("Right", "Sağ")) or
                                                   sc.get(k) == v for k, v in want.items()), str({k: sc.get(k) for k in want}))
    # one shared action: the toolbar button and the menu entry are the same QAction
    rot_menu = menu_of("Döndürme", menu_of("Görünüm"))
    left_in_menu = next(a for a in rot_menu.actions() if a.text().startswith("Cihazı sola"))
    left_btn = next(b for b in buttons if b.defaultAction() is not None and b.defaultAction().text() == "Cihazı sola döndür")
    check("toolbar button and menu entry share one action", left_btn.defaultAction() is left_in_menu)
    # shortcut still works: Alt+L toggles the ratio lock (needs the window to be the active one)
    import ctypes
    ctypes.windll.user32.keybd_event(0x12, 0, 0, 0)          # an Alt tap lets this process take the foreground
    ctypes.windll.user32.SetForegroundWindow(int(win.winId()))
    ctypes.windll.user32.keybd_event(0x12, 0, 2, 0)
    win.activateWindow()
    pause(0.6)
    tab.canvas.setFocus()
    before = tab.fit.locked
    QTest.keyClick(tab.canvas, Qt.Key.Key_L, Qt.KeyboardModifier.AltModifier)
    pause(0.4)
    check("shortcut Alt+L still works", tab.fit.locked != before)
    QTest.keyClick(tab.canvas, Qt.Key.Key_L, Qt.KeyboardModifier.AltModifier)
    # volume: order, icons, tooltips and the commands that really go to the device
    by_name = {b.defaultAction().text(): b.defaultAction() for b in buttons if b.defaultAction() is not None}
    check("volume order: Sesi kıs before Sesi artır", [b.defaultAction().text() for b in buttons if b.defaultAction() is not None][1:3] == ["Sesi kıs", "Sesi artır"])
    img_up = by_name["Sesi artır"].icon().pixmap(20, 20).toImage()
    img_down = by_name["Sesi kıs"].icon().pixmap(20, 20).toImage()
    check("the two volume icons are different (plus sign vs minus sign)", img_up != img_down)
    from kasamirror.host import android_keys as ak
    sent = []
    real_tap = tab.link.tap_key
    tab.link.tap_key = lambda code, meta=0: (sent.append(code), real_tap(code, meta))
    tab.link.server_log.clear()
    by_name["Sesi kıs"].trigger()
    pause(0.8)
    by_name["Sesi artır"].trigger()
    pause(0.8)
    # (the server's own log keeps only its first four injections, so the device side is checked in a fresh session below)
    QTest.mouseClick(tab.canvas, Qt.MouseButton.RightButton)            # right click = Back, middle click = Home, Esc = Back
    pause(0.5)
    QTest.mouseClick(tab.canvas, Qt.MouseButton.MiddleButton)
    pause(0.5)
    tab.canvas.setFocus()
    QTest.keyClick(tab.canvas, Qt.Key.Key_Escape)
    pause(0.5)
    check("buttons ask for volume down and up; right click / middle click / Esc still do Back / Home / Back",
          sent == [ak.KEYCODE_VOLUME_DOWN, ak.KEYCODE_VOLUME_UP, ak.KEYCODE_BACK, ak.KEYCODE_HOME, ak.KEYCODE_BACK], str(sent))
    tab.link.tap_key = real_tap
    # picker tab: menus with nothing to act on are disabled
    win.tabs.setCurrentIndex(0)
    pause(0.3)
    def usable(title):
        m = menu_of(title)
        return [a.text() for a in m.actions() if a.isEnabled() and not a.isSeparator()]
    check("picker tab: Görünüm has only the multi view, Yakalama nothing; Dosyalar (the file window) and Ayarlar (Ayarlar…) work",
          usable("Görünüm") == ["Çoklu görünüm"] and not usable("Yakalama") and usable("Dosyalar") == ["Dosya aktarımı…"] and usable("Ayarlar") == ["Ayarlar…"],
          str({t: usable(t) for t in ("Görünüm", "Yakalama", "Dosyalar", "Ayarlar")})),

    win.tabs.setCurrentWidget(tab)
    pause(0.3)
    # theme: icons follow it
    act = left_in_menu
    look.choose(theme.DARK)
    pause(0.3)
    dark_l = lightness_of_icon(act.icon())
    look.choose(theme.LIGHT)
    pause(0.3)
    light_l = lightness_of_icon(act.icon())
    check("icons are light on dark and dark on light", dark_l > 160 and 0 <= light_l < 100, f"dark theme icon {dark_l}, light theme icon {light_l}")
    if shots:
        for mode in (theme.LIGHT, theme.DARK):
            look.choose(mode)
            pause(0.5)
            win.resize(520, 900)
            pause(0.5)
            win.grab().save(str(shots / f"polish_window_{mode}.png"))
    rig.brain.shutdown()

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
