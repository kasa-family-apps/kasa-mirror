# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How fast phones come onto the list (PERFORMANS-GECIKME-01), without phones:  python tools/trackertest.py
A card at once ("preparing"), one command per phone, no phone waiting for another, no half-known second card of a phone on Wi-Fi, asking again after silence,
the list read at once when adb reports a change, and the answers of the one command read correctly (also a reply that breaks off). adb is replaced in memory."""
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-trk-")
import socket as _socket
_s = _socket.socket()
_s.bind(("127.0.0.1", 0))
os.environ["ANDROID_ADB_SERVER_PORT"] = str(_s.getsockname()[1])          # a port nobody listens on: this test never looks at the real adb server
_s.close()
from PySide6.QtCore import QCoreApplication, Qt

from kasamirror.arms.devices import capability, change_watch, tracker as T
from kasamirror.host import adb
from kasamirror.ports import Device

app = QCoreApplication.instance() or QCoreApplication([])
adb.server_listening = lambda timeout=0.25: True          # (the server is made ready before the readers start: here it always is, and no real server is looked at)
adb.start_server = lambda wait=4.0: True
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def wait(predicate, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


# ---- the one command and its answers
PANEL = 'DisplayDeviceInfo{"Built-in Screen": uniqueId="local:1", 1440 x 3088, modeId 1, density 560, 500.5 x 501.2 dpi'


def reply(parts, cut=False):
    text = "".join(f"{p}\n\nKM_PART\n" for p in parts)
    return text + ("half an answ" if cut else "")


sent = []
full = ["My Phone", "SM-X", "36", "phone,nosdcard", "Physical size: 1440x3088", PANEL]


def answering(parts, cut=False, timeout=False):
    def run(args, serial=None, timeout_=20, **kw):
        sent.append((serial, args))
        if timeout:
            raise subprocess.TimeoutExpired("adb", 16, output=reply(parts, cut).encode())
        return subprocess.CompletedProcess(args, 0, reply(parts, cut), "")
    return lambda args, serial=None, timeout=20: run(args, serial)


real_run = adb.run
adb.run = answering(full)
name, facts = capability.describe("S1")
check("one command per phone brings the name and every fact", len(sent) == 1 and name == "My Phone" and facts["api_level"] == 36 and facts["kind"] == "phone" and facts["unsupported"] == ""
      and facts["panels"] == ((1440, 3088, 500.5, 501.2),), str((len(sent), name, facts)))
adb.run = answering(["null", "SM-X", "28", "tablet", "Physical size: 800x1280", ""])
name, facts = capability.describe("S1")
check("no name given: the model; an old Android is said to be too old", name == "SM-X" and facts["unsupported"] == "dev.too_old" and facts["kind"] == "tablet", str((name, facts)))
adb.run = answering(["W", "SM-W", "34", "watch", "Physical size: 400x400", ""])
check("a watch is not supported", capability.describe("S1")[1]["unsupported"] == "dev.watch")
adb.run = answering(["TV", "M", "34", "tv", "", ""])
check("no screen reported is said", capability.describe("S1")[1]["unsupported"] == "dev.no_screen")
adb.run = answering(full[:5], cut=True, timeout=True)
name, facts = capability.describe("S1")
check("a reply that breaks off keeps what arrived complete (only the screen sizes are missing)", name == "My Phone" and facts["api_level"] == 36 and facts["panels"] == (), str(facts))
adb.run = answering(full[:2], timeout=True)
name, facts = capability.describe("S1")
check("a phone that stops after the name: no verdict, asked again later", name == "My Phone" and facts["api_level"] == 0 and facts["unsupported"] == "", str(facts))
adb.run = real_run

# ---- the tracker
listed = [Device("AAA111", "device", "M1"), Device("BBB222", "device", "M2")]
asked, gates = [], {"AAA111": threading.Event(), "BBB222": threading.Event()}
answers = {"AAA111": ("Phone A", {"api_level": 36, "kind": "phone", "unsupported": "", "notice": ""}),
           "BBB222": ("Phone B", {"api_level": 34, "kind": "tablet", "unsupported": "", "notice": ""})}


def slow(serial):
    asked.append(serial)
    gates[serial].wait(10)
    return answers[serial]


class NoWatch:
    def __init__(self, changed):
        self.changed = changed

    def start(self):
        pass

    def stop(self):
        pass


real = (adb.list_devices, capability.describe, T.ChangeWatch)
adb.list_devices = lambda: list(listed)
capability.describe = slow
T.ChangeWatch = NoWatch
tr = T.DeviceTracker(interval=30.0)
seen = []
tr.changed.connect(lambda d: seen.append([(x.serial, x.state, x.name) for x in d]), Qt.ConnectionType.DirectConnection)
t = time.monotonic()
tr.start()
check("both phones are on the list at once, as preparing (their answers are still out)", wait(lambda: len(seen) == 1, 1.0) and seen[0] == [("AAA111", "preparing", ""), ("BBB222", "preparing", "")], str(seen))
check("a preparing phone cannot be opened or acted on", not Device("X", "preparing").online and not Device("X", "preparing").usable)
gates["BBB222"].set()
check("the second phone is ready without waiting for the first (and without waiting for the next reading)", wait(lambda: seen[-1] == [("AAA111", "preparing", ""), ("BBB222", "device", "Phone B")], 1.0), str(seen[-1]))
gates["AAA111"].set()
check("the first follows when it answers", wait(lambda: seen[-1] == [("AAA111", "device", "Phone A"), ("BBB222", "device", "Phone B")], 1.0), str(seen[-1]))
check("each phone was asked once", sorted(asked) == ["AAA111", "BBB222"], str(asked))
listed.append(Device("CCC333", "device", "M3"))
gates["CCC333"] = threading.Event()
answers["CCC333"] = ("Phone C", {"api_level": 35, "kind": "phone", "unsupported": "", "notice": ""})
tr._wake_up()
check("a change adb reports is read at once, not at the next turn", wait(lambda: ("CCC333", "preparing", "") in seen[-1], 1.0), str(seen[-1]))
gates["CCC333"].set()
wait(lambda: ("CCC333", "device", "Phone C") in seen[-1])
asked.clear()
tr._wake_up()
time.sleep(0.2)
check("a phone that has answered is not asked again", asked == [], str(asked))
tr.stop()
tr._thread.join(3)

# a Wi-Fi connection beside a ready phone appears only with its answers (it may be the same phone)
listed[:] = [Device("AAA111", "device", "M1"), Device("192.168.1.5:41000", "device", "M1")]
gates = {s.serial: threading.Event() for s in listed}
answers["192.168.1.5:41000"] = answers["AAA111"]
real_identity = adb.identity
adb.identity = lambda serial: ("TESTPHONE001", "a1b2c3d4e5f60718")
tr = T.DeviceTracker(interval=30.0)
seen = []
tr.changed.connect(lambda d: seen.append([(x.serial, x.state) for x in d]), Qt.ConnectionType.DirectConnection)
tr.start()
time.sleep(0.2)
check("cable and Wi-Fi at once: no second card is shown before it is known to be a second phone", all(len(s) == 0 for s in seen), str(seen))
for g in gates.values():
    g.set()
check("... and the two become one card", wait(lambda: seen and seen[-1] == [("AAA111", "device")], 2.0) and all(len(s) <= 1 for s in seen), str(seen))
tr.stop()
tr._thread.join(3)
adb.identity = real_identity

# a phone that does not answer is asked again, one question at a time, and blocks nothing
listed[:] = [Device("DDD444", "device", "M4")]
asked.clear()
capability.describe = lambda serial: (asked.append(serial), ("", {"api_level": 0, "kind": "", "unsupported": "", "notice": ""}))[1]
tr = T.DeviceTracker(interval=0.1)
seen = []
tr.changed.connect(lambda d: seen.append([(x.serial, x.state, x.api_level) for x in d]), Qt.ConnectionType.DirectConnection)
tr.start()
time.sleep(0.65)
tr.stop()
tr._thread.join(3)
check("silence: shown as before (ready, nothing claimed) and asked again no oftener than the list is read", 3 <= len(asked) <= 8 and seen[-1] == [("DDD444", "device", 0)], f"{len(asked)} {seen[-1:]}")
adb.list_devices, capability.describe, T.ChangeWatch = real

# ---- the report of changes from adb
class Pipe:
    def __init__(self):
        self.read_end, self.write_end = os.pipe()
        self.stdout = os.fdopen(self.read_end, "rb")
        self.killed = False

    def poll(self):
        return 0 if self.killed else None

    def kill(self):
        self.killed = True
        os.close(self.write_end)

    def wait(self):
        return 0


started, heard = [], []
real_popen = adb.popen_raw


def popen_raw(args, serial=None, stdin=False, stdout=False):
    started.append((tuple(args), serial, stdout))
    p = Pipe()
    started.append(p)
    return p


adb.popen_raw = popen_raw
watch = change_watch.ChangeWatch(lambda: heard.append(1))
watch.start()
wait(lambda: len(started) == 2)
check("it listens with adb's own report of changes, for no particular phone", started[0] == (("track-devices",), None, True), str(started[0]))
os.write(started[1].write_end, b"0000")
check("every report wakes the tracker", wait(lambda: heard == [1], 1.0), str(heard))
watch.stop()
watch._thread.join(3)
check("stopping ends its own adb process and the thread", started[1].killed and not watch._thread.is_alive())


def broken(*a, **k):
    raise adb.AdbNotFound("none")


adb.popen_raw = broken
watch = change_watch.ChangeWatch(lambda: heard.append(2))
watch.start()
time.sleep(0.2)
watch.stop()
watch._thread.join(3)
check("no adb at all: quiet, and still stoppable at once", 2 not in heard and not watch._thread.is_alive())
adb.popen_raw = real_popen

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
