# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Owner-approved REAL phone test (never part of nophone.py): the real window, the real mirror session, the real rotation buttons' code path.
    python tools/realwindowrotationtest.py <adb serial> <scenario>
scenarios:  both   turn left, turn back right, close the window: the program itself must give the phone's settings back
            user   turn left, the user changes the angle on the phone, close the window: the user's angle stays, the switch is given back
            auto   turn left twice, the user switches auto-rotate on, close the window: the user's switch stays, the angle is given back
The program's notes and settings live in a temporary folder (the owner's own KASA Mirror settings are not touched).
The phone's rotation settings are read first and put back exactly in a finally block."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

_real = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-realwin-")
if _real:
    os.environ["KASA_MIRROR_ADB"] = _real
_adb.reset_adb_cache()
from _rig import Rig  # noqa: E402
from kasamirror.arms.controls import phone_rotation as rot  # noqa: E402
from kasamirror.host import adb, device_prefs  # noqa: E402

serial, scenario = sys.argv[1], sys.argv[2]
fails = []


def sh(command):
    return adb.run(["shell", command], serial).stdout.strip()


def state():
    return (sh("settings get system accelerometer_rotation"), sh("settings get system user_rotation"))


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


ORIGINAL = {k: sh(f"settings get system {k}") for k in ("accelerometer_rotation", "user_rotation")}
base = (ORIGINAL["accelerometer_rotation"], ORIGINAL["user_rotation"])
rig = Rig()
app, window = rig.app, rig.window


def pause(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(.01)


def wait(predicate, seconds=12):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if predicate():
            return True
        time.sleep(.05)
    return predicate()


try:
    device = next(d for d in adb.list_devices() if d.serial == serial)
    view = rig.open(device)
    check("the real mirror session starts", wait(lambda: view.link.native_size not in (None, (0, 0)), 30), str(view.link.native_size))
    pause(2)
    rotation = rig.controls(serial).rotation
    rotation.rotate(+1)
    check("turn left: the phone is turned (automatic off, angle 1) and the session follows", wait(lambda: state() == ("0", "1") and view.link.rotation == 1), f"{state()} session {view.link.rotation}")
    print("      note while turned:", device_prefs.get(serial, rot.PENDING, ""), flush=True)
    if scenario == "both":
        rotation.rotate(-1)
        check("turn back right: angle 0 again, the note still held", wait(lambda: state()[1] == "0" and view.link.rotation == 0), f"{state()} session {view.link.rotation}")
    elif scenario == "user":
        pause(1)
        sh("settings put system user_rotation 3")
        pause(1)
    elif scenario == "auto":
        rotation.rotate(+1)
        check("turn left again: angle 2", wait(lambda: state()[1] == "2"), str(state()))
        pause(1)
        sh("settings put system accelerometer_rotation 1")
        pause(1)
    window.close()
    expected = {"both": base, "user": (base[0], "3"), "auto": ("1", base[1])}[scenario]
    check("after closing the window the program itself has given back what was its to give", wait(lambda: state() == expected and not device_prefs.get(serial, rot.PENDING, ""), 20),
          f"{state()} expected {expected} note '{device_prefs.get(serial, rot.PENDING, '')}'")
finally:
    for key, value in ORIGINAL.items():
        sh(f"settings delete system {key}" if value == "null" else f"settings put system {key} {value}")
    now = {k: sh(f"settings get system {k}") for k in ORIGINAL}
    print("phone after:", now, "| identical to before:", now == ORIGINAL, flush=True)
    if now != ORIGINAL:
        fails.append("phone not back to its earlier settings")
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
