# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Recording situations on a real phone, without any test tone:  python tools/rectest.py <serial> <scenario>
scenarios: stop        a normal stop, the file opens and plays
           resolution  the resolution is changed during the recording: the file is completed and a second part starts
           rotation    the phone is turned (with the program's own rotation command) during the recording, then turned back and its settings restored
           lost        the phone's server dies during the recording (as if the cable was pulled): the file must still be complete and playable
           close       the program is closed while recording: the file must still be complete and playable
Settings of the test are in a temporary folder; recordings are in a temporary folder."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

_real = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if _real:
    os.environ["KASA_MIRROR_ADB"] = _real
_adb.reset_adb_cache()
import av  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.host import adb  # noqa: E402

serial, scenario = sys.argv[1], sys.argv[2]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app = rig.app


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


device = next(d for d in adb.list_devices() if d.serial == serial)
tab = rig.open(device)
audio, recorder = rig.brain._media[serial]
link = rig.brain._phones[serial][0]
pause(5)
items = {a.label: q for a, q in tab._items}
folder = Path(tempfile.mkdtemp())
done = []
recorder.finished.connect(lambda paths: done.append(paths))
messages = []
recorder.message.connect(lambda text, ms: messages.append(text))


def sh(*a):
    return adb.run(["shell", *a], serial, timeout=15).stdout.strip()


def inspect(path: Path):
    c = av.open(str(path))
    v = c.streams.video[0]
    frames = sum(1 for _ in c.decode(v))
    size = (v.codec_context.width, v.codec_context.height)
    has_audio = len(c.streams.audio) > 0
    dur = float(c.duration / 1_000_000) if c.duration else 0
    c.close()
    return frames, size, has_audio, dur


def finished_files() -> list:
    return done[0] if done else []


saved_rot = (sh("settings", "get", "system", "accelerometer_rotation"), sh("settings", "get", "system", "user_rotation"))

if scenario == "stop":
    recorder.start(folder)
    pause(5)
    recorder.stop()
    pause(2)
    files = finished_files()
    check("stop: one file", len(files) == 1, str(files))
    frames, size, aud, dur = inspect(files[0])
    check("stop: file plays, has video and a sound track, about 5 s long", frames > 20 and aud and 3.5 < dur < 7, f"{frames} frames, {size}, {dur:.1f} s")
    recorder.start(folder)
    check("a second recording can start after the first", recorder.recording)
    pause(2)
    recorder.stop()
    pause(2)
    check("a second recording is a different file", len(done) == 2 and done[1][0] != done[0][0])
elif scenario == "resolution":
    recorder.start(folder)
    pause(3)
    items["quality.low"].setChecked(True)
    pause(9)
    recorder.stop()
    pause(2)
    files = finished_files()
    check("resolution change: two parts", len(files) == 2, str(files))
    if len(files) == 2:
        a = inspect(files[0])
        b = inspect(files[1])
        check("part 1 is full size and plays", a[0] > 10 and a[1][1] > 2500, str(a))
        check("part 2 is the new smaller size and plays", b[0] > 10 and max(b[1]) <= 968, str(b))
    check("the user is told about the new file", any("_p2" in m or "p2" in m for m in messages), str(messages[-2:]))
    items["quality.full"].setChecked(True)
    pause(3)
elif scenario == "rotation":
    recorder.start(folder)
    pause(3)
    rig.controls(serial).rotation.rotate(+1)
    pause(9)
    recorder.stop()
    pause(2)
    sh("settings", "put", "system", "user_rotation", saved_rot[1] if saved_rot[1] not in ("", "null") else "0")
    sh("settings", "put", "system", "accelerometer_rotation", saved_rot[0] if saved_rot[0] not in ("", "null") else "1")
    files = finished_files()
    check("turning the phone: the recording is split into parts that all play", len(files) >= 2, str(files))
    sizes = [inspect(f) for f in files]
    check("every part plays", all(s[0] > 5 for s in sizes), str(sizes))
    check("the second part has the turned (landscape) shape", len(sizes) >= 2 and sizes[1][1][0] > sizes[1][1][1], str([s[1] for s in sizes]))
    info = (sh("settings", "get", "system", "accelerometer_rotation"), sh("settings", "get", "system", "user_rotation"))
    check("the phone's rotation settings are back as they were", info == saved_rot, f"{saved_rot} -> {info}")
elif scenario == "lost":
    recorder.start(folder)
    pause(4)
    sh("pkill", "-f", "dev.kasamirror.server.Server")
    pause(6)
    files = finished_files()
    check("connection lost: the recording was completed and reported", len(files) == 1, str(files))
    if files:
        frames, size, aud, dur = inspect(files[0])
        check("connection lost: the file plays", frames > 10, f"{frames} frames, {dur:.1f} s")
    check("the user is told", any("koptu" in m or "lost" in m.lower() for m in messages), str(messages[-1:]))
    check("the badge is gone", not recorder.recording)
elif scenario == "close":
    recorder.start(folder)
    pause(4)
    rig.brain.shutdown()                       # what closing the program does
    pause(1)
    files = sorted(folder.glob("*.mp4"))
    check("program closed while recording: a file exists", len(files) == 1, str(files))
    if files:
        frames, size, aud, dur = inspect(files[0])
        check("program closed while recording: the file plays", frames > 10, f"{frames} frames, {dur:.1f} s")
    print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
    sys.exit(1 if fails else 0)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
