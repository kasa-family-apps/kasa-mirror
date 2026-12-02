# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Two phones at once: pictures, sound and recordings must not mix (SES-AKTARIMI-01, EKRAN-VIDEO-KAYDI-01).
python tools/duotest.py <serial A> <serial B>   (A: a phone that can send sound, for example the S22; B: any other device, for example the emulator)
No tone is played. Settings and recordings go to temporary folders."""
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

A, B = sys.argv[1], sys.argv[2]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win = rig.app, rig.window


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


devs = {d.serial: d for d in adb.list_devices()}
tabs = {s: rig.open(devs[s]) for s in (A, B)}
pause(8)
media = {s: rig.brain._media[s] for s in (A, B)}
links = {s: rig.brain._phones[s][0] for s in (A, B)}
size_a, size_b = links[A].native_size, links[B].native_size
check("two phones open, each with its own picture size", size_a != size_b and all(links[s].native_size[0] > 0 for s in (A, B)), f"{size_a} / {size_b}")
states = {A: [], B: []}
for s in (A, B):
    links[s].audio_state.connect(lambda st, r, s=s: states[s].append((st, r)))
    media[s][0].message.connect(lambda text, ms, s=s: states[s].append(("msg", text)))
for s in (A, B):
    {a.label: q for a, q in tabs[s]._items}["audio.toggle"].setChecked(True)      # the user switches the sound on for both
pause(2.5)
check(f"[{A}] reports sound running", (1, 0) in states[A], str(states[A]))
info_b = states[B]
check(f"[{B}] either runs or says it cannot; its picture goes on either way", links[B].is_running and links[B].take_frame() is not None, str(info_b))

# only the phone in front is heard
win.tabs.setCurrentWidget(tabs[A])
pause(0.5)
a0, b0 = media[A][0].heard_frames, media[B][0].heard_frames
pause(2.0)
a1, b1 = media[A][0].heard_frames, media[B][0].heard_frames
check("tab A in front: only A's sound goes to the speakers", a1 > a0 and b1 == b0, f"A +{a1 - a0}, B +{b1 - b0} frames")
win.tabs.setCurrentWidget(tabs[B])
pause(0.5)
a0, b0 = media[A][0].heard_frames, media[B][0].heard_frames
pause(2.0)
a1, b1 = media[A][0].heard_frames, media[B][0].heard_frames
check("tab B in front: A is silent on the PC (B plays only if it sends sound)", a1 == a0, f"A +{a1 - a0}, B +{b1 - b0} frames")

# the emulator's software encoder sends nothing for a screen that does not change (a real phone repeats the last picture), so it gets some motion
import subprocess  # noqa: E402
mover = None
if B.startswith("emulator"):
    mover = subprocess.Popen([adb.adb_path(), "-s", B, "shell", "i=0; while [ $i -lt 60 ]; do input swipe 500 1500 500 600 250; input swipe 500 600 500 1500 250; i=$((i+1)); done"])
pause(1)
# recordings of both at the same time
folder = Path(tempfile.mkdtemp())
done = {A: [], B: []}
for s in (A, B):
    media[s][1].finished.connect(lambda paths, s=s: done[s].append(paths))
check("both recordings start", media[A][1].start(folder) and media[B][1].start(folder))
pause(3)
# while both record, change A's resolution: B must not be touched
sizeB_before = links[B].native_size
pipeline_b = id(links[B]._pipeline)
{a.label: q for a, q in tabs[A]._items}["quality.low"].setChecked(True)
pause(8)
check("A's resolution change did not touch B", links[B].native_size == sizeB_before and id(links[B]._pipeline) == pipeline_b and links[B].is_running)
for s in (A, B):
    media[s][1].stop()
pause(2.5)
fa, fb = (done[A][0] if done[A] else []), (done[B][0] if done[B] else [])
check("each phone got its own recording; A has 2 parts (resolution change), B has 1", len(fa) == 2 and len(fb) == 1, f"A {[p.name for p in fa]}  B {[p.name for p in fb]}")
check("file names carry the right phone", all("SM-S908B" in p.name for p in fa) and all("SM-S908B" not in p.name for p in fb) if A.startswith("R3") else True)


def probe(path):
    c = av.open(str(path))
    st = c.streams.video[0]
    n = sum(1 for _ in c.decode(st))
    r = ((st.codec_context.width, st.codec_context.height), n, len(c.streams.audio) > 0)
    c.close()
    return r


if len(fa) == 2 and len(fb) == 1:
    pa1, pa2, pb = probe(fa[0]), probe(fa[1]), probe(fb[0])
    check("A part 1 shows A at its full size, part 2 at the smaller size", pa1[0] == size_a and max(pa2[0]) <= 968 and pa1[1] > 5 and pa2[1] > 5, f"{pa1} {pa2}")
    check("B's file shows B at B's size only (nothing of A's picture)", pb[0] == size_b and pb[1] > 20, str(pb))
    check("a phone without sound still gives a playable recording (B)", pb[1] > 20, f"audio track: {pb[2]}")
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
