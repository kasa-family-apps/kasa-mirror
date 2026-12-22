# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The menus and the Settings window always show the same values (no phone: two stand-in phones with the real sound and picture-quality switches):  python tools/menusynctest.py
Every shared choice is changed on one side and read on the other, with Settings open; two phones never take each other's settings."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtCore import QObject, QRect, Signal  # noqa: E402
from PySide6.QtWidgets import QFileDialog, QWidget  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.audio import AudioFeature  # noqa: E402
from kasamirror.arms.viewer import quality  # noqa: E402
from kasamirror.arms.workspace.scroll_hint import setting as scroll_setting  # noqa: E402
from kasamirror.host import save_places  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

rig = Rig("tr")
app, brain, win = rig.app, rig.brain, rig.window
ws = brain.workspace
ws.apply_look(app)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(seconds=0.15):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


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
    def thumbnail(self, side): return None


class Link(QObject):
    rotation = 0
    native_size = (1080, 2400)
    is_running = True
    audio_state = Signal(int, int)
    frame_ready = Signal()
    size_changed = Signal(int, int, int)
    stats = Signal(float, float)
    stopped = Signal(str)

    def __init__(self, serial):
        super().__init__()
        self.serial = serial
        self.sizes = []

    def subscribe(self, *a): pass
    def unsubscribe(self, *a): pass
    def request_audio(self, *a): pass
    def set_max_size(self, n): self.sizes.append(n)


class Silent:
    def start(self): return True
    def stop(self): pass


phones = [Device(f"SYNC{i}", "device", "SM-X", name=f"Telefon {i}", kind="phone") for i in range(2)]
ws.set_devices(phones)
tabs, links, keep = [], [], []
for d in phones:
    link = Link(d.serial)
    audio = AudioFeature(link, lambda: False, player=Silent(), on_changed=brain.audio.changed.emit)
    keep.append(audio)
    links.append(link)
    tabs.append(ws.add_phone(d, link, Canvas(), audio.actions() + quality.actions(link)))
A, B = (d.serial for d in phones)
win.tabs.setCurrentWidget(tabs[0])
brain.settings.open("general")
pump(0.5)
sw = brain.settings._window
page = {key: p for key, (_i, p) in sw.pages.items()}
general = page["general"]


def build(key):
    win._menus.set_tab(win.current_phone_tab())
    win._menus._build(key)
    return win._menus.menus[key]


def find(menu, name):
    for a in menu.actions():
        if a.objectName() == name:
            return a
        if a.menu() is not None:
            hit = find(a.menu(), name)
            if hit is not None:
                return hit
    return None


def under(menu_key, sub_name, value):
    menu = build(menu_key)
    child = find(menu, sub_name).menu()
    return next(a for a in child.actions() if a.objectName() == str(value))


def checked_in(menu_key, sub_name):
    menu = build(menu_key)
    return [a.objectName() for a in find(menu, sub_name).menu().actions() if a.isChecked()]


def combo_pick(p, row, value):
    box = p.rows[row].control
    box.setCurrentIndex(box.findData(value))
    box.activated.emit(box.currentIndex())
    pump()


def shown(p, row):
    c = p.rows[row].control
    return c.currentData() if hasattr(c, "currentData") else c.isChecked()


# ---- chosen values: both directions
for name, sub_name, row, p, first, second in (("theme", "theme", "theme", general, "light", "retro"), ("default quality", "default.quality", "quality", general, "low", "high"),
                                              ("language", "language", "language", general, "de", "tr"), ("update frequency", "update.frequency", "frequency", page["updates"], "weekly", "daily")):
    under("settings", sub_name, first).trigger()
    pump()
    check(f"{name}: chosen in the menu, shown in Settings", shown(p, row) == first, str(shown(p, row)))
    combo_pick(p, row, second)
    check(f"{name}: chosen in Settings, shown in the menu", checked_in("settings", sub_name) == [second], str(checked_in("settings", sub_name)))

# ---- switches
for name, menu_key, entry, row, p in (("aspect lock", "view", "fit.lock", "lock", general), ("scrolling help", "view", "scrollhint.menu", "scroll", general),
                                      ("Control Center shown by itself", "view", "cc.auto", "control_auto", general),
                                      ("keep the screen awake", "device", "awake.toggle", "awake", page["connection"]), ("automatic update check", "settings", "update.auto", "auto", page["updates"])):
    before = find(build(menu_key), entry).isChecked()
    find(build(menu_key), entry).trigger()
    pump()
    check(f"{name}: switched in the menu, shown in Settings", shown(p, row) == (not before), f"{before} -> {shown(p, row)}")
    p.rows[row].control.setChecked(before)
    pump()
    check(f"{name}: switched in Settings, shown in the menu", find(build(menu_key), entry).isChecked() == before)
scroll_setting.set(False)                               # as the note on the phone's picture does it
pump()
check("scrolling help switched off from the picture: Settings and the menu both say off", shown(general, "scroll") is False and not find(build("view"), "scrollhint.menu").isChecked())
scroll_setting.set(True)
pump()
check("... and on again", shown(general, "scroll") is True and find(build("view"), "scrollhint.menu").isChecked())

# ---- the effects of magnetic windows (MANYETIK-EFEKT-01): the same values in the menu and in Settings, both directions
for name, entry, row in (("magnetic picture effect", "magnetfx.visual", "fx_visual"), ("magnetic sound effect", "magnetfx.sound", "fx_sound")):
    before = find(build("view"), entry).isChecked()
    find(build("view"), entry).trigger()
    pump()
    check(f"{name}: switched in the menu, shown in Settings", shown(general, row) == (not before), f"{before} -> {shown(general, row)}")
    general.rows[row].control.setChecked(before)
    general.rows[row].control.toggled.emit(before)
    pump()
    check(f"{name}: switched in Settings, shown in the menu", find(build("view"), entry).isChecked() == before)
for name, sub_name, row, first, second in (("picture style", "magnetfx.visual_kind", "fx_visual_kind", 2, 1), ("sound style", "magnetfx.sound_kind", "fx_sound_kind", 1, 2)):
    under("view", sub_name, first).trigger()
    pump()
    check(f"{name}: chosen in the menu, shown in Settings", shown(general, row) == first, str(shown(general, row)))
    combo_pick(general, row, second)
    check(f"{name}: chosen in Settings, shown in the menu", checked_in("view", sub_name) == [str(second)], str(checked_in("view", sub_name)))

# the two levels: a slider in Settings (whole percent, the value at its right) and a step row in the menu; either side is shown on the other
for name, entry, row, lo, hi in (("effect volume", "magnetfx.volume", "fx_volume", 0, 100), ("effect intensity", "magnetfx.intensity", "fx_intensity", 50, 150)):
    ctl = general.rows[row].control
    ctl.bar.setValue(37 + (lo // 50) * 20)                              # (what dragging the slider does)
    pump()
    want = 37 + (lo // 50) * 20
    check(f"{name}: moved on the slider (whole percent), shown in the menu", find(build("view"), entry).defaultWidget().value.text() == f"{want} %" and ctl.text.text() == f"{want} %", ctl.text.text())
    find(build("view"), entry).defaultWidget().plus.click()
    pump()
    check(f"{name}: stepped in the menu (+5), shown on the slider", ctl.value() == want + 5 and ctl.text.text() == f"{want + 5} %", str(ctl.value()))
    ctl.bar.setValue(hi)
    pump()
    check(f"{name}: at the top of its range the menu cannot step up", not find(build("view"), entry).defaultWidget().plus.isEnabled() and find(build("view"), entry).defaultWidget().minus.isEnabled())
    ctl.bar.setValue(lo)
    pump()
    check(f"{name}: at the bottom of its range the menu cannot step down", not find(build("view"), entry).defaultWidget().minus.isEnabled())
    ctl.bar.setValue(150 if lo == 50 else 80)
    pump()

# ---- the multi view's layout (COKLU-YERLESIM-01): the menu and Settings show the same layout and the same number of columns, both ways
under("view", "multi.layout", "row").trigger()
pump()
check("multi view layout: chosen in the menu, shown in Settings", shown(general, "multi_layout") == "row", str(shown(general, "multi_layout")))
combo_pick(general, "multi_layout", "grid")
check("multi view layout: chosen in Settings, shown (only) in the menu", checked_in("view", "multi.layout") == ["grid"], str(checked_in("view", "multi.layout")))
combo_pick(general, "multi_columns", 5)
check("custom columns: chosen in Settings, shown in the menu", find(build("view"), "multi.columns").defaultWidget().value.text() == "5")
find(build("view"), "multi.columns").defaultWidget().plus.click()
pump()
check("custom columns: stepped in the menu, shown in Settings", shown(general, "multi_columns") == 6, str(shown(general, "multi_columns")))
check("the multi view itself follows (one value for everything)", ws.multi_layout() == "grid" and ws.multi_columns() == 6)

# ---- numbers
row = find(build("settings"), "text.size").defaultWidget()
row.plus.click()
pump(0.4)
check("text size: stepped in the menu, shown in Settings", shown(general, "textsize") == 105 and row.value.text() == "105 %", f"{shown(general, 'textsize')} {row.value.text()}")
combo_pick(general, "textsize", 115)
check("text size: chosen in Settings, shown in the menu", find(build("settings"), "text.size").defaultWidget().value.text() == "115 %")
combo_pick(general, "textsize", 100)
combo_pick(page["updates"], "time", "09:30")
check("update time: chosen in Settings, shown in the menu", find(build("settings"), "update.time").defaultWidget().value.text() == "09:30")
find(build("settings"), "update.time").defaultWidget().plus.click()
pump()
check("update time: stepped in the menu, shown in Settings", shown(page["updates"], "time") == "10:00", str(shown(page["updates"], "time")))
combo_pick(page["updates"], "frequency", "weekly")
combo_pick(page["updates"], "weekday", 3)
check("update day: chosen in Settings, shown in the menu", checked_in("settings", "update.day") == ["3"])
under("settings", "update.day", 5).trigger()
pump()
check("update day: chosen in the menu, shown in Settings", shown(page["updates"], "weekday") == 5)
monitor = ws.screen_sizes()["monitor"]["name"]
sw_hooks = brain.settings._hooks
sw_hooks.monitor_diag_set(monitor, 31.5)
pump()
check("monitor size: set, shown in Settings and in the menu entry", next(x for x in general.pickers if hasattr(x, "monitor")).monitor.text() == "31.5" and "31.5" in find(build("view"), "size.title").text(), find(build("view"), "size.title").text())

# ---- folders
picked = Path(tempfile.mkdtemp())
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(picked))
for name, menu_key, sub_name, p, row_name in (("screenshot folder", "capture", "shots.folder", page["files"], "shots"), ("video folder", "capture", "videos.folder", page["files"], "videos"),
                                              ("computer folder", "files", "pc.folder", page["files"], "pc_folder")):
    find(build(menu_key), sub_name + ".choose").trigger()
    pump()
    text = p.rows[row_name].control.field.currentText()
    check(f"{name}: chosen in the menu, shown in Settings", Path(text) == picked, text)
other = Path(tempfile.mkdtemp())
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(other))
page["files"].rows["shots"].control.choose()
check("screenshot folder: chosen in Settings, shown in the menu", Path(find(build("capture"), "shots.folder.path").toolTip()) == other and save_places.folder(save_places.SHOTS) == other)

# ---- two phones never take each other's settings
sound, picker = general.rows["sound"].control, general.rows["sound_phone"].control
win.tabs.setCurrentWidget(tabs[0])
pump()
check("Settings shows the phone in front", picker.currentData() == A, str(picker.currentData()))
find(build("device"), "audio.toggle").trigger()
pump()
check("phone A's sound switched in the menu: Settings shows A off", picker.currentData() == A and not sound.isChecked())
win.tabs.setCurrentWidget(tabs[1])
pump()
check("phone B comes to the front: Settings and the menu show B, still on", picker.currentData() == B and sound.isChecked() and find(build("device"), "audio.toggle").isChecked())
tabs[0].action_map()["audio.toggle"].trigger()          # A's own tool bar button while B is in front
pump()
check("A's button pressed: Settings turns to A and shows it on; B is untouched", picker.currentData() == A and sound.isChecked() and tabs[1].action_map()["audio.toggle"].isChecked(), f"{picker.currentData()} {sound.isChecked()}")
sound.setChecked(False)
pump()
check("switched off in Settings for A: A's button and menu follow, B stays on", not tabs[0].action_map()["audio.toggle"].isChecked() and tabs[1].action_map()["audio.toggle"].isChecked())
win.tabs.setCurrentWidget(tabs[0])
pump()
check("back on A the menu says off", not find(build("device"), "audio.toggle").isChecked())

# ---- picture quality: the general setting, and a phone's own choice
box, phone_box = general.rows["phone_quality"].control, general.rows["quality_phone"].control
A_link, B_link = links
win.tabs.setCurrentWidget(tabs[0])
under("settings", "default.quality", "high").trigger()
pump()
marks = lambda tab: [n for n, act in tab.action_map().items() if n.startswith("quality.") and act.isChecked()]
check("new phones follow the general setting; it is applied to both connected phones", marks(tabs[0]) == marks(tabs[1]) == ["quality.general"] and A_link.sizes[-1] == B_link.sizes[-1] == 1920, f"{marks(tabs[0])} {A_link.sizes} {B_link.sizes}")
view = build("view")
title = next(a.text() for a in view.actions() if a.menu() and "Telefon 0" in a.text())
check("the View menu names the phone in front and says what the general setting is", title == "Telefon 0 görüntü kalitesi" and tabs[0].action_map()["quality.general"].text() == "Genel ayarı kullan: Yüksek", f"{title} | {tabs[0].action_map()['quality.general'].text()}")
tabs[0].action_map()["quality.low"].trigger()
pump()
check("chosen in the menu for A: Settings shows A and its choice; the general setting and B are untouched",
      phone_box.currentData() == A and box.currentData() == "low" and shown(general, "quality") == "high" and marks(tabs[1]) == ["quality.general"] and A_link.sizes[-1] == 960 and B_link.sizes[-1] == 1920)
b_count = len(B_link.sizes)
under("settings", "default.quality", "medium").trigger()
pump()
check("a new general setting: B follows at once, A keeps its own", B_link.sizes[-1] == 1280 and len(B_link.sizes) == b_count + 1 and A_link.sizes[-1] == 960 and marks(tabs[0]) == ["quality.low"], f"{A_link.sizes} {B_link.sizes}")
check("... and Settings and the menu say so", box.currentData() == "low" and box.itemText(0) == "Genel ayarı kullan: Orta" and shown(general, "quality") == "medium", box.itemText(0))
box.setCurrentIndex(0)
box.activated.emit(0)
pump()
check("'use the general setting' chosen in Settings: A's menu follows and A takes the general size", marks(tabs[0]) == ["quality.general"] and A_link.sizes[-1] == 1280, f"{marks(tabs[0])} {A_link.sizes}")
box.setCurrentIndex(box.findData("full"))
box.activated.emit(box.currentIndex())
pump()
check("a choice made in Settings is checked in A's menu and applied", marks(tabs[0]) == ["quality.full"] and A_link.sizes[-1] == 0 and quality.own_choice(A) == "full")
phone_box.setCurrentIndex(1)
phone_box.activated.emit(1)
pump()
check("the one phone picker turns to B: B follows the general setting", box.currentData() == "" and quality.own_choice(B) == "")

# ---- reset: both sides go back together
sw_hooks.reset()
pump(0.6)
check("reset: Settings and the menus show the defaults", shown(general, "textsize") == 100 and shown(general, "theme") == checked_in("settings", "theme")[0] and general.rows["scroll"].control.isChecked()
      and find(build("device"), "audio.toggle").isChecked() and shown(page["updates"], "time") == "12:00" and find(build("settings"), "update.time").defaultWidget().value.text() == "12:00")
check("reset: KASA Control Center is shown automatically again (Settings and the menu)", shown(general, "control_auto") is True and find(build("view"), "cc.auto").isChecked())
check("reset: the multi view's layout is automatic with the default columns, in Settings and the menu", shown(general, "multi_layout") == "auto" and shown(general, "multi_columns") == 2 and checked_in("view", "multi.layout") == ["auto"])
check("reset: the magnetic-window effects are back to both on, first styles, volume 50, intensity 100 (Settings and the menu)",
      [shown(general, r) for r in ("fx_visual", "fx_sound", "fx_visual_kind", "fx_sound_kind")] == [True, True, 0, 0] and general.rows["fx_volume"].control.value() == 50 and general.rows["fx_intensity"].control.value() == 100
      and find(build("view"), "magnetfx.volume").defaultWidget().value.text() == "50 %" and find(build("view"), "magnetfx.intensity").defaultWidget().value.text() == "100 %" and find(build("view"), "magnetfx.visual").isChecked())

# ---- the frameless look of one phone's window (CERCEVESIZ-GORUNUM-01): the menu and Settings show the same switch
win.tabs.setCurrentWidget(tabs[0])
pump()
check("frameless view: in a tab it is greyed in the menu and in Settings", not find(build("view"), "window.bare").isEnabled() and not general.rows["bare"].control.isEnabled())
win._detach(win.tabs.indexOf(tabs[0]))
pump(1.0)
floating = win._floating[0]
brain.settings.refresh()
pump()
entry, control = tabs[0].action_map()["window.bare"], general.rows["bare"].control
general.rows["bare_phone"].control.setCurrentIndex(general.rows["bare_phone"].control.findData(A))
general.rows["bare_phone"].control.activated.emit(general.rows["bare_phone"].control.currentIndex())
pump()
entry.trigger()
pump(0.6)
check("frameless view: switched in the window's menu, shown in Settings", floating.bare and control.isChecked(), f"{floating.bare} {control.isChecked()}")
control.setChecked(False)
pump(0.6)
check("frameless view: switched in Settings, shown in the menu", not floating.bare and not entry.isChecked())

print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
brain.settings.shutdown()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
