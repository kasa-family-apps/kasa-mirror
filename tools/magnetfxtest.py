# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The effects of magnetic windows (MANYETIK-EFEKT-01):  python tools/magnetfxtest.py
Part 1: the choices (defaults, kept between runs, wrong values refused, reset).  Part 2: the nine combinations (3 looks x 3 sounds) on a window pair that approaches, joins and parts:
the picture is drawn only where the windows face each other and never over a phone's picture, the sound follows the pull and the join, the stage places itself above the pair without the
focus or the mouse.  Part 3: picture and sound are independent (either off, both off).  Part 4: idle costs nothing (clock stopped, window hidden, sound device given back).
Part 5: a PC without a sound device.  Part 6: what is drawn and what it costs (the effect window against the whole of both windows).
The sound is played for real but very quietly (volume 10)."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-fx-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.magnetfx import MagnetFxArm, prefs
from kasamirror.arms.magnetfx import sound as snd
from kasamirror.arms.magnetfx.stage import INSET, MARGIN
from kasamirror.ports import FxPair, magnet_fx

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.004)


# ================================================================================================================================ 1: the choices
check("defaults: picture and sound on, first look, first sound, volume 50, intensity 100", [prefs.get(n) for n in ("visual", "sound", "visual_kind", "sound_kind", "volume", "intensity")] == [True, True, 0, 0, 50, 100])
for name, value in (("visual", False), ("sound", False), ("visual_kind", 2), ("sound_kind", 1), ("volume", 30), ("intensity", 150)):
    prefs.put(name, value)
prefs.forget()                                                         # as at the next start: read from settings.ini again
check("the choices are kept between runs", [prefs.get(n) for n in ("visual", "sound", "visual_kind", "sound_kind", "volume", "intensity")] == [False, False, 2, 1, 30, 150])
check("a wrong value is refused (a look that does not exist, a volume of 101 %, an intensity of 49 %); every whole percent inside the range is accepted", prefs.put("visual_kind", 7) is False and prefs.put("volume", 101) is False and prefs.put("intensity", 49) is False
      and prefs.get("visual_kind") == 2 and prefs.get("volume") == 30 and prefs.put("volume", 37) and prefs.put("intensity", 51) and prefs.get("volume") == 37)
prefs.put("volume", 30)
prefs.put("intensity", 150)
arm = MagnetFxArm()
told = []
arm.changed.connect(lambda: told.append(1))
arm.reset()
check("reset: everything back to the defaults and the arm says so", [prefs.get(n) for n in ("visual", "sound", "visual_kind", "sound_kind", "volume", "intensity")] == [True, True, 0, 0, 50, 100] and told)
check("the choices offered: 3 looks, 3 sounds, each with a label; the two levels are ranges: volume 0-100, intensity 50-150", [len(arm.choices(n)) for n in ("visual_kind", "sound_kind")] == [3, 3] and arm.range("volume") == (0, 100) and arm.range("intensity") == (50, 150)
      and all(label for n in ("visual_kind", "sound_kind") for _v, label in arm.choices(n)))
stage = arm.stage
from PySide6.QtCore import Qt
check("... flags: tool window, no frame, transparent for input, no focus; show without activating", bool(stage.overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput) and bool(stage.overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
      and bool(stage.overlay.windowFlags() & Qt.WindowType.FramelessWindowHint) and stage.overlay.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating) and stage.overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))

# ================================================================================================================================ 2: nine combinations
placed = []
SCALE = 1.0
A_RECT = (100, 100, 400, 700)


def pair_at(gap: float, scale: float = SCALE):
    """B on A's right, `gap` logical px away (physical rectangles, as the workspace sends them)."""
    k = scale
    a = tuple(round(v * k) for v in A_RECT)
    b = tuple(round(v * k) for v in (400 + gap, 160, 660 + gap, 620))
    return [FxPair(a, b, k, lambda hwnd: placed.append(hwnd))]


def interior_clear(img: QImage, origin: QPoint, rects, scale: float = 1.0) -> bool:
    """No glow at all deeper than INSET px inside a window (the phone picture stays clear)."""
    for r in rects:
        l, t, rr, b = (v / scale for v in r)
        for x in range(int(l + INSET + 2), int(rr - INSET - 2), 7):
            for y in range(int(t + INSET + 2), int(b - INSET - 2), 7):
                px, py = x - origin.x(), y - origin.y()
                if 0 <= px < img.width() and 0 <= py < img.height() and QImage.pixelColor(img, px, py).alpha() > 0:
                    return False
    return True


def render(stage_):
    r = stage_.region()
    img = QImage(r.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    stage_.draw(p, r.topLeft(), r.size())
    p.end()
    return img, r.topLeft()


def lit(img, step=3):
    n = 0
    for x in range(0, img.width(), step):
        for y in range(0, img.height(), step):
            if img.pixelColor(x, y).alpha() > 0:
                n += 1
    return n


def journey(seconds_each=0.45):
    """approach 130 -> 70 -> 30 px, join (0), stay, part to 60, publish nothing: what the workspace does during one drag. Returns what was seen."""
    seen = {"visible": False, "busy": False, "audio_open": False, "lit": 0, "clear": True, "region_ok": True}
    for gap in (130, 70, 30):
        end = time.time() + seconds_each
        while time.time() < end:
            stage.set_pairs(pair_at(gap))
            app.processEvents()
            time.sleep(0.008)
            seen["visible"] |= stage.overlay.isVisible()
            seen["busy"] |= stage.synth.busy()
            seen["audio_open"] |= stage.audio.open
    for gap in (0, 0):
        end = time.time() + 0.25
        while time.time() < end:
            stage.set_pairs(pair_at(gap))
            app.processEvents()
            time.sleep(0.008)
    if stage.visual_on and stage.region() is not None:
        stage.set_pairs(pair_at(0))
        pump(0.08)
        img, o = render(stage)
        seen["lit"] = lit(img)
        seen["clear"] = interior_clear(img, o, stage.field.rects)
        r = stage.region()
        l, t, rr, b = stage.field.rects[0]
        seen["region_ok"] = r.width() < (660 - 100) + 2 * MARGIN and r.contains(400, 400)     # smaller than both windows together, and it holds the seam
    for gap in (20, 60, 100):
        end = time.time() + 0.15
        while time.time() < end:
            stage.set_pairs(pair_at(gap))
            app.processEvents()
            time.sleep(0.008)
    stage.set_pairs([])
    return seen


LOOKS = ("Blue Arc", "Plasma Curtain", "Spark Bridge")
SOUNDS = ("Magnetic Pulse", "Electric Arc", "Plasma Fusion")
for v in range(3):
    for s in range(3):
        for name, value in (("visual", True), ("sound", True), ("visual_kind", v), ("sound_kind", s), ("volume", 10), ("intensity", 100)):
            arm.set(name, value)
        placed.clear()
        seen = journey()
        joined = seen["lit"] > 0
        check(f"{LOOKS[v]} + {SOUNDS[s]}: the effect window shows, something is drawn at the join, the sound is on", seen["visible"] and joined and seen["busy"], str(seen))
        check(f"{LOOKS[v]} + {SOUNDS[s]}: the phone pictures stay clear (glow bleeds at most {INSET} px into a window); the window is smaller than both windows together", seen["clear"] and seen["region_ok"])
        check(f"{LOOKS[v]} + {SOUNDS[s]}: the effect window was placed (above the pair, through the workspace's own call)", placed and all(h == int(stage.overlay.winId()) for h in placed), f"{len(placed)} placements")
        pump(0.5)

# ================================================================================================================================ 3: independence
arm.set("visual_kind", 0)
arm.set("sound_kind", 0)
arm.set("visual", False)
arm.set("sound", True)
seen = journey(0.3)
check("picture off, sound on: no effect window ever shown, the sound works", not seen["visible"] and seen["busy"] and seen["audio_open"], str(seen))
arm.set("visual", True)
arm.set("sound", False)
seen = journey(0.3)
check("picture on, sound off: the effect window works, the sound device is never opened and nothing is played", seen["visible"] and seen["lit"] > 0 and not seen["audio_open"], str(seen))
stage.synth.render(960)                                                # (the first chunk after muting is the short fade-out)
check("... the synthesiser is silent (muted)", max(abs(v) for v in stage.synth.render(480)) == 0)
arm.set("visual", False)
arm.set("sound", False)
stage.set_pairs(pair_at(40))
pump(0.2)
check("both off: the clock never starts, nothing is shown or heard", not stage.timer.isActive() and not stage.overlay.isVisible() and not stage.audio.open)
arm.set("visual", True)
arm.set("sound", True)

# ================================================================================================================================ 4: idle costs nothing
journey(0.2)
pump(1.8)
check("after the effect has faded: the clock stopped, the effect window hidden", not stage.timer.isActive() and not stage.overlay.isVisible())
check("... and the sound device was given back after a moment of silence", not stage.audio.open)
from PySide6.QtCore import QEventLoop, QTimer
cpu0, t0 = time.process_time(), time.time()
loop = QEventLoop()
QTimer.singleShot(2000, loop.quit)                                     # a real wait: no polling of our own in the sample
loop.exec()
idle_cpu = (time.process_time() - cpu0) / (time.time() - t0) * 100
check("idle: this process uses almost no processor for the effects (a 2 s sample)", idle_cpu < 2.0, f"{idle_cpu:.2f} % of a core")

# ================================================================================================================================ 5: no sound device
from kasamirror.host import waveout
real_start = waveout.WaveOutPlayer.start
waveout.WaveOutPlayer.start = lambda self: False
try:
    arm.set("visual", True)
    arm.set("sound", True)
    seen = journey(0.25)
    check("a PC without a sound device: nothing breaks, the picture still works", seen["visible"] and seen["lit"] > 0 and not stage.audio.open and stage.audio.error != "", stage.audio.error)
finally:
    waveout.WaveOutPlayer.start = real_start
pump(0.6)

# ================================================================================================================================ 6: scale, cost
arm.set("visual_kind", 0)
placed.clear()
stage.set_pairs(pair_at(40, 1.5))
pump(0.3)
r = stage.region()
check("a monitor at 150 %: the rectangles are converted to logical pixels (the window sits where the seam is)", r is not None and r.contains(int(400), int(400)), str(r))
stage.set_pairs([])
pump(0.7)
print("--- cost (offscreen painting; the effect window against the whole of both windows)")
for v in range(3):
    arm.set("visual_kind", v)
    stage.field.__init__()
    stage.field.density = 1.0
    times_region, times_union, areas = [], [], []
    for step in range(120):
        gap = max(0.0, 130 - step * 1.3)
        p = pair_at(gap)[0]
        a_, b_ = tuple(x / 1.0 for x in p.a), tuple(x / 1.0 for x in p.b)
        stage.field.step(1 / 60, a_, b_)
        stage.effect.step(1 / 60, stage.field)
        if stage.region() is None:
            continue
        rg = stage.region()
        img = QImage(rg.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        c0 = time.perf_counter()
        q = QPainter(img)
        stage.draw(q, rg.topLeft(), rg.size())
        q.end()
        times_region.append((time.perf_counter() - c0) * 1000)
        ur = QImage(rg.size().expandedTo(rg.size()), QImage.Format.Format_ARGB32_Premultiplied)
        un = stage.field.rects
        wide = QImage(max(r_[2] for r_ in un) - min(r_[0] for r_ in un) + 160, max(r_[3] for r_ in un) - min(r_[1] for r_ in un) + 160, QImage.Format.Format_ARGB32_Premultiplied)
        wide.fill(0)
        c0 = time.perf_counter()
        q = QPainter(wide)
        stage.draw(q, QPoint(min(r_[0] for r_ in un) - 80, min(r_[1] for r_ in un) - 80), wide.size())
        q.end()
        times_union.append((time.perf_counter() - c0) * 1000)
        areas.append((rg.width() * rg.height(), wide.width() * wide.height()))
    times_region.sort()
    times_union.sort()
    n = len(times_region)
    mean_r, mean_u = sum(times_region) / n, sum(times_union) / n
    print(f"      {LOOKS[v]:15s} effect window: mean {mean_r:5.2f} ms  p95 {times_region[int(n * .95)]:5.2f} ms   |   whole of both windows: mean {mean_u:5.2f} ms  p95 {times_union[int(n * .95)]:5.2f} ms   (budget 16.67 ms)")
    ar = sum(a for a, _u in areas) / len(areas)
    au = sum(u for _a, u in areas) / len(areas)
    check(f"{LOOKS[v]}: the effect window covers {ar / 1000:.0f}k px instead of {au / 1000:.0f}k px (both windows together): every frame that is handed to Windows is that much smaller", ar < 0.6 * au, f"{ar / au:.2f}")

arm.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
