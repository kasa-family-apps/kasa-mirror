# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Does copying files slow the mirrored pictures?  python tools/xferbench.py <serial A> <serial B> [scenario ...] [--mb N] [--rep N] [--label NAME]
Measured in the program's own code path with both phones mirrored and a made-up file (random bytes, removed afterwards). The picture is kept moving by touches the program itself sends to each
phone (a slow horizontal drag on its home screen, over and over, as a mouse would): light, and independent of how busy the computer's adb server is. The first version of the file test sent
every swipe from the computer with `adb shell input swipe` through the very adb server the copy was using: a busy server meant fewer swipes, less movement and fewer pictures, which looked like
a slower mirror and was a slower test.
Per phase (quiet / copy / verify) it prints the pictures per second of both phones, the processor time of this program and of the adb server, and the share of each phone's own processor in use.
Scenarios: quiet (nothing copied), toA (computer -> phone A), toB (computer -> phone B). The program never runs two copies at once (a second waits its turn), so neither does this test.
No phone setting is changed; the test file lives in Download and is removed. Output is also written as CSV lines (prefix CSV,) for the tables."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402

from kasamirror.arms.transfer.endpoints import PhoneEndpoint, endpoint_for  # noqa: E402
from kasamirror.arms.transfer.engine import TransferJob  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

args = [a for a in sys.argv[1:]]
mb = 120
wcmd = ""
reps = 1
label = "run"
scenarios = []
serials = []
i = 0
while i < len(args):
    if args[i] == "--mb":
        mb = int(args[i + 1])
        i += 2
    elif args[i] == "--label":
        label = args[i + 1]
        i += 2
    elif args[i] == "--wcmd":
        wcmd = args[i + 1]
        i += 2
    elif args[i] == "--rep":
        reps = int(args[i + 1])
        i += 2
    elif args[i] in ("quiet", "toA", "toB", "pushA", "pushB", "fromA", "pullA", "cat", "sync"):
        scenarios.append(args[i])
        i += 1
    else:
        serials.append(args[i])
        i += 1
scenarios = (scenarios or ["quiet", "toA", "toB"]) * reps
A = serials[0]
B = serials[1] if len(serials) > 1 else None
PHONES = [x for x in (A, B) if x]
rig = Rig()
app, brain = rig.app, rig.brain


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def device(serial):
    from kasamirror.arms.devices import capability
    facts = capability.probe(serial)
    model = adb.run(["shell", "getprop", "ro.product.model"], serial, timeout=6).stdout.strip() or serial
    return Device(serial, "device", model, model, facts.get("api_level", 0), facts.get("kind", "phone"), facts.get("unsupported", ""), "", facts.get("panels", ()))


devs = [device(x) for x in PHONES]
for d in devs:
    rig.open(d)
links = {d.serial: brain._phones[d.serial][0] for d in devs}
frames = {x: 0 for x in PHONES}
for s, link in links.items():
    link.frame_ready.connect(lambda s=s: frames.__setitem__(s, frames[s] + 1))
t_end = time.time() + 30
while time.time() < t_end and not all(l.native_size[0] for l in links.values()):
    pause(0.2)
pause(2)


class Driver:
    """Sends the touches of a slow horizontal drag (down, 40 moves, up) to one phone, again and again: the home screen moves all the time."""

    def __init__(self, serial):
        self.link = links[serial]
        self.step = -1

    def tick(self):
        w, h = self.link.native_size
        if not w:
            return
        if self.step == -1:
            self.link.send_touch(0, int(w * 0.25), int(h * 0.5), w, h)
        elif 0 <= self.step < 40:
            self.link.send_touch(2, int(w * (0.25 + 0.5 * self.step / 40)), int(h * 0.5), w, h)
        else:
            self.link.send_touch(1, int(w * 0.75), int(h * 0.5), w, h)
            self.step = -2
        self.step += 1


from PySide6.QtCore import QTimer  # noqa: E402
drivers = {s: Driver(s) for s in PHONES}
timers = []


def motion_start():
    for s in PHONES:
        links[s].tap_key(3)                                    # HOME
    pause(1.0)
    for d in drivers.values():
        t = QTimer()
        t.setInterval(16)
        t.timeout.connect(d.tick)
        t.start()
        timers.append(t)


def motion_stop():
    for t in timers:
        t.stop()
    for d in drivers.values():
        w, h = d.link.native_size
        if d.step > -1 and w:
            d.link.send_touch(1, int(w * 0.5), int(h * 0.5), w, h)


def _adb_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq adb.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
    return [int(line.split(",")[1].strip('"')) for line in out.splitlines() if line.lower().startswith('"adb.exe"')]


ADB_PIDS = _adb_pids()


def adb_cpu_seconds():
    """Processor seconds used so far by the adb server (read straight from Windows: no process is started)."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    total = 0.0
    for pid in ADB_PIDS:
        h = k.OpenProcess(0x1000, False, pid)                    # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        c, e, kt, ut = (wintypes.FILETIME() for _ in range(4))
        if k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)):
            total += ((kt.dwHighDateTime << 32 | kt.dwLowDateTime) + (ut.dwHighDateTime << 32 | ut.dwLowDateTime)) / 1e7
        k.CloseHandle(h)
    return total


def phone_cpu(serial):
    """(busy, total) jiffies of the phone's processor from /proc/stat."""
    try:
        line = adb.run(["shell", "head -1 /proc/stat"], serial, timeout=8).stdout.split()
        vals = [int(x) for x in line[1:9]]
    except Exception:
        return 0, 1
    idle = vals[3] + vals[4]
    return sum(vals) - idle, sum(vals)


if wcmd:
    import shlex
    from kasamirror.arms.transfer import endpoints as _ep

    def _writer_init(self, serial, path):
        self._p = adb.popen_raw(["exec-in", f"{wcmd} > {shlex.quote(path)}"], serial, stdin=True)
    _ep._PhoneWriter.__init__ = _writer_init
test_file = Path(tempfile.mkdtemp(prefix="xferbench_")) / "bench.bin"
with open(test_file, "wb") as f:
    for _ in range(mb):
        f.write(os.urandom(1 << 20))
remote = {s: f"/sdcard/Download/kasa_xferbench_{os.getpid()}_{s[-4:]}" for s in PHONES}


class Phase:
    def __init__(self, name):
        self.name = name
        self.t0 = time.time()
        self.f0 = dict(frames)
        self.cpu_py0 = time.process_time()
        self.adb0 = adb_cpu_seconds()
        self.ph0 = {s: phone_cpu(s) for s in PHONES}             # (taken after the clock: these two small adb calls are not in the picture count)

    def end(self):
        dt = time.time() - self.t0
        fps = {s: (frames[s] - self.f0[s]) / dt for s in PHONES}          # (the pictures are counted before anything else is asked)
        cpu_py = time.process_time() - self.cpu_py0
        adb_cpu = adb_cpu_seconds() - self.adb0
        ph = {}
        for s in PHONES:
            b1, t1 = phone_cpu(s)
            b0, t0_ = self.ph0[s]
            ph[s] = 100.0 * (b1 - b0) / max(1, t1 - t0_)
        print(f"{label:>6} {io_mode:<4} {self.name:<12} {dt:5.1f}s  fps A {fps[A]:5.1f}  B {fps.get(B, 0):5.1f}   program cpu {cpu_py / dt * 100:4.0f}%  adb server cpu {adb_cpu / dt * 100:4.0f}%   phone cpu A {ph[A]:3.0f}%  B {ph.get(B, 0):3.0f}%", flush=True)
        print(f"CSV,{label},{io_mode},{self.name},{dt:.1f},{fps[A]:.1f},{fps.get(B, 0):.1f},{cpu_py / dt * 100:.0f},{adb_cpu / dt * 100:.0f},{ph[A]:.0f},{ph.get(B, 0):.0f}", flush=True)
        return fps


def copy_to(targets):
    """Start one copy to each phone in `targets`; returns the jobs and a dict with the moment each phone's data had been sent (the start of its verify phase)."""
    jobs, state = [], {}
    for s in targets:
        job = TransferJob(endpoint_for("pc"), PhoneEndpoint(s), [str(test_file)], remote[s])
        st = {"verify_at": None, "out": None}
        state[s] = st
        job.progress.connect(lambda p, st=st: st.__setitem__("verify_at", st["verify_at"] or (time.time() if p["phase"] == "verify" else None)))
        job.finished.connect(lambda o, st=st: st.__setitem__("out", o))
        jobs.append(job)
    for j in jobs:
        j.start()
    return jobs, state


from kasamirror.arms.transfer import endpoints as _endpoints  # noqa: E402
_new_read, _new_write = _endpoints.PhoneEndpoint.open_read, _endpoints.PhoneEndpoint.open_write
io_mode = "sync"


def set_io(mode):
    """The two ways a phone's file can be moved: "sync" (adb's file protocol, what the program uses) and "cat" (the raw stream through `cat` on the phone, what it used before)."""
    global io_mode
    io_mode = mode
    if mode == "cat":
        _endpoints.PhoneEndpoint.open_read = lambda self, path: _endpoints._PhoneReader(self.key, path)
        _endpoints.PhoneEndpoint.open_write = lambda self, path: _endpoints._PhoneWriter(self.key, path)
    else:
        _endpoints.PhoneEndpoint.open_read, _endpoints.PhoneEndpoint.open_write = _new_read, _new_write


try:
    motion_start()
    pause(4)                                                   # let the movement get going
    for sc in scenarios:
        if sc in ("cat", "sync"):
            set_io(sc)
            continue
        pause(3)
        if sc == "quiet":
            ph = Phase("quiet")
            pause(10)
            ph.end()
            continue
        if sc in ("pushA", "pushB"):
            # the same bytes with plain `adb push` (adb's own file protocol, no Python, no `cat` on the phone): is the slow-down in this program or below it?
            tgt = A if sc == "pushA" else B
            if tgt is None:
                continue
            adb.run(["shell", f"rm -rf {remote[tgt]}; mkdir -p {remote[tgt]}"], tgt, timeout=15)
            ph = Phase(f"{sc}")
            t0_ = time.time()
            proc = subprocess.Popen([adb.adb_path(), "-s", tgt, "push", str(test_file), remote[tgt] + "/bench.bin"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            while proc.poll() is None and time.time() - t0_ < 120:
                pause(0.05)
            ph.end()
            print(f"{label:>10} {sc}: adb push {mb} MB {time.time() - t0_:.1f} s ({mb / max(time.time() - t0_, 0.01):.1f} MB/s)", flush=True)
            continue
        if sc in ("fromA", "pullA"):
            # phone -> computer: the same file, read back by this program's engine (fromA) or by plain `adb pull` (pullA)
            adb.run(["shell", f"rm -rf {remote[A]}; mkdir -p {remote[A]}"], A, timeout=15)
            subprocess.run([adb.adb_path(), "-s", A, "push", str(test_file), remote[A] + "/bench.bin"], capture_output=True)
            back = Path(tempfile.mkdtemp(prefix="xferbench_back_"))
            ph = Phase(sc)
            t0_ = time.time()
            if sc == "pullA":
                proc = subprocess.Popen([adb.adb_path(), "-s", A, "pull", remote[A] + "/bench.bin", str(back / "bench.bin")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                while proc.poll() is None and time.time() - t0_ < 120:
                    pause(0.05)
            else:
                job = TransferJob(PhoneEndpoint(A), endpoint_for("pc"), [remote[A] + "/bench.bin"], str(back))
                box = {}
                job.finished.connect(lambda o: box.setdefault("out", o))
                job.start()
                while "out" not in box and time.time() - t0_ < 240:
                    pause(0.05)
            ph.end()
            print(f"{label:>10} {sc}: {mb} MB phone -> computer {time.time() - t0_:.1f} s ({mb / max(time.time() - t0_, 0.01):.1f} MB/s)", flush=True)
            continue
        targets = {"toA": [A], "toB": [B]}[sc]
        if None in targets:
            continue
        for t_ in targets:
            adb.run(["shell", f"rm -rf {remote[t_]}"], t_, timeout=15)           # a name that is there already would be asked about (and wait for an answer)
        ph = Phase(f"{sc}:copy")
        jobs, state = copy_to(targets)
        started = time.time()
        while any(st["verify_at"] is None and st["out"] is None for st in state.values()) and time.time() - started < 240:
            pause(0.05)
        ph.end()
        ph = Phase(f"{sc}:verify")
        while any(st["out"] is None for st in state.values()) and time.time() - started < 400:
            pause(0.05)
        ph.end()
        ok = all(st["out"] is not None and st["out"].done == 1 and not st["out"].failed for st in state.values())
        data_s = min(s_["verify_at"] or time.time() for s_ in state.values()) - started
        print(f"{label:>10} {sc}: copied {mb} MB to phone: {'ok' if ok else 'FAILED'}   data phase {data_s:.1f} s ({mb / max(data_s, 0.01):.1f} MB/s)   total {time.time() - started:.1f} s", flush=True)
        print(f"CSV,{label},{sc}:speed,{data_s:.1f},{mb / max(data_s, 0.01):.1f},,,,,", flush=True)
finally:
    motion_stop()
    for s_ in PHONES:
        adb.run(["shell", f"rm -rf {remote[s_]}"], s_, timeout=15)
    rig.brain.shutdown()
print("DONE", flush=True)
