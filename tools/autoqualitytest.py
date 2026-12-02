# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Otomatik resolution (OTOMATIK-COZUNURLUK-01):  python tools/autoqualitytest.py <serial of a connected phone>
Part 1 (no phone): the decision itself, driven by made-up delays, loads and picture sizes with a made-up clock:
  the highest quality is kept; less is asked only for a size the eye cannot use or when the computer struggles; it goes up again when there is room, one step
  at a time, never a step that just overloaded it for three minutes; patience before every change and a minimum gap, so no flicker of reconnections
Part 2 (no phone): new installation -> Otomatik is the default for every phone; an installation that already had settings keeps Full; saved choices are kept
Part 3 (real phone, program's own code path, settings in a temporary folder): the menu, the memory per phone, a fixed choice switches the watching off,
  Otomatik starts at a size the remembered window needs, and the real stream follows the picture when the window is zoomed"""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb

_real = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if _real:
    os.environ["KASA_MIRROR_ADB"] = _real
_adb.reset_adb_cache()
from PySide6.QtCore import QObject, QSettings, Signal

BASE = os.environ["LOCALAPPDATA"]
from kasamirror.host import userdata as _ud
_s0 = QSettings(str(_ud.settings_file()), QSettings.Format.IniFormat)
_s0.setValue("resolution/default", "full")           # the real-phone part starts from an installation with Full as its default
_s0.sync()
from _rig import Rig

rig = Rig("tr")                                      # the program's own application object (also used by the made-up parts)
app = rig.app
from kasamirror.arms.viewer import autoquality as aq
from kasamirror.arms.viewer import quality
from kasamirror.host import adb, device_prefs, userdata

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


# ---- part 1: the decision
check("steps are the same four sizes the menu offers", set(aq.STEPS) == {960, 1280, 1920, 0} and set(quality.LEVELS.values()) == set(aq.STEPS))
check("a small picture (632 px) is useful up to 1920, not the phone's own 3088", aq.wanted(632, 3088) == 1920)
check("a picture of 300 px: 960 is plenty", aq.wanted(300, 3088) == 960)
check("a picture of 1264 px needs the phone's own size", aq.wanted(1264, 3088) == 0)
check("a phone no bigger than the step gets its own size", aq.wanted(500, 1600) == 0 and aq.wanted(632, 1280) == 0)
check("unknown phone size: the steps are used as they are", aq.wanted(632, 0) == 1920)


class FakeLink(QObject):
    stats = Signal(float, float)

    def __init__(self):
        super().__init__()
        self.serial = "FAKE-PHONE"
        self.sizes = []

    def set_max_size(self, v):
        self.sizes.append(v)


class FakeCanvas(QObject):
    def __init__(self):
        super().__init__()
        self.shown = 632.0
        self.stream = 3088

    def isVisible(self):
        return True

    def picture_size(self):
        return (self.shown * 0.4663, self.shown)

    def native_size(self):
        return (round(self.stream * 0.4663), self.stream)

    def devicePixelRatioF(self):
        return 1.0


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def run(seconds, auto, link, canvas, clock, lag, cpu):
    """One poll per second for `seconds`; the delay and load are what the made-up computer does at that moment."""
    for _ in range(int(seconds)):
        clock.t += 1.0
        link.stats.emit(30.0, lag(clock.t) if callable(lag) else lag)
        auto._load = (lambda c=cpu: c(clock.t) if callable(c) else c)
        auto.poll()
        if link.sizes:
            canvas.stream = link.sizes[-1] or 3088


device_prefs.put("FAKE-PHONE", aq.PREF_CAP, "")
clock, link, canvas = Clock(), FakeLink(), FakeCanvas()
auto = aq.AutoQuality(link, canvas, clock=clock, load=lambda: 0.2)
auto.activate(0)
check("it starts at the phone's own size (the highest quality)", link.sizes == [0] and auto.level == aq.TOP)
run(7, auto, link, canvas, clock, 10.0, 0.2)
check("a strong computer: for a few seconds nothing changes (patience before a change)", link.sizes == [0], str(link.sizes))
run(4, auto, link, canvas, clock, 10.0, 0.2)
check("after 8 s of a picture that cannot use 3088 px: down to 1920 (not further: the computer is fine)", link.sizes[-1] == 1920 and len(link.sizes) == 2, str(link.sizes))
run(40, auto, link, canvas, clock, 10.0, 0.2)
check("a strong computer keeps 1920 for as long as it likes (no unneeded lowering, no flicker)", link.sizes == [0, 1920], str(link.sizes))
# the computer struggles
run(20, auto, link, canvas, clock, 150.0, 0.95)
check("a struggling computer (delay 150 ms, load 95 %): one step down, after its patience", link.sizes[-1] == 1280, str(link.sizes))
n = len(link.sizes)
run(25, auto, link, canvas, clock, 150.0, 0.95)
check("still struggling: another step down only after the minimum gap, not at once", link.sizes[-1] == 960 and len(link.sizes) == n + 1, str(link.sizes))
n = len(link.sizes)
run(60, auto, link, canvas, clock, 150.0, 0.95)
check("never below the lowest size", link.sizes[-1] == 960 and len(link.sizes) == n, str(link.sizes))
# it recovers: the hold of three minutes first
run(85, auto, link, canvas, clock, 8.0, 0.3)
check("it has room again, but a step that overloaded it is not tried for three minutes", link.sizes[-1] == 960, str(link.sizes))
run(130, auto, link, canvas, clock, 8.0, 0.3)
check("after the hold and a long calm: up, one step at a time (first 1280)", link.sizes[4] == 1280 and link.sizes[-1] in (1280, 1920), str(link.sizes))
n = len(link.sizes)
run(100, auto, link, canvas, clock, 8.0, 0.3)
check("and another, step by step, up to what the picture can use (1920), then it stops", link.sizes[-1] == 1920 and len(link.sizes) <= n + 2, str(link.sizes))
n = len(link.sizes)
run(120, auto, link, canvas, clock, 8.0, 0.3)
check("a calm computer does not go beyond what the picture shown can use", link.sizes[-1] == 1920 and len(link.sizes) == n, str(link.sizes))
# the picture grows
canvas.shown = 1264.0
run(3, auto, link, canvas, clock, 8.0, 0.3)
check("zoom: a picture that would be stretched is served at once (the phone's own size)", link.sizes[-1] == 0, str(link.sizes))
check("the highest level that worked is remembered for this phone", device_prefs.get("FAKE-PHONE", aq.PREF_CAP) != "", device_prefs.get("FAKE-PHONE", aq.PREF_CAP))
check("every reason is on record", len(auto.log) == len(link.sizes) - 1 and all(why for _t, why, _s in auto.log), str([w for _t, w, _s in auto.log][:4]))
total = len(link.sizes)
check("through all of it: a modest number of reconnections", total <= 10, str(link.sizes))
auto.deactivate()
check("a fixed choice stops the watching", not auto.active)
# a computer that is struggling only because of the stream's own size must not shrink a picture that needs it
clock2, link2, canvas2 = Clock(), FakeLink(), FakeCanvas()
canvas2.shown = 1264.0
auto2 = aq.AutoQuality(link2, canvas2, clock=clock2, load=lambda: 0.95)
auto2.activate(0)
run(30, auto2, link2, canvas2, clock2, 150.0, 0.95)
check("a struggling computer lowers even a picture that needs the full size (the computer wins), but one step at a time", link2.sizes[:3] == [0, 1920, 1280], str(link2.sizes))

# ---- part 2: defaults
def settings_in(dirname):
    os.environ["LOCALAPPDATA"] = dirname
    return userdata.settings_file()


fresh = tempfile.mkdtemp()
settings_in(fresh)
check("a NEW installation (no settings file): Otomatik is the default", quality.default_level() == "auto" and quality.saved_level("ANY-PHONE") == "auto")
check("... and it is written down, so it stays", str(QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat).value("resolution/default")) == "auto")
old = tempfile.mkdtemp()
Path(settings_in(old)).parent.mkdir(parents=True, exist_ok=True)
Path(userdata.settings_file()).write_text("[window]\nmaximized=false\n", encoding="utf-8")
check("an installation that already had settings: Full stays the default for every phone", quality.default_level() == "full" and quality.saved_level("ANY-PHONE") == "full")
device_prefs.put("SAVED-PHONE", quality.PREF, "low")
check("a saved choice is never changed", quality.saved_level("SAVED-PHONE") == "low" and quality.saved_level("OTHER") == "full")
settings_in(fresh)
device_prefs.put("SAVED-PHONE", quality.PREF, "medium")
check("also in a new installation a saved choice wins; others get Otomatik", quality.saved_level("SAVED-PHONE") == "medium" and quality.saved_level("OTHER") == "auto")

# ---- part 3: a real phone
settings_in(BASE)                                    # the settings of the running program (Full as the default)
serial = sys.argv[1]
win = rig.window


def pause(x):
    t = time.time() + x
    while t > time.time():
        app.processEvents()
        time.sleep(0.01)


dev = next(d for d in adb.list_devices() if d.serial == serial)
tab = rig.open(dev)
link = rig.brain._phones[serial][0]
cv = tab.canvas
autoq = rig.brain.viewer._autos[serial]
end = time.time() + 40
while time.time() < end and not cv.native_size()[0]:
    pause(0.3)
pause(1.5)
items = {a.label: q for a, q in tab._items}
check("the View menu has the fifth entry; here Tam is checked (an installation with settings)", "quality.auto" in items and items["quality.full"].isChecked() and not items["quality.auto"].isChecked())
check("Full: the stream is the phone's own size and nothing is being watched", max(link.native_size) == 3088 and not autoq.active)
tab.fit.zoom_to(75)                           # a picture the eye cannot use 3088 pixels for: up to 662 px asks for 1920 (the phone at 100 % is 667 px on this monitor, just above that edge: so 75 %)
pause(1.0)
check("at 75 % the picture is small enough for the 1920 stream (at most 662 px at 2.9 times)", max(cv.picture_size()) * cv.devicePixelRatioF() * 2.9 <= 1920, str(cv.picture_size()))
aq.DOWN_SIZE_AFTER = 3
aq.MIN_GAP_S = 3.0
items["quality.auto"].setChecked(True)
pause(1.0)
check("Otomatik is stored for this phone and is the only checked entry", quality.saved_level(serial) == "auto"
      and [n for n in ("full", "high", "medium", "low", "auto") if items[f"quality.{n}"].isChecked()] == ["auto"])
check("the watching started", autoq.active)


def wait_stream(pred, secs=40):
    t = time.time() + secs
    while time.time() < t:
        app.processEvents()
        if pred(max(link.native_size)):
            return True
        time.sleep(0.05)
    return False


ok = wait_stream(lambda s: 1880 <= s <= 1930, 40)
check("the small picture does not use the phone's own size: the stream goes down to 1920 by itself", ok, str(link.native_size))
pause(2.0)
tab.fit.zoom_to(200)
t0 = time.time()
ok = wait_stream(lambda s: s == 3088, 40)
check("zoomed in to 200 %: the stream goes up to the phone's own size, quickly", ok, f"{time.time() - t0:.1f}s, {link.native_size}")
items["quality.low"].setChecked(True)
check("a fixed choice stops the watching", not autoq.active)
ok = wait_stream(lambda s: 940 <= s <= 968, 40)
check("Düşük: 960 as before", ok and quality.saved_level(serial) == "low", str(link.native_size))
items["quality.full"].setChecked(True)
ok = wait_stream(lambda s: s == 3088, 40)
check("Tam: the phone's own size as before", ok and quality.saved_level(serial) == "full", str(link.native_size))
pause(2.5)
check("nothing changes the size after a fixed choice", max(link.native_size) == 3088 and not autoq.active)
device_prefs.put(serial, quality.PREF, "auto")
device_prefs.put(serial, "view_portrait", "295,632")
fresh_link = rig.brain.link.open(dev)
rig.brain.viewer.create_canvas(fresh_link)
check("a new session with Otomatik starts with the size the remembered window can use", fresh_link._opts[0] == 1920 and quality.saved_level(serial) == "auto", str(fresh_link._opts))
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
