# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The adb server at start-up and failed questions (USB-ILK-ALGILAMA-01), without phones and without the real adb:  python tools/nophone.py adbstartuptest
Found on this computer: the first adb use after boot started TWO adb servers a few milliseconds apart (the program's two readers), one died on the busy port. Here: the server is made
ready from ONE place before any reader starts (closed, already running, late), a failed question is never an empty list and keeps the list the user sees, it is asked again soon, a
phone that was connected before the program started is found, and nothing ever stops or restarts a server that runs. adb is replaced in memory; the real server is never looked at."""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-adbstart-")
import socket as _socket
_s = _socket.socket()
_s.bind(("127.0.0.1", 0))
os.environ["ANDROID_ADB_SERVER_PORT"] = str(_s.getsockname()[1])          # a port nobody listens on: this test never looks at the real adb server
_s.close()
_real_connect = socket.create_connection
_looked_at = []


def _watch_connect(address, *a, **k):
    _looked_at.append(address[1])
    return _real_connect(address, *a, **k)


socket.create_connection = _watch_connect                                  # every look at a port is noted: the real adb port (5037) must never be one of them
from PySide6.QtCore import QCoreApplication, Qt

from kasamirror.arms.devices import capability, change_watch, tracker as T
from kasamirror.host import adb
from kasamirror.ports import Device

app = QCoreApplication.instance() or QCoreApplication([])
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


class Done:
    def __init__(self, out="", err="", code=0):
        self.stdout, self.stderr, self.returncode = out, err, code


# ---- 1. what adb says is read honestly (no server running: a failed question is an error, not "nothing connected")
real_run = adb.run
HEADER = "List of devices attached\n"
cases = [
    ("an answer with phones", Done(HEADER + "TESTPHONE01  device product:b0sxeea model:SM_S908B device:b0s transport_id:1\nTESTPHONE02  unauthorized transport_id:2\n"), ["TESTPHONE01", "TESTPHONE02"]),
    ("an answer with nothing connected is a real, empty list", Done(HEADER), []),
    ("daemon messages before the answer are skipped", Done("* daemon not started. Starting now at tcp:5037 *\n* daemon started successfully *\n" + HEADER + "AAA  device model:M1\n"), ["AAA"]),
]
for name, done, want in cases:
    adb.run = lambda *a, _d=done, **k: _d
    got = [d.serial for d in adb.list_devices()]
    check(f"list_devices: {name}", got == want, str(got))
for name, done in (("a failed command (exit code 1, nothing on the screen)", Done("", "adb: server did not start", 1)), ("no answer header at all", Done("* daemon not started *\n", "", 0)),
                   ("exit code 1 with an empty answer", Done("", "", 1))):
    adb.run = lambda *a, _d=done, **k: _d
    try:
        adb.list_devices()
        raised = False
    except adb.AdbQueryError:
        raised = True
    check(f"list_devices: {name} raises (it is NOT reported as an empty list)", raised)
adb.run = real_run

# ---- 2. the server look and start (a real local socket; `run` is recorded, never real)
port_holder = socket.socket()
port_holder.bind(("127.0.0.1", 0))
port_holder.listen(64)
os.environ["ANDROID_ADB_SERVER_PORT"] = str(port_holder.getsockname()[1])
ran = []
adb.run = lambda args, *a, **k: (ran.append(list(args)), Done())[1]
check("server_listening sees a server that listens (a bare connection, no adb command)", adb.server_listening() and ran == [])
check("start_server with a running server runs nothing at all (it is not touched)", adb.start_server() is True and ran == [], str(ran))
port_holder.close()
check("server_listening: nobody there", adb.server_listening() is False)
opened = {}


def fake_start(args, *a, **k):
    ran.append(list(args))
    if args == ["start-server"]:
        def later():
            time.sleep(0.4)
            s = socket.socket()
            s.bind(("127.0.0.1", int(os.environ["ANDROID_ADB_SERVER_PORT"])))
            s.listen(1)
            opened["s"] = s
        threading.Thread(target=later, daemon=True).start()
    return Done()


ran.clear()
adb.run = fake_start
t = time.monotonic()
check("start_server runs `start-server` once and waits until the server listens (it was late: 0.4 s)", adb.start_server() is True and ran == [["start-server"]] and 0.3 <= time.monotonic() - t < 3.0, f"{ran} {time.monotonic() - t:.2f}s")
opened["s"].close()
adb.run = real_run
src = Path(adb.__file__).read_text(encoding="utf-8") + Path(T.__file__).read_text(encoding="utf-8") + Path(change_watch.__file__).read_text(encoding="utf-8")
check("nothing in the adb layer, the tracker or the watch ever stops or restarts a server (no kill-server)", "kill-server" not in src and "kill_server" not in src)

# ---- 3. the tracker's start-up order, with a timeline of what is asked of adb
timeline = []
lock = threading.Lock()


def mark(what):
    with lock:
        timeline.append((time.monotonic(), what, threading.current_thread().name))


class Watch:
    def __init__(self, changed):
        self.changed = changed

    def start(self):
        mark("watch.start")

    def stop(self):
        pass


listed = []
fail_next = [0]
state = {"listening": False, "start_ok_after": 0, "start_calls": 0}


def fake_listening(timeout=0.25):
    return state["listening"]


def fake_start_server(wait=4.0):
    if state["listening"]:                     # (like the real one: a server that runs is only looked at)
        return True
    mark("start_server")
    state["start_calls"] += 1
    time.sleep(state.get("start_time", 0.0))
    if state["start_calls"] > state["start_ok_after"]:
        state["listening"] = True
    return state["listening"]


def fake_list():
    mark("list_devices")
    if fail_next[0] > 0:
        fail_next[0] -= 1
        raise adb.AdbQueryError("adb: server did not start")
    if not state["listening"]:
        raise adb.AdbQueryError("cannot connect to daemon")
    return list(listed)


answers = lambda serial: ("Phone", {"api_level": 35, "kind": "phone", "unsupported": "", "notice": ""})
saved = (adb.list_devices, adb.server_listening, adb.start_server, capability.describe, T.ChangeWatch)
adb.list_devices, adb.server_listening, adb.start_server, capability.describe, T.ChangeWatch = fake_list, fake_listening, fake_start_server, answers, Watch


def make(interval=0.3):
    tr = T.DeviceTracker(interval=interval)
    seen, failed = [], []
    tr.changed.connect(lambda d: seen.append([(x.serial, x.state) for x in d]), Qt.ConnectionType.DirectConnection)
    tr.failed.connect(failed.append, Qt.ConnectionType.DirectConnection)
    return tr, seen, failed


def stop(tr):
    tr.stop()
    if tr._thread.is_alive():
        tr._thread.join(3)


def order(names):
    first = {}
    for t, what, _th in timeline:
        first.setdefault(what, t)
    return all(a in first and b in first and first[a] < first[b] for a, b in zip(names, names[1:]))


# 3a. the server is closed at the start; a phone was already connected
timeline.clear()
state.update(listening=False, start_ok_after=0, start_calls=0, start_time=0.3)
listed[:] = [Device("TESTPHONE01", "device", "SM-S908B")]
tr, seen, failed = make()
t0 = time.monotonic()
tr.start()
check("start() returns at once even while the server is being started (the window is never kept waiting)", time.monotonic() - t0 < 0.1, f"{time.monotonic() - t0:.3f}s")
check("a phone connected BEFORE the program started is found", wait(lambda: any(s and s[0][0] == "TESTPHONE01" for s in seen), 3.0), str(seen[-2:]))
check("the server was started once, from one place, BEFORE the list was asked for and before the watch started", state["start_calls"] == 1 and order(["start_server", "list_devices", "watch.start"]), str([(w) for _t, w, _n in timeline][:6]))
firsts = {}
for t, what, th in timeline:
    firsts.setdefault(what, (t, th))
check("... start_server finished before the first list_devices began (no two adb clients at the same instant)", firsts["start_server"][0] + 0.25 < firsts["list_devices"][0], f"{firsts['list_devices'][0] - firsts['start_server'][0]:.2f}s")
stop(tr)

# 3b. the server already runs: nothing is started
timeline.clear()
state.update(listening=True, start_ok_after=0, start_calls=0, start_time=0.0)
tr, seen, failed = make()
tr.start()
check("a server that already runs is never started again (and the readers start at once)", wait(lambda: seen != [], 1.0) and state["start_calls"] == 0, str(state["start_calls"]))
check("... the watch started too", any(w == "watch.start" for _t, w, _n in timeline))
stop(tr)

# 3c. the server is late: the first tries fail, the readers wait for it
timeline.clear()
state.update(listening=False, start_ok_after=2, start_calls=0, start_time=0.0)
tr, seen, failed = make()
tr.start()
ok = wait(lambda: any(s and s[0][0] == "TESTPHONE01" for s in seen), 4.0)
first_list = next((t for t, w, _n in timeline if w == "list_devices"), None)
last_start = max(t for t, w, _n in timeline if w == "start_server")
check("a server that is late: started again (3 tries) and the readers begin only after it listens; the phone appears", ok and state["start_calls"] == 3 and first_list > last_start, f"calls {state['start_calls']}")
check("... the tries were spaced (not a burst of adb starts)", [w for _t, w, _n in timeline].count("start_server") == 3 and timeline[2][0] - timeline[0][0] >= 0.5, "")
stop(tr)

# 3d. the very first question fails: no empty list is reported, it is asked again soon, the phone appears
timeline.clear()
state.update(listening=True, start_ok_after=0, start_calls=0, start_time=0.0)
fail_next[0] = 1
tr, seen, failed = make(interval=5.0)
t0 = time.monotonic()
tr.start()
ok = wait(lambda: any(s and s[0][0] == "TESTPHONE01" for s in seen), 3.0)
check("the first question fails: no empty list was reported, the failure was said once, and the question was asked again within a second", ok and [] not in seen and len(failed) == 1 and time.monotonic() - t0 < 1.5, f"{seen} {failed} {time.monotonic() - t0:.2f}s")
stop(tr)

# 3e. a transient failure keeps the list; a real empty answer clears it
timeline.clear()
state.update(listening=True, start_ok_after=0, start_calls=0, start_time=0.0)
fail_next[0] = 0
listed[:] = [Device("AAA", "device", "M1"), Device("BBB", "device", "M2")]
tr, seen, failed = make(interval=0.15)
tr.start()
wait(lambda: any(len(s) == 2 and all(st == "device" for _x, st in s) for s in seen), 3.0)
before = len(seen)
fail_next[0] = 4
tr._wake_up()
time.sleep(1.2)
check("four failed questions in a row: not one report of fewer phones (the list the user sees is kept)", all(len(s) == 2 for s in seen), str(seen[before:]))
check("... the failure was reported once, not every turn", len(failed) == 1, str(failed))
time.sleep(0.4)
check("... and when adb answers again with the same phones, nothing changes", all(len(s) == 2 for s in seen) and not any(not s for s in seen))
listed[:] = []
tr._wake_up()
check("a real, empty answer (the phones were unplugged) does clear the list", wait(lambda: seen and seen[-1] == [], 2.0), str(seen[-1:]))
stop(tr)

# 3f. the server dies while the program runs: started again once, from here only, and never while it listens
timeline.clear()
state.update(listening=True, start_ok_after=0, start_calls=0, start_time=0.0)
listed[:] = [Device("AAA", "device", "M1")]
tr, seen, failed = make(interval=0.1)
tr._server_started = -1e9
tr.start()
wait(lambda: seen != [], 2.0)
state["listening"] = False
state["start_calls"] = 0
check("the server that died is started once again (not in a burst)", wait(lambda: state["start_calls"] >= 1, 3.0))
time.sleep(0.8)
check("... and once only inside the restart gap, and the phone is back on the list", state["start_calls"] == 1 and seen[-1] and seen[-1][0][0] == "AAA", f"calls {state['start_calls']}")
stop(tr)
state["listening"] = True
state["start_calls"] = 0
tr, seen, failed = make(interval=0.1)
fail_next[0] = 3
tr.start()
time.sleep(0.8)
check("while the server listens, failed questions never start one", state["start_calls"] == 0, str(state["start_calls"]))
stop(tr)

# 3g. the server is not ready after the four quick tries: the readers do NOT start; it is waited for at controlled gaps (never a tight loop); when it is ready they start
T.START_STEPS, T.WAIT_STEPS = (0.03, 0.03, 0.03), (0.15, 0.25)
timeline.clear()
state.update(listening=False, start_ok_after=10 ** 6, start_calls=0, start_time=0.0)
listed[:] = [Device("TESTPHONE01", "device", "SM-S908B")]
tr, seen, failed = make()
t0 = time.monotonic()
tr.start()
check("start() returns at once also when the server will not be ready", time.monotonic() - t0 < 0.1)
time.sleep(1.3)
names = [w for _t, w, _n in timeline]
starts = [t for t, w, _n in timeline if w == "start_server"]
check("after the four tries (and for 1.3 s more) NO reader was started: no list question, no watch", "list_devices" not in names and "watch.start" not in names and seen == [], str(names[:3]))
gaps = [b - a for a, b in zip(starts, starts[1:])]
check("the waiting for the server goes on, but at controlled gaps: quick at first, then 0.15 s and 0.25 s, never a fast loop", len(starts) >= 6 and all(g >= 0.12 for g in gaps[3:]) and len(starts) <= 10, f"{len(starts)} tries, gaps {[round(g, 2) for g in gaps]}")
check("... and the failure was said once, not at every try", len(failed) == 1, str(failed))
state["listening"] = True
check("the server became ready: the readers start and the phone connected before the program started appears", wait(lambda: any(s and s[0][0] == "TESTPHONE01" for s in seen), 1.5) and "watch.start" in [w for _t, w, _n in timeline], str(seen[-1:]))
stop(tr)

# 3h. stopping the tracker ends the waiting for a server that never comes
state.update(listening=False, start_ok_after=10 ** 6, start_calls=0)
T.WAIT_STEPS = (5.0,)
tr, seen, failed = make()
tr.start()
time.sleep(0.4)
boot = [t for t in threading.enumerate() if t.name == "device-start"]
tr.stop()
boot[0].join(1.0) if boot else None
check("stop() ends the waiting at once (even in a 5 s gap)", boot and not boot[0].is_alive(), str([t.name for t in threading.enumerate()]))
T.START_STEPS, T.WAIT_STEPS = (0.3, 0.6, 1.2), (2.0, 4.0, 8.0, 10.0)

# ---- 4. the watch waits for a server instead of starting one
spawned = []
real_popen = adb.popen_raw
adb.popen_raw = lambda *a, **k: spawned.append(a) or subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.3)"], stdout=subprocess.PIPE)
state["listening"] = False
adb.server_listening = lambda timeout=0.25: state["listening"]
w = change_watch.ChangeWatch(lambda: None)
change_watch.RETRY = 0.2
w.start()
time.sleep(0.7)
check("no server: the change watch does not run `track-devices` (it would start a server of its own)", spawned == [], str(spawned))
state["listening"] = True
check("a server is there: it starts", wait(lambda: spawned != [], 2.0))
w.stop()
adb.popen_raw = real_popen
adb.list_devices, adb.server_listening, adb.start_server, capability.describe, T.ChangeWatch = saved
check("this test never looked at the real adb port (5037); every look was at its own port", 5037 not in _looked_at and os.environ["ANDROID_ADB_SERVER_PORT"] != "5037", str(sorted(set(_looked_at))))
print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
