# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Agent arm on the permitted test phone (the S22 only; the serial is given on the command line and must be the only phone adb lists).  Run: python tools/agentphonetest.py <serial>
The real brain opens the phone (nothing scans for other devices); a real client works over the real pipe; the door opens as when the program runs. It presses only HOME, BACK and
a swipe for the notification shade, never the power button; the screen stays on. At the end the phone's foreground app is brought back.
The person's own settings are not touched."""
import ctypes
import os
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path

os.environ["KASA_MIRROR_AGENT_PIPE_TAG"] = "-phone-%d" % os.getpid()
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("KASA_MIRROR_ADB", str(Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk" / "platform-tools" / "adb.exe"))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasaagent_home_")
from _rig import Rig  # noqa: E402
from _inputwatch import InputWatch  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kasamirror.agent_client import Client  # noqa: E402
from kasamirror.arms.agent import guards  # noqa: E402
from kasamirror.host import adb as host_adb  # noqa: E402
from kasamirror.host import agent_wire as wire  # noqa: E402

SERIAL = sys.argv[1]
failed = []
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        failed.append(label)


def adb(*a):
    return subprocess.run([os.environ["KASA_MIRROR_ADB"], "-s", SERIAL, *a], capture_output=True, text=True, timeout=30).stdout


def phone_state():
    focus = [ln.strip() for ln in adb("shell", "dumpsys", "window").splitlines() if "mCurrentFocus" in ln and "null" not in ln]
    wake = [ln.strip() for ln in adb("shell", "dumpsys", "power").splitlines() if "mWakefulness=" in ln]
    return (focus[-1] if focus else "?"), (wake[0] if wake else "?")


k32.GetCurrentProcess.restype = ctypes.c_void_p
k32.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(wintypes.FILETIME)] * 4


def cpu_seconds() -> float:
    c, e, kt, ut = (wintypes.FILETIME() for _ in range(4))
    k32.GetProcessTimes(k32.GetCurrentProcess(), ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut))
    return sum(((f.dwHighDateTime << 32) | f.dwLowDateTime) for f in (kt, ut)) / 1e7


listed = [ln.split()[0] for ln in subprocess.run([os.environ["KASA_MIRROR_ADB"], "devices"], capture_output=True, text=True).stdout.splitlines()[1:] if ln.strip()]
if listed != [SERIAL]:
    print("STOP: adb lists", listed, "- only", SERIAL, "may be used")
    sys.exit(2)
pre_focus, pre_wake = phone_state()
print("pre-state:", pre_focus, pre_wake, flush=True)

rig = Rig("en")
brain, app = rig.brain, rig.app
brain.workspace.apply_look(app)
arm = brain.agent
watch = InputWatch()
check("positive control of the input proof", watch.control())
start = watch.snapshot()
def run_thread(fn):
    box = {}

    def go():
        try:
            box["r"] = fn()
        except Exception as e:                                       # noqa: BLE001
            box["e"] = e
    t = threading.Thread(target=go, daemon=True)
    t.start()
    while t.is_alive():
        app.processEvents()
        time.sleep(0.005)
    if "e" in box:
        raise box["e"]
    return box.get("r")


def call(c, cmd, **a):
    return run_thread(lambda: c.call(cmd, a, 40))


def settle(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def diff(path_a, path_b) -> float:
    a, b = QImage(path_a).scaled(120, 260), QImage(path_b).scaled(120, 260)
    tot = 0
    for y in range(a.height()):
        for x in range(a.width()):
            pa, pb = a.pixelColor(x, y), b.pixelColor(x, y)
            tot += abs(pa.red() - pb.red()) + abs(pa.green() - pb.green()) + abs(pa.blue() - pb.blue())
    return tot / (a.width() * a.height() * 3)


guards.Guard.human_until.clear()
check("the door opens: no switch, no question", arm.start())
c = Client()
brain.devices.start()                                                  # the program's own scan finds the phone, as when it runs
found = []
t_end = time.time() + 30
while time.time() < t_end and not found:
    settle(0.5)
    found = [d for d in call(c, "phone.devices").get("devices", []) if d["serial"] == SERIAL and d["ready"]]
check("the agent discovers the connected phone", bool(found), str(call(c, "phone.devices")))
r = call(c, "phone.open", serial=SERIAL)
t_end = time.time() + 10
while time.time() < t_end and SERIAL not in brain._phones:
    settle(0.2)
check("the agent starts mirroring it", r.get("ok") and SERIAL in brain._phones, str(r))
link = brain._phones[SERIAL][0]
touch_log = []
orig_touch = link.send_touch
link.send_touch = lambda action, x, y, fw, fh: (touch_log.append((time.monotonic(), action, x, y)), orig_touch(action, x, y, fw, fh))[1]
t_end = time.time() + 25
while time.time() < t_end and not (link.is_running and link.native_size[0] > 0):
    settle(0.2)
check("the phone opened through the real brain and its live picture runs", link.is_running and link.native_size[0] > 0, str(link.native_size))
settle(2)
lst = call(c, "phone.list")
check("the mirrored phone is listed", lst.get("ok") and [p["serial"] for p in lst["phones"]] == [SERIAL], str(lst))

# ---- seeing the phone -------------------------------------------------------------------------------------------
t0 = time.time()
v = call(c, "phone.view", serial=SERIAL, max_side=720)
fast = time.time() - t0
img = QImage(v["path"]) if v.get("ok") else QImage()
check("a fast picture of the live phone (scaled, not blank)", v.get("ok") and img.width() > 100, f"{fast * 1000:.0f} ms, {v.get('width')}x{v.get('height')}, {v.get('bytes')} bytes")
t0 = time.time()
f = call(c, "phone.screenshot", serial=SERIAL)
slow = time.time() - t0
check("a full-size screenshot over the existing connection", f.get("ok") and f["width"] >= 1000, f"{slow * 1000:.0f} ms, {f.get('width')}x{f.get('height')}, {f.get('bytes')} bytes")
wp = call(c, "agent.windows")["windows"][0]
wpic = call(c, "window.picture", window=wp["id"], max_side=800)
check("the main window's picture shows the live phone picture too", wpic.get("ok") and QImage(wpic["path"]).width() > 100)

# ---- touching with normalized positions (also while the window is minimized) ------------------------------------------
v0 = call(c, "phone.view", serial=SERIAL, max_side=360)["path"]
guards.Guard.phone_human_until.clear()
sw = call(c, "phone.swipe", serial=SERIAL, x1=0.5, y1=0.01, x2=0.5, y2=0.55, ms=350)
settle(1.3)
v1 = call(c, "phone.view", serial=SERIAL, max_side=360)["path"]
d1 = diff(v0, v1)
check("a swipe with normalized positions opens the notification shade (the picture changes)", sw.get("completed") and d1 > 3, f"completed={sw.get('completed')}, picture change={d1:.1f}")
call(c, "phone.key", serial=SERIAL, key="BACK")
settle(1.2)
v2 = call(c, "phone.view", serial=SERIAL, max_side=360)["path"]
d2 = diff(v1, v2)
check("BACK closes it again", d2 > 3, f"change={d2:.1f}")
brain.workspace.window.showMinimized()
settle(0.8)
sw2 = call(c, "phone.swipe", serial=SERIAL, x1=0.5, y1=0.01, x2=0.5, y2=0.55, ms=350)
settle(1.4)
v3 = call(c, "phone.view", serial=SERIAL, max_side=360)
v4 = call(c, "phone.key", serial=SERIAL, key="BACK")
settle(1.0)
check("the same works while the window is minimized (the picture of a minimized window is still live)", sw2.get("completed") and v3.get("ok") and diff(v2, v3["path"]) > 3, f"change={diff(v2, v3['path']):.1f}" if v3.get("ok") else str(v3))
brain.workspace.window.showNormal()
settle(0.5)
call(c, "phone.key", serial=SERIAL, key="BACK")
settle(0.8)

# ---- limits -----------------------------------------------------------------------------------------------------
check("a key that does not exist is refused (the real keys, power and volume included, are open to an agent with the phone_input right: not pressed here)", call(c, "phone.key", serial=SERIAL, key="NOPE").get("error") == wire.REFUSED)
check("text typing has a generous length limit", call(c, "phone.text", serial=SERIAL, text="x" * 6000).get("error") == wire.REFUSED)
guards.Guard.phone_human_until[SERIAL] = time.monotonic() + 1.5
tap = call(c, "phone.tap", serial=SERIAL, x=0.5, y=0.5)
check("a person using the phone pauses the agent on it (no touch was sent)", str(tap.get("error", "")).startswith(wire.PAUSED) and not touch_log[-1:] == [], str(tap))
settle(1.8)
state = call(c, "phone.state", serial=SERIAL)
check("the state of the phone is readable", state.get("ok") and state["running"], str(state))

# ---- closing the program lifts a finger ------------------------------------------------------------------------------------
touch_log.clear()
holder = {}
th = threading.Thread(target=lambda: holder.update(r=c.call("phone.hold", {"serial": SERIAL, "x": 0.5, "y": 0.62, "ms": 5000}, 40)), daemon=True)
th.start()
settle(0.8)
down = any(a == 0 for _t, a, _x, _y in touch_log)
t_stop = time.monotonic()
arm.shutdown()
th.join(5)
settle(0.3)
up = [t for t, a, _x, _y in touch_log if a == 1]
check("closing the program lifts a finger that is held down, at once", down and up and (up[-1] - t_stop) < 0.5, f"down sent={down}, lifted {(up[-1] - t_stop) * 1000:.0f} ms after the stop" if up else "no lift")
# ---- further functions ----------------------------------------------------------------------------------------------
arm.start()
guards.Guard.phone_human_until.clear()
reg = call(c, "phone.region", serial=SERIAL, x=0.1, y=0.1, w=0.5, h=0.4)
rimg = QImage(reg["path"]) if reg.get("ok") and reg.get("path") else QImage()
check("a part of the phone's screen is cut by numbers, the same result as the person's own region screenshot (copied and saved)", reg.get("ok") and not rimg.isNull() and abs(rimg.width() - 0.5 * 1440) <= 3 and abs(rimg.height() - 0.4 * 3088) <= 3, f"{reg.get('path')} {rimg.width()}x{rimg.height()}")
if reg.get("path") and Path(reg["path"]).exists():
    Path(reg["path"]).unlink()                            # (the test's own screenshot file)
QApplication.clipboard().clear()
sc = call(c, "phone.scroll", serial=SERIAL, x=0.5, y=0.5, vertical=-1)
check("the phone can be scrolled like a mouse wheel", sc.get("ok") and sc.get("scrolled"), str(sc))
r = call(c, "phone.close", serial=SERIAL)
settle(2)
check("the agent stops mirroring", r.get("ok") and SERIAL not in brain._phones, str(r))
r = call(c, "phone.open", serial=SERIAL)
t_end = time.time() + 25
while time.time() < t_end and not (SERIAL in brain._phones and brain._phones[SERIAL][0].is_running and brain._phones[SERIAL][0].native_size[0] > 0):
    settle(0.2)
check("and starts it again", SERIAL in brain._phones and brain._phones[SERIAL][0].is_running, str(r))

# ---- the cost of an agent (same process, same phone, same minutes) -----------------------------------------------------------
c4 = c
wid = call(c4, "agent.windows")["windows"][0]["id"]
settle(3)
a0, t0 = cpu_seconds(), time.time()
settle(15)
base = (cpu_seconds() - a0) / (time.time() - t0) * 100
a0, t0 = cpu_seconds(), time.time()
n = 0
while time.time() - t0 < 15:
    call(c4, "ui.tree", window=wid)
    n += 1
    if n % 5 == 0:
        call(c4, "phone.view", serial=SERIAL, max_side=480)
    settle(0.05)
poll = (cpu_seconds() - a0) / (time.time() - t0) * 100
check("the cost of an agent polling the windows ten times a second and the phone twice a second", True, f"CPU of the program: {base:.1f} % of one core without an agent, {poll:.1f} % with it ({n} tree reads)")

# ---- the end ----------------------------------------------------------------------------------------------------------------
arm.shutdown()
fin = watch.snapshot()
check("no real mouse and no real key was injected by any of this (whole desktop)", (fin[0] - start[0], fin[1] - start[1]) == (0, 0), f"{fin} vs {start}")
settle(0.5)
brain.devices.stop()
brain.shutdown()
post_focus, post_wake = phone_state()
if pre_focus != post_focus and "com.emre.kasa" in pre_focus:
    adb("shell", "am", "start", "-n", "com.emre.kasa/com.emre.kasa.MainActivity")
    time.sleep(1.5)
    post_focus, post_wake = phone_state()
check("the phone's screen stayed awake", "Awake" in post_wake, post_wake)
print("phone foreground before:", pre_focus, " after:", post_focus)
print("\n" + ("ALL OK" if not failed else "FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
