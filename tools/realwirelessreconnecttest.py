# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Owner-approved REAL phone test (never part of nophone.py): a wireless phone that is cut and comes back. The program's own tracker, wireless arm and first screen run on the
real adb; the phone is on Wi-Fi (wireless debugging, already authorised for this computer).
    python tools/realwirelessreconnecttest.py <adb serial of the wireless phone, as `adb devices` names it>
What it does: the program's settings are in a temporary folder (the phone is noted there as 'paired here', as KASA Mirror notes a phone it paired); the phone is mirrored in a tab; the
connection is cut from outside (`adb disconnect` of EVERY connection adb holds to the phone, twice: the phone is really gone until the program or adb connects it again); for about a minute every second the first screen's cards and adb's own list are looked
at. It must hold at EVERY look: the phone has ONE card (never two, never an old 'offline' leftover beside the ready one), and it comes back. Nothing on the phone is changed."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

_real = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-wlreconnect-")
if _real:
    os.environ["KASA_MIRROR_ADB"] = _real
_adb.reset_adb_cache()
from _rig import Rig  # noqa: E402
from kasamirror.arms.wireless import known  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import hardware_serial  # noqa: E402

serial = sys.argv[1]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app = rig.app
brain = rig.brain
model = next(d.model for d in adb.list_devices() if d.serial == serial)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.02)


def cards():
    """The first screen's cards of this phone: [(adb serial, state text)]."""
    picker = brain.workspace.window.picker
    return [(s, c.status.text()) for s, c in picker._cards.items() if c.device.model == model]


def adb_entries():
    return [(d.serial, d.state) for d in adb.list_devices() if d.model == model or hardware_serial(d.serial) == hardware_serial(serial)]


def sample(label):
    return {"label": label, "cards": cards(), "adb": adb_entries()}


known.remember(hardware_serial(serial))                                   # as KASA Mirror notes a phone it paired
brain.devices.start()
brain.wireless.start()
try:
    pause(6)
    first = cards()
    check("the phone is on the first screen with one card and is ready", len(first) == 1 and "Hazır" in first[0][1], str(first))
    device = next(d for d in brain.workspace._devices if d.model == model)
    brain.open_phone(device)
    pause(5)
    check("it is mirrored in a tab", brain.workspace.has_phone(device.serial))
    timeline, worst = [], 1
    def cut_all():
        """Every connection adb holds to this phone is cut at once (a real loss of the link: the phone is gone until something connects it again)."""
        return " | ".join(adb.disconnect(entry) for entry, _state in adb_entries())

    for step, cut in (("adb disconnect of every connection to the phone", cut_all), ("adb disconnect of every connection, again", cut_all)):
        t0 = time.time()
        out = cut()
        print(f"      cut ({step}): {getattr(out, 'stdout', out)!s:.80}", flush=True)
        back_at = None
        while time.time() - t0 < 45:
            pause(1)
            now = sample(step)
            timeline.append((round(time.time() - t0), now["cards"], now["adb"]))
            worst = max(worst, len(now["cards"]))
            ready_cards = [c for c in now["cards"] if "Hazır" in c[1] or "Yansıtılıyor" in c[1]]
            if back_at is None and ready_cards:
                back_at = round(time.time() - t0)
            if back_at is not None and time.time() - t0 > back_at + 12:
                break
        check(f"cut by '{step}': the phone is ready again", back_at is not None, f"after {back_at} s" if back_at is not None else "never within 45 s")
    for t, c, a in timeline:
        print(f"      t+{t:>2}s  cards={[(s[:24], st) for s, st in c]}  adb={[(s[:24], st) for s, st in a]}")
    check("at every look the phone had ONE card (no second card, no old 'offline' leftover)", worst == 1, f"most cards at once: {worst}")
    final = cards()
    check("at the end: one card, ready or mirrored", len(final) == 1 and any(k in final[0][1] for k in ("Hazır", "Yansıtılıyor")), str(final))
finally:
    brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
os._exit(1 if fails else 0)
