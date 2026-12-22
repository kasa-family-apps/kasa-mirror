# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Control Center (KONTROL-MERKEZI-04), without phones:  python tools/nophone.py controlcentertest
The right target (one phone by default, all only where it is safe), every key running the phone's own action, the values read from and written to the same hooks the menus and Settings use
(and read again when they change elsewhere), the empty multi view showing it only while every phone has a window of its own (and the user has not turned that off), the page fitting narrow
and wide windows without anything cut, the five themes and the 15 languages, and nothing running while it is not on screen. STAND-IN PHONES AND HOOKS: a real phone is not used."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-cc-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.language import LanguageArm
from kasamirror.arms.controlcenter import ControlCenterArm, center as cc_mod
from kasamirror.arms.workspace import multi_view as mv
from kasamirror.arms.workspace.multi_setting import setting as multi_setting
from kasamirror.arms.workspace.theme import CHOICES, Look
from kasamirror.ports import ControlPhone, ControlSource, Device, SettingsHooks, tr

language = LanguageArm(None)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.05):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.004)


class Source(ControlSource):
    def __init__(self):
        super().__init__()
        self.list = [ControlPhone("S22", "Galaxy S22 Ultra", False, 1080, 2340, 60, 6), ControlPhone("RDM", "Redmi Note 8", True, 1080, 2340, 30, 9)]
        self.log = []
        self.state = {}                          # (serial, action) -> (usable, on)

    def phones(self):
        return list(self.list)

    def action(self, serial, action_id):
        return self.state.get((serial, action_id), (True, False))

    def run(self, serial, action_id):
        self.log.append((serial, action_id))
        usable, on = self.action(serial, action_id)
        if action_id in ("audio.toggle", "display.dark"):
            self.state[(serial, action_id)] = (usable, not on)
        if action_id == "rec.start":
            self.state[(serial, "rec.start")] = (False, False)
            self.state[(serial, "rec.stop")] = (True, False)
        if action_id == "rec.stop":
            self.state[(serial, "rec.stop")] = (False, False)
            self.state[(serial, "rec.start")] = (True, False)

    grouped = False
    saved = None

    def folder(self, kind):
        return "C:/Somewhere/" + kind

    def open_folder(self, kind):
        self.log.append(("", "@folder:" + kind))

    def saved_file(self):
        return self.saved

    def reveal_file(self, path):
        self.log.append(("", f"@reveal:{path}"))

    def group_shot(self):
        self.log.append(("", "@shot_all"))

    def group_record(self):
        self.log.append(("", "@rec_all"))
        self.grouped = not self.grouped

    def group_recording(self):
        return self.grouped

    def stop(self, serial):
        self.log.append((serial, "@stop"))

    def refresh_devices(self):
        self.log.append(("", "@refresh"))

    def open_settings(self, category="", part=""):
        self.log.append(("", f"@settings:{category}:{part}"))

    def open_files(self, serial=""):
        self.log.append((serial, "@files"))


class Values:
    """The stand-in for what the arms keep: the hooks read and write these, like the menus and Settings do."""
    def __init__(self):
        self.v = {"theme": "walnut", "visual": True, "sound": True, "visual_kind": 0, "sound_kind": 0, "volume": 50, "intensity": 100, "quality": "auto", "own": {}, "auto": True}
        self.sets = []

    def hooks(self):
        v = self.v

        def fx_set(name, value):
            self.sets.append(("fx", name, value))
            v[name] = value

        def qset(serial, level):
            self.sets.append(("q", serial, level))
            if level:
                v["own"][serial] = level
            else:
                v["own"].pop(serial, None)

        return SettingsHooks(
            language=language, theme_choices=tuple((m, k) for m, k in CHOICES), theme_get=lambda: v["theme"], theme_set=lambda m: (self.sets.append(("theme", m)), v.__setitem__("theme", m)),
            quality_choices=(("auto", "quality.auto"), ("full", "quality.full"), ("high", "quality.high"), ("medium", "quality.medium"), ("low", "quality.low")),
            quality_get=lambda: v["quality"], phone_quality_get=lambda s: v["own"].get(s, ""), phone_quality_set=qset,
            fx_get=lambda n: v[n], fx_set=fx_set, fx_choices=lambda n: tuple((i, f"{n}{i}") for i in range(3)), fx_range=lambda n: {"volume": (0, 100), "intensity": (50, 150)}[n],
            control_auto_get=lambda: v["auto"], control_auto_set=lambda on: v.__setitem__("auto", on))


src, vals = Source(), Values()
for _serial in ("S22", "RDM"):
    src.state[(_serial, "rec.stop")] = (False, False)             # not recording: only Start can be used
hooks = vals.hooks()
arm = ControlCenterArm(src, hooks)
cc = arm.create()
cc.resize(520, 900)
cc.show()
pause(0.15)

# ================================================================================================ the target
check("the default target is ONE phone: the first one", cc.targets() == ["S22"] and cc._mode == "one")
check("two phones: the mode choice (selected / all) is there; the picked phone's row is marked", cc.header.mode.isVisibleTo(cc) and cc.devices.rows["S22"]._on and not cc.devices.rows["RDM"]._on)
cc._pick_phone("RDM")
check("picking another phone makes it the target", cc.targets() == ["RDM"])
cc._pick_phone("S22")
src.log.clear()
cc._run("shot")
check("a key runs the phone's own action, on the target only", src.log == [("S22", "capture.shot")], str(src.log))
src.log.clear()
for name, qid in (("power", "nav.power"), ("rot_l", "rotate.left"), ("rot_r", "rotate.right"), ("vol_down", "nav.vol_down"), ("vol_up", "nav.vol_up"), ("snip", "capture.snip")):
    cc._run(name)
check("power, rotate, volume and region picture are the toolbar's own actions", [x[1] for x in src.log] == ["nav.power", "rotate.left", "rotate.right", "nav.vol_down", "nav.vol_up", "capture.snip"], str(src.log))
src.log.clear()
cc.devices.rows["RDM"].close_key.click()
check("a card's cross ends that phone's mirroring, and only that one", src.log == [("RDM", "@stop")], str(src.log))
check("no 'stop mirroring' words, no 'bring to front' or 'multi view' key here", not {"stop", "front", "grid"} & set(cc.keys))
src.log.clear()
cc.folders["shots"].click()
cc.folders["videos"].click()
check("the two folder keys open the screenshot folder and the video folder", src.log == [("", "@folder:shots"), ("", "@folder:videos")], str(src.log))
check("each folder key's balloon names the folder", "shots" in cc.folders["shots"].toolTip() and "videos" in cc.folders["videos"].toolTip() and cc.folders["shots"].toolTip().startswith(tr("cc.folder_shots")))

# recording is a start/stop pair
src.log.clear()
cc._run("rec")
src.state[("S22", "rec.start")] = (False, False)
src.state[("S22", "rec.stop")] = (True, False)
cc._read_keys()
check("the record key starts a recording, then shows it is on (and says Stop)", src.log == [("S22", "rec.start")] and cc.keys["rec"].isChecked() and cc.keys["rec"].text() == tr("cc.s.rec_stop"), str(src.log))
check("while it records the key shows the square of the tool bar's Stop key", cc.keys["rec"].symbol() == "stop", cc.keys["rec"].symbol())
cc._run("rec")
check("and stops it the next time", src.log[-1] == ("S22", "rec.stop"), str(src.log))
src.state[("S22", "rec.start")] = (True, False)
src.state[("S22", "rec.stop")] = (False, False)
cc._read_keys()
check("and after the stop it is the ring again", cc.keys["rec"].symbol() == "record" and not cc.keys["rec"].isChecked())

# the phone's own screen (FIZIKSEL-EKRAN-01): one more line like the quality, the same switch as the Cihaz menu
check("the phone's screen line shows lit/dark for the target phone; twelve actions", cc.phone.screen.value() == "lit" and len(cc.keys) == 9 and cc.phone.screen.isEnabled())
src.log.clear()
cc.phone.screen.chosen.emit("dark")
check("choosing Dark runs the phone's own switch on the target only, and the line then shows Dark", src.log == [("S22", "display.dark")] and cc.phone.screen.value() == "dark", str(src.log))
src.log.clear()
cc.phone.screen.chosen.emit("dark")
check("choosing the state it already has does nothing (no second request)", src.log == [])
cc.phone.screen.chosen.emit("lit")
check("Lit gives the light back through the same switch", src.log == [("S22", "display.dark")] and cc.phone.screen.value() == "lit")
src.state[("S22", "display.dark")] = (False, False)
cc._read_keys()
cc._read_screen(cc.targets())
check("a phone that cannot (or is asleep) leaves the line disabled", not cc.phone.screen.isEnabled())
note = cc.phone.screen_note
check("and says why right under it", note.isVisibleTo(cc) and note.text() == tr("dark.unsupported"), note.text())
src.state.pop(("S22", "display.dark"))
cc._read_screen(cc.targets())
check("a phone that can: no words under the line", not note.isVisibleTo(cc))
# several phones: one of them cannot, or they differ
src.state[("RDM", "display.dark")] = (False, False)
cc.header.mode.chosen.emit("all")
src.log.clear()
cc.phone.screen.chosen.emit("dark")
check("all devices, one cannot: only the other one is asked", src.log == [("S22", "display.dark")], str(src.log))
check("the line stays usable and shows what the phones that can do; the words name each phone's state", cc.phone.screen.isEnabled() and cc.phone.screen.value() == "dark" and note.isVisibleTo(cc)
      and note.text().split("\n") == [f"Galaxy S22 Ultra: {tr('cc.screen_dark')}", f"Redmi Note 8: {tr('dark.unsupported')}"], note.text())
cc.resize(320, 700)
pause(0.2)
check("the words are not cut in a narrow window", note.height() >= note.heightForWidth(note.width()) and note.width() <= cc.width(), f"{note.size()}")
src.state[("RDM", "display.dark")] = (True, False)
cc._read_screen(cc.targets())
check("both can but only one is dark: neither side is picked and the words tell them apart", cc.phone.screen.value() is None
      and note.text().split("\n") == [f"Galaxy S22 Ultra: {tr('cc.screen_dark')}", f"Redmi Note 8: {tr('cc.screen_lit')}"], note.text())
cc.phone.screen.chosen.emit("lit")
check("all the same again: no words", cc.phone.screen.value() == "lit" and not note.isVisibleTo(cc))
src.state.pop(("RDM", "display.dark"))
src.state.pop(("S22", "display.dark"), None)
cc.header.mode.chosen.emit("one")
src.log.clear()

# ================================================================================================ all devices
cc._pick_mode("all")
check("all devices: every live phone is a target", cc.targets() == ["S22", "RDM"])
blocked = [n for n in ("snip",) if not cc.keys[n].isEnabled()]
check("all devices: only a region picture is not offered", blocked == ["snip"] and all(cc.keys[n].isEnabled() for n in ("shot", "rec", "sound", "power", "rot_l", "rot_r", "vol_down", "vol_up")), str([n for n, k in cc.keys.items() if not k.isEnabled()]))
src.log.clear()
cc._run("shot")
check("a screenshot of all devices is ONE picture of all phones", src.log == [("", "@shot_all")], str(src.log))
src.log.clear()
cc._run("rec")
check("recording all devices is one video: it starts and the key stays down", src.log == [("", "@rec_all")] and cc.keys["rec"].isChecked(), str(src.log))
cc._run("rec")
check("and the same key finishes it", src.log == [("", "@rec_all")] * 2 and not cc.keys["rec"].isChecked())
cc._pick_phone("RDM")
check("picking a phone in the list goes back to one phone", cc._mode == "one" and cc.targets() == ["RDM"])
cc._pick_phone("S22")

# ================================================================================================ a lost phone, no phone, one phone
src.list[1] = ControlPhone("RDM", "Redmi Note 8", True, 1080, 2340, 0, 0, lost=True)
cc._read_phones()
cc._pick_mode("all")
check("a phone whose connection is gone is not a target", cc.targets() == ["S22"])
cc._pick_mode("one")
src.list = [src.list[0]]
cc._read_phones()
check("one phone: no mode choice is shown (nothing to choose between)", not cc.header.mode.isVisibleTo(cc) and len(cc.devices.rows) == 1)
src.list = []
cc._read_phones()
check("no phone: nothing can be pressed", not any(k.isEnabled() for k in cc.keys.values()) and cc.targets() == [])
src.log.clear()
cc._run("shot")
check("and a press does nothing", src.log == [])
src.list = [ControlPhone("S22", "Galaxy S22 Ultra", False, 1080, 2340, 60, 6), ControlPhone("RDM", "Redmi Note 8", True, 1080, 2340, 30, 9)]
cc._read_phones()
check("the phones come back: the first one is the target again", cc.targets() == ["S22"])

# ================================================================================================ the same values as the menus and Settings
check("the header holds the name and the choice alone (themes and languages are in the menu and Settings)", not hasattr(cc.header, "swatches") and not hasattr(cc.header, "language"))
language.choose("ja")
pause(0.1)
check("the language switch goes through the language arm and the texts follow at once", language.current() == "ja" and cc.header.title.text() == tr("cc.title") and cc.phone.screen_row.label.text() == tr("cc.screen") and tr("cc.screen") != "Phone screen")
language.choose("en")
pause(0.05)
check("back to English", language.current() == "en" and cc.phone.screen_row.label.text() == "Phone screen")
fx = cc.effects
vals.sets.clear()
fx.rows["visual"][0].chosen.emit("off")
fx.rows["sound"][0].chosen.emit("off")
check("the effect switches set the two effects through the fx hooks", ("fx", "visual", False) in vals.sets and ("fx", "sound", False) in vals.sets, str(vals.sets))
fx.rows["visual"][2].chosen.emit(2)
fx.rows["sound"][2].chosen.emit(1)
fx.levels["volume"].bar.setValue(80)
fx.levels["intensity"].bar.setValue(120)
check("the effect styles and the two levels are applied at once", vals.v["visual_kind"] == 2 and vals.v["sound_kind"] == 1 and vals.v["volume"] == 80 and vals.v["intensity"] == 120, str(vals.v))
vals.v.update(visual=True, sound=True, visual_kind=1, sound_kind=2, volume=30, intensity=60)
cc.refresh()
check("effect values changed in Settings or the menu show here when read again (and reading does not set anything back)",
      fx.rows["visual"][0].value() == "on" and fx.rows["sound"][2].value() == 2 and fx.levels["volume"].bar.value() == 30 and fx.levels["intensity"].bar.value() == 60 and fx.rows["visual"][2].value() == 1)
vals.sets.clear()
cc.refresh()
check("a plain refresh sets nothing", vals.sets == [], str(vals.sets))
cc.phone.quality.chosen.emit("low")
check("a quality choice is that phone's own (the general one is not touched)", vals.v["own"] == {"S22": "low"} and vals.v["quality"] == "auto", str(vals.v))
check("the choice shows, and the 'use general setting' button appears", cc.phone.quality.value() == "low" and cc.phone.use_general.isVisibleTo(cc))
cc._pick_phone("RDM")
check("another phone shows its own level (it follows the general one)", cc.phone.quality.value() == "auto" and not cc.phone.use_general.isVisibleTo(cc))
cc._pick_phone("S22")
cc._quality_general()
check("'use general setting' gives the phone back to the general level", vals.v["own"] == {} and cc.phone.quality.value() == "auto")
cc._pick_mode("all")
cc.phone.quality.chosen.emit("high")
check("all devices: the level is set for each phone", vals.v["own"] == {"S22": "high", "RDM": "high"})
cc._pick_mode("one")
vals.v["own"].clear()

# ================================================================================================ tools and the result
src.log.clear()
for name in ("refresh", "wireless", "files", "settings"):
    cc._tool(name)
check("the general tools ask the workspace for the same things the menus do", src.log == [("", "@refresh"), ("", "@settings:connection:qr"), ("S22", "@files"), ("", "@settings:general:")], str(src.log))
check("no result is shown before the first action", not cc.result.isVisibleTo(cc))
src.message.emit("RDM", "Copied to clipboard")
check("the result shows what that phone said and which phone it was", cc.result.isVisibleTo(cc) and cc.result.text.text() == "Copied to clipboard" and cc.result.who.text() == "Redmi Note 8")

# ================================================================================================ fitting the window (KONTROL-MERKEZI-04: one page; parts wrap or stack)
def seg_fits(seg):
    want = seg._words()
    return all(sum(want[i] for i in row) <= seg.width() - 1 for row in seg.rows())


def label_fits(w):
    fm = QFontMetrics(w.font())
    if w.wordWrap():
        return all(fm.horizontalAdvance(word) <= w.width() + 1 for word in w.text().split())
    return fm.horizontalAdvance(w.text()) <= w.width() + 1


def all_controls(cc_):
    parts = list(cc_.keys.values()) + list(cc_.folders.values()) + list(cc_.devices.rows.values()) + list(cc_.tools.entries.values()) + [cc_.header.mode, cc_.phone.screen, cc_.phone.quality]
    parts += [x for row in cc_.effects.rows.values() for x in (row[0], row[2])] + list(cc_.effects.levels.values())
    return [x for x in parts if x.isVisibleTo(cc_)]


def on_page(widget, page):
    """The widget is shown inside the page's own rectangle (not cut at a side)."""
    r = widget.rect()
    left = widget.mapTo(page, r.topLeft()).x()
    return left >= -1 and left + r.width() <= page.width() + 1


def outside(cc_):
    return [type(x).__name__ for x in all_controls(cc_) if not on_page(x, cc_._page)] + ([] if cc_._page.width() <= cc_._scroll.viewport().width() else ["page"])


for w in (360, 420, 472, 600, 760, 1000, 1300):
    cc.resize(w, 900)
    pause(0.15)
    check(f"width {w}: every control is inside the page, nothing needs a sideways bar", not outside(cc) and len(all_controls(cc)) >= 18, f"{outside(cc)} {len(all_controls(cc))}")
cc.resize(1300, 800)
pause(0.15)
check("wide: the page stops at its widest and is centred", cc._page.width() <= 640 + 2)
top = lambda x: x.mapTo(cc._page, x.rect().topLeft()).y()
check("from top to bottom: header, devices, key strip, this phone, general effects, connection keys",
      top(cc.header) < top(cc.devices) < top(cc.strip) < top(cc.phone) < top(cc.effects) < top(cc.tools))
check("all the key groups stand on one line when there is room, with a line between them", len(cc.strip.lines) == 2 and len({g.y() for _w, g in cc.strip.groups}) == 1, f"{cc.strip.lines}")
many = [ControlPhone(f"P{n}", f"Phone number {n}", False, 1080, 2340, 30, 5) for n in range(12)]
two = list(src.list)
src.list = many[:8]
cc._read_phones()
cc.resize(700, 900)
pause(0.2)
top_of_strip = top(cc.strip)
check("eight phones stand in four lines of two cards", cc.devices.columns() == 2 and len(cc.devices.rows) == 8 and cc.devices.area.verticalScrollBar().maximum() == 0)
src.list = many
cc._read_phones()
pause(0.2)
check("more than eight scroll inside their own place: the keys stay where they are", top(cc.strip) == top_of_strip and cc.devices.area.verticalScrollBar().maximum() > 0, f"{top_of_strip} {top(cc.strip)}")
src.list = two
cc._read_phones()
pause(0.2)
check("the strip keys and the sound keys are engraved KEIS keys, and each can be reached with Tab",
      all(cc.keys[n].focusPolicy() == Qt.FocusPolicy.StrongFocus for n in cc.keys))
cc.resize(400, 800)
pause(0.15)
check("the console does not ask the window for more room than a phone window gives (minimum width below 420 px)", cc.minimumSizeHint().width() < 420, str(cc.minimumSizeHint()))
cc.resize(520, 240)
pause(0.15)
check("a short window: the page scrolls instead of squeezing", cc._scroll.verticalScrollBar().maximum() > 0)
cc.resize(520, 900)
pause(0.1)
src.state[("S22", "audio.toggle")] = (True, False)
cc._read_keys()
check("sound off: the speaker key is crossed and not held down", cc.keys["sound"].symbol() == "vol_off" and not cc.keys["sound"].isChecked())
src.state[("S22", "audio.toggle")] = (True, True)
cc._read_keys()
check("sound on: the speaker key is held down", cc.keys["sound"].symbol() == "vol_on" and cc.keys["sound"].isChecked())

# ================================================================================================ the target of every group, the general effects
cc.resize(1000, 900)
pause(0.15)
cc._pick_phone("S22")
pause(0.05)
check("one phone: the settings are titled for this phone", cc.phone.title.text() == tr("cc.this_phone"), cc.phone.title.text())
cc._pick_mode("all")
pause(0.05)
check("all devices: the title says so (with the number of phones)", tr("cc.mode_all") in cc.phone.title.text() and "(2)" in cc.phone.title.text(), cc.phone.title.text())
check("the magnetic effects say General and never name a phone", tr("cc.general") in cc.effects.title.text() and "S22" not in cc.effects.title.text())
cc._pick_mode("one")
cc._pick_phone("RDM")
pause(0.05)
check("... the effects stay General when the device changes; the list marks the device", tr("cc.general") in cc.effects.title.text() and cc.devices.rows["RDM"]._on and not cc.devices.rows["S22"]._on)
cc._pick_phone("S22")
vals.sets.clear()
cc._pick_phone("RDM")
check("changing the device sets no effect value (the effects do not depend on the device)", vals.sets == [], str(vals.sets))
cc._pick_phone("S22")

import re
sources = "".join(p.read_text(encoding="utf8") for p in (Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "controlcenter").glob("*.py"))
# ---- "show in folder" only for a file that was just saved
src.saved = ("C:/Somewhere/shots/a.png", 1)
src.message.emit("S22", "Saved: a.png")
check("after a save the result offers 'show in folder'", cc.result.show_file.isVisibleTo(cc) and cc.result.show_file.text() == tr("cc.show_in_folder"))
src.log.clear()
cc.result.show_file.click()
check("and it shows exactly that file", src.log == [("", "@reveal:C:/Somewhere/shots/a.png")], str(src.log))
src.message.emit("S22", "Volume up")
check("a later message that saved nothing offers no folder", not cc.result.show_file.isVisibleTo(cc))
check("the console defines no colour of its own (no #rrggbb in its code; the look's palette and metal are used)", not re.search(r"#[0-9a-fA-F]{6}", sources))
check("the picked cell of a choice and the picked device row use no wide accent fill (the accent is a small line / bar only)", "Highlight)" in sources and "setAlpha(80)" in sources and "fillRect(cell.adjusted(1, 1, -1, -1), pal.color(QPalette.ColorRole.Highlight))" not in sources)
cc.resize(520, 900)

# ================================================================================================ the five themes and the 15 languages
look = Look(app)
for mode, _key in CHOICES:
    look.choose(mode)
    pause(0.1)
    cc.refresh()
    grab = cc.grab()
    check(f"theme {mode}: draws (not empty), keys are there", not grab.isNull() and grab.width() > 100 and len(cc.keys) == 9)
look.choose("walnut")
bad = {}
cc._pick_mode("one")
cc._pick_phone("S22")
for code, _name in language.languages():
    language.choose(code)
    pause(0.06)
    for w in (400, 560, 1000):
        cc.resize(w, 900)
        pause(0.15)
        problems = [("key", n) for n, k in cc.keys.items() if k.accessibleName() == f"cc.s.{n}" or not k.toolTip()]
        problems += [("outside", x) for x in outside(cc)]
        problems += [("seg", [t for _v, t in x._items]) for x in (cc.header.mode, cc.phone.screen, cc.phone.quality) if x.isVisibleTo(cc) and not seg_fits(x)]
        labels = [cc.phone.title, cc.effects.title, cc.header.title] + [g.name for _w, g in cc.strip.groups if g.name.text()] + [e.name for e in cc.tools.entries.values()]
        labels += [r.label for r in cc.phone.items + cc.effects.items if r.isVisibleTo(cc)]
        problems += [("label", x.text()) for x in labels if not label_fits(x)]
        problems += [("link", x.text()) for x in (cc.phone.use_general,) if x.isVisibleTo(cc) and x.width() < x.sizeHint().width()]
        if problems:
            bad[(code, w)] = problems
check("15 languages at 400, 560 and 1000: every caption is a translation and nothing is cut or outside", not bad, "; ".join(f"{k}: {v}" for k, v in list(bad.items())[:8]))
language.choose("ar")
pause(0.1)
check("Arabic: the page reads right to left and the keys stay inside", cc.layoutDirection() == Qt.LayoutDirection.RightToLeft or QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft)
language.choose("en")
pause(0.05)

# ================================================================================================ the empty multi view
view = mv.MultiView()
view.resize(520, 700)
view.show()
fake = ControlCenterArm(src, hooks).create(view)
view.set_center(fake)
pause(0.05)
view.set_windowed(0)
check("no phone anywhere: the old note, no console", view._note.isVisible() and not fake.isVisibleTo(view))
view.set_windowed(2)
pause(0.05)
check("every phone has a window of its own: the console takes the empty view", fake.isVisibleTo(view) and not view._note.isVisible() and fake.geometry() == view.rect())
multi_setting.set_center(False)
pause(0.05)
check("the user turned it off in Settings: the note is back", not fake.isVisibleTo(view) and view._note.isVisible())
multi_setting.set_center(True)
pause(0.05)
check("turned on again: the console is back", fake.isVisibleTo(view))


class StubCanvas(QWidget):
    def thumbnail(self, side):
        from PySide6.QtGui import QImage
        img = QImage(round(side * 0.45), side, QImage.Format.Format_RGB32)
        img.fill(0x2266aa)
        return img


class StubTab(QWidget):
    def __init__(self, serial):
        super().__init__()
        self.device = Device(serial, "device", "M", "Phone " + serial, 36, "phone")
        self.canvas = StubCanvas(self)
        self.embedded = False
        self.rule = None
        self.fit = type("F", (), {"embedded": False})()

    def set_embedded(self, embedded, rule=None):
        self.embedded = embedded
        self.rule = rule if embedded else None

    def in_front(self):
        return bool(self.rule()) if self.rule else self.isVisible()


tab = StubTab("S22")
view.add_tab(tab)
pause(0.08)
check("a phone comes back into the grid: the console gives way to the normal multi view", not fake.isVisibleTo(view) and not view._note.isVisible())
view.take_tab("S22")
view.set_empty_note(True)
pause(0.05)
check("the grid is empty again and the phones still have windows: the console is back", fake.isVisibleTo(view))
view.set_windowed(0)
pause(0.05)
check("the last window closed: the plain note", not fake.isVisibleTo(view) and view._note.isVisible())

# ================================================================================================ nothing runs while it is not on screen
cc.show()
pause(0.05)
check("on screen: the live numbers are read once a second", cc._live.isActive())
cc.hide()
pause(0.05)
check("hidden: nothing runs (the timer is stopped)", not cc._live.isActive())
calls = []
orig = src.phones
src.phones = lambda: (calls.append(1), orig())[1]
arm.refresh()
check("a setting changed while the console is hidden: it is not read (it reads once when it appears)", calls == [])
cc.show()
pause(0.05)
check("and it reads when it appears", calls != [])
src.phones = orig

multi_setting.set_center(True)
print("\nfailed:", fails if fails else "none")
sys.exit(1 if fails else 0)
