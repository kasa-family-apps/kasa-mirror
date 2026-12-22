# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Owner-approved REAL phone test (never part of nophone.py):  python tools/realrotationtest.py <adb serial>
Rotation restore, and the stay-awake keeper (it writes no setting; it gives back an earlier version's screen timeout), on one real, USB-connected phone, with the program's own code and the real adb.
  * the program's notes live in a temporary folder, so the owner's own KASA Mirror settings are not touched
  * the phone's three settings are read first and put back exactly in a finally block, whatever happens
  * "the user" is simulated with plain adb settings writes (a real change: Android gives the row a new id)
Nothing is mirrored, nothing wakes or unlocks the phone, no file or app is touched."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SERIAL = sys.argv[1]
FOLDER = tempfile.mkdtemp(prefix="kasa-realrot-")
os.environ["LOCALAPPDATA"] = FOLDER
os.environ["KASA_MIRROR_ADB"] = os.path.join(os.environ.get("ANDROID_REAL_ADB") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools"), "adb.exe")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication  # noqa: E402

from kasamirror.arms import controls  # noqa: E402
from kasamirror.arms.controls import awake_keeper as ak, awake_restore as rs, phone_rotation as rot  # noqa: E402
from kasamirror.host import adb, device_prefs  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

app = QApplication([])
fails = []
ADB = os.environ["KASA_MIRROR_ADB"]


def sh(command):
    return subprocess.run([ADB, "-s", SERIAL, "shell", command], capture_output=True, text=True, timeout=20).stdout.strip()


def get(key):
    return sh(f"settings get system {key}")


def put(key, value):
    sh(f"settings delete system {key}" if value == "null" else f"settings put system {key} {value}")


def state():
    return (get("accelerometer_rotation"), get("user_rotation"))


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def wait(predicate, seconds=10):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(.1)
    return predicate()


class Link:
    """The same shell path the program uses for a connected phone; only 'rotation' (the mirror's) is a plain number here."""
    rotation = 0

    def __init__(self):
        self.serial = SERIAL

    def shell_result(self, command, timeout):
        return adb.shell_output(command, SERIAL, timeout)


def pending():
    return device_prefs.get(SERIAL, rot.PENDING, "")


def display_rotation():
    text = sh("dumpsys window displays | grep -m1 -o 'rotation=[0-9]'")
    return text


ORIGINAL = {k: get(k) for k in ("accelerometer_rotation", "user_rotation", "screen_off_timeout")}
print("phone before:", ORIGINAL, "| model:", sh("getprop ro.product.model"), "| android", sh("getprop ro.build.version.release"), flush=True)
try:
    base = (ORIGINAL["accelerometer_rotation"], ORIGINAL["user_rotation"])

    def reset():
        put("accelerometer_rotation", base[0])
        put("user_rotation", base[1])

    # R1 normal close
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    during = state()
    check("R1 the program turns the phone: automatic rotation off and the angle set", during == ("0", "1"), str(during))
    check("R1 the note is written before the phone is touched and holds the earlier values", bool(pending()), pending())
    f.close()
    check("R1 closing gives back exactly the earlier values and removes the note", state() == base and not pending(), f"{state()} {pending()}")

    # R2 the user turns the angle meanwhile
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    put("user_rotation", "3")
    f.close()
    check("R2 an angle the user chose meanwhile is kept; the switch we changed is given back", state() == (base[0], "3") and not pending(), f"{state()} {pending()}")
    reset()

    # R3 the user switches auto-rotate on meanwhile
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    put("accelerometer_rotation", "1")
    f.close()
    check("R3 the user's own auto-rotate choice is kept, our angle is given back", state() == ("1", base[1]) and not pending(), f"{state()} {pending()}")
    reset()

    # R4 the user changes and returns to the same value (new row id)
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    put("accelerometer_rotation", "1")
    put("accelerometer_rotation", "0")
    f.close()
    check("R4 same value but a newer Android row (user touched it): not ours to change", state() == ("0", base[1]) and not pending(), f"{state()} {pending()}")
    reset()

    # R5 the program dies without closing; the next start gives back
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    note = pending()
    del f
    again = rot.PhoneRotation(Link())
    check("R5 a session that never closed: the note survives", bool(note))
    check("R5 the next start gives the phone back on its own", wait(lambda: state() == base and not pending()), f"{state()} {pending()}")
    again.close()

    # R6 the program dies, the user changes things, the next start must not overwrite
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    del f
    put("accelerometer_rotation", "1")
    put("user_rotation", "2")
    again = rot.PhoneRotation(Link())
    check("R6 changes made by the user after a lost session are never overwritten", wait(lambda: not pending()) and state() == ("1", "2"), f"{state()} {pending()}")
    again.close()
    reset()

    # R7 scan recovery through the arm (a phone connects and a note is waiting)
    f = rot.PhoneRotation(Link())
    f._turn_to(1)
    del f
    arm = controls.ControlsArm()
    arm.set_devices([Device(SERIAL, "device", "SM_S908B")])
    check("R7 the controls arm gives back a waiting note when the phone shows up in the device list", wait(lambda: state() == base and not pending()), f"{state()} {pending()}")
    arm.set_devices([])

    # R8 the real screen: rotate then restore, as the user sees it
    f = rot.PhoneRotation(Link())
    f.rotate(1) if False else f._turn_to(1)
    shown = sh("dumpsys window displays | grep -E -m3 'mCurrentRotation|mRotation|rotation='")
    f.close()
    after = sh("dumpsys window displays | grep -E -m3 'mCurrentRotation|mRotation|rotation='")
    print("      display while turned:", shown.replace("\n", " | "))
    print("      display after close :", after.replace("\n", " | "))
    check("R8 the real settings are the earlier ones after the last close", state() == base, str(state()))

    # ---- stay awake: no setting is written; what an earlier version left behind is given back, a value the user set since is not touched
    dev = Device(SERIAL, "device", "SM_S908B", kind="phone")
    timeout0 = ORIGINAL["screen_off_timeout"]
    keeper = ak.AwakeKeeper()
    keeper.set_devices([dev])
    keeper.set_enabled(True)
    time.sleep(8)
    check("A1 switch on: the phone's own screen timeout is exactly as it was (a signal changes no setting)", get("screen_off_timeout") == timeout0, get("screen_off_timeout"))
    keeper.shutdown()
    keeper.set_enabled(False)
    check("A1 switch off: still as it was", get("screen_off_timeout") == timeout0, get("screen_off_timeout"))

    phone = sh("getprop ro.serialno")
    put("screen_off_timeout", str(rs.FOREVER_MS))                   # what the previous version left, with its note
    device_prefs.put(phone, rs.PENDING, "120000")
    k2 = ak.AwakeKeeper()
    k2.set_devices([dev])
    k2.wait(15)
    check("A2 an earlier version's value is given back once", get("screen_off_timeout") == "120000" and device_prefs.get(phone, rs.PENDING) == "", get("screen_off_timeout"))
    put("screen_off_timeout", "90000")                              # the user's own value, with a stale note
    device_prefs.put(phone, rs.PENDING, "45000")
    k3 = ak.AwakeKeeper()
    k3.set_devices([dev])
    k3.wait(15)
    check("A3 a value the user set since is not overwritten (the note is dropped)", get("screen_off_timeout") == "90000" and device_prefs.get(phone, rs.PENDING) == "", get("screen_off_timeout"))
finally:
    put("accelerometer_rotation", ORIGINAL["accelerometer_rotation"])
    put("user_rotation", ORIGINAL["user_rotation"])
    put("screen_off_timeout", ORIGINAL["screen_off_timeout"])
    now = {k: get(k) for k in ORIGINAL}
    print("phone after :", now, "| identical to before:", now == ORIGINAL, flush=True)
    if now != ORIGINAL:
        fails.append("phone not back to its earlier settings")
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
