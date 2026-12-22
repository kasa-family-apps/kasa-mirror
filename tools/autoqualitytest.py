# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Otomatik resolution: python tools/nophone.py autoqualitytest, or pass a serial directly for part 3.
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
physical_test = len(sys.argv) == 2 and not os.getenv("NOPHONE_LOG")
if physical_test:
    from _rig import Rig
    rig = Rig("tr")
    app = rig.app
else:
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication([])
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
run(4, auto, link, canvas, clock, 150.0, 0.95)
check("a short spike (4 s) changes nothing", link.sizes == [0, 1920])
run(1, auto, link, canvas, clock, 150.0, 0.95)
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
check("zoom does not override the learned limit (1264 fits in 1920)", link.sizes[-1] == 1920, str(link.sizes))
run(27, auto, link, canvas, clock, 8.0, 0.3)
check("motion at low load earns the next step", link.sizes[-1] == 0, str(link.sizes))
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

# Exercise the same timestamped metrics path as a real link, including a stalled GUI.
clock3, link3, canvas3 = Clock(), FakeLink(), FakeCanvas()
link3.serial = "INDEPENDENT"
canvas3.shown = 1000
sample = dict(sampled_at=0, lag_ms=150, changed_fps=30, last_reset=0)
link3.video_metrics = lambda: sample
watch = aq.AutoQuality(link3, canvas3, clock=clock3, load=lambda: 0.2)
watch.activate(0)
clock3.t += 6
sample["sampled_at"] = clock3.t
for _ in range(12):
    watch.poll()
    clock3.t += 1
check("one old overload is not repeated by the poll timer", link3.sizes == [0])
for _ in range(5):
    sample["last_reset"] = clock3.t
    watch.poll()
    clock3.t += 1
check("transport resets alone do not lower learned quality", link3.sizes == [0] and watch._cap == aq.TOP)
watch._load = lambda: 0.98
for _ in range(5):
    sample["last_reset"] = clock3.t
    watch.poll()
    clock3.t += 1
check("sustained host saturation with backlog lowers the cap", link3.sizes == [0, 1920])
watch._load = lambda: 0.2
canvas3.stream = 1920
sample.update(lag_ms=10, changed_fps=0)
clock3.t += 181
for _ in range(40):
    sample["sampled_at"] = clock3.t
    watch.poll()
    clock3.t += 1
check("still pictures do not prove room for a larger stream", link3.sizes == [0, 1920])
for i in range(60):
    sample["changed_fps"] = 30 if i % 2 else 0
    sample["sampled_at"] = clock3.t
    watch.poll()
    clock3.t += 1
check("intermittent motion allows recovery", link3.sizes == [0, 1920, 0])
watch.deactivate()
device_prefs.put(link3.serial, aq.PREF_CAP, "2")
watch.activate(960)
canvas3.stream = 960
sample["changed_fps"] = 0
watch._hold_until = clock3.t + aq.HOLD_S
clock3.t += aq.MIN_GAP_S
watch.poll()
check("known safe size is restored even on a still screen during hold", link3.sizes[-1] == 1920)
watch.deactivate()

# ---- no flipping: a window sized at the edge of a step, a raise that fails again, the old picture right after a change
clock4, link4, canvas4 = Clock(), FakeLink(), FakeCanvas()
link4.serial = "EDGE"
device_prefs.put("EDGE", aq.PREF_CAP, "")
edge = aq.AutoQuality(link4, canvas4, clock=clock4, load=lambda: 0.2)
canvas4.shown = 700.0                                    # needs the phone's own size (700 x 2.9 > 1920)
edge.activate(0)
for n in range(120):
    canvas4.shown = 655.0 if (n // 10) % 2 else 668.0    # the window is nudged around the 662 px edge of the step
    run(1, edge, link4, canvas4, clock4, 10.0, 0.2)
check("a window nudged around the edge of a step does not change the resolution", link4.sizes == [0], str(link4.sizes))
canvas4.shown = 600.0
run(12, edge, link4, canvas4, clock4, 10.0, 0.2)
check("clearly smaller: then it goes down", link4.sizes == [0, 1920], str(link4.sizes))
canvas4.shown = 1264.0
run(12, edge, link4, canvas4, clock4, 150.0, 0.95)       # overload: down, hold 180 s
first_hold = edge._hold_until - edge._last_switch
edge._raised_at = clock4.t                               # (as after a raise)
run(14, edge, link4, canvas4, clock4, 150.0, 0.95)
check("overloaded again soon after a raise: the next try waits twice as long", first_hold == aq.HOLD_S and edge._hold_until - edge._last_switch == 2 * aq.HOLD_S, f"{first_hold} {edge._hold_until - edge._last_switch}")
edge.deactivate()
canvas5 = FakeCanvas()
link5 = FakeLink()
link5.serial = "OLDPICTURE"
device_prefs.put("OLDPICTURE", aq.PREF_CAP, "")
old = aq.AutoQuality(link5, canvas5, clock=clock4, load=lambda: 0.2)
old.activate(0)
old._true = 3088
old._cur, old._settle_until = aq.TOP - 1, clock4.t + aq.SETTLE_S
old._cur, canvas5.stream = aq.TOP, 960                   # just switched up: the picture on screen is still the small one
clock4.t += 1
old.poll()
check("right after a change the old picture is not taken for the phone's own size", old._true == 3088, str(old._true))
old.deactivate()

if not physical_test:
    print("ALL OK (no phone)" if not fails else f"FAILED: {fails}")
    sys.exit(1 if fails else 0)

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
entries = ("general", "auto", "full", "high", "medium", "low")
check("the phone follows General (effective Full) and Auto is available",
      [k for k in entries if items[f"quality.{k}"].isChecked()] == ["general"] and quality.saved_level(serial) == "full")
check("Full: the stream is the phone's own size and nothing is being watched", max(link.native_size) == 3088 and not autoq.active)
ref = tab.fit.reference()[0]
zoom = round(60000 / (max(ref.width(), ref.height()) * cv.devicePixelRatioF()))
tab.fit.zoom_to(zoom)
pause(1.0)
physical = max(cv.picture_size()) * cv.devicePixelRatioF()
check("the actual picture calls for 1920, independently of monitor DPI", 1280 < physical * aq.USEFUL_OVERSAMPLE <= 1920,
      f"{zoom}%: {physical}px")
items["quality.auto"].setChecked(True)
pause(1.0)
check("Otomatik is stored for this phone and is the only checked entry", quality.saved_level(serial) == "auto"
      and [n for n in entries if items[f"quality.{n}"].isChecked()] == ["auto"])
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
