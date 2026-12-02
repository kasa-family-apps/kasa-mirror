# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Picture/sound timing of a recording on a real phone (SES-AKTARIMI-01 / EKRAN-VIDEO-KAYDI-01):  python tools/synctest.py <serial> [label]
The phone plays a test clip whose picture flashes white and whose sound clicks at the SAME media time (10 times, once a second); the phone's
own player keeps them together. KASA Mirror records the phone with sound; the clip's flashes and clicks are then found in the MP4 and
compared. Whatever the offset is, it came from the recording path, not from the test. The recording is never shifted to hide anything.
It plays ten short quiet clicks on the PHONE'S speaker (about 12 s). The PC's speakers stay silent. Nothing is installed on the phone;
the clip is pushed to /sdcard/Download and removed again."""
import os
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if REAL_ADB:
    os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()
import av  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.host import adb  # noqa: E402

serial = sys.argv[1]
label = sys.argv[2] if len(sys.argv) > 2 else "run"
FPS, SECS, FIRST, STEP, COUNT = 30, 13, 1.5, 1.0, 10
EVENTS = [FIRST + k * STEP for k in range(COUNT)]


def make_clip(path: Path):
    out = av.open(str(path), "w")
    vs = out.add_stream("libx264", rate=FPS)
    vs.width, vs.height, vs.pix_fmt = 360, 640, "yuv420p"
    vs.options = {"preset": "veryfast", "crf": "20", "g": "15"}
    ast = out.add_stream("aac", rate=48000)
    ast.layout = "mono"
    n = 0
    for i in range(FPS * SECS):
        t = i / FPS
        flash = any(0 <= t - e < 0.1 for e in EVENTS)
        img = np.full((640, 360, 3), 255 if flash else 25, dtype=np.uint8)
        frame = av.VideoFrame.from_ndarray(img, format="rgb24")
        frame.pts = i
        frame.time_base = Fraction(1, FPS)
        for p in vs.encode(frame):
            out.mux(p)
    for p in vs.encode():
        out.mux(p)
    t = np.arange(48000 * SECS) / 48000
    x = np.zeros_like(t)
    for e in EVENTS:
        m = (t >= e) & (t < e + 0.04)
        env = np.minimum((t[m] - e) / 0.002, 1.0)
        x[m] = 0.35 * env * np.sin(2 * np.pi * 1000 * (t[m] - e))
    x = x.astype(np.float32)
    for i in range(0, len(x), 1024):
        chunk = x[i:i + 1024]
        if len(chunk) < 1024:
            chunk = np.pad(chunk, (0, 1024 - len(chunk)))
        fr = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="flt", layout="mono")
        fr.sample_rate = 48000
        fr.pts = i
        fr.time_base = Fraction(1, 48000)
        for p in ast.encode(fr):
            out.mux(p)
    for p in ast.encode():
        out.mux(p)
    out.close()


clip = Path(tempfile.mkdtemp()) / "kmsync.mp4"
make_clip(clip)
adb.run(["push", str(clip), "/sdcard/Download/kmsync.mp4"], serial)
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
folder = Path(tempfile.mkdtemp())
done = []
recorder.finished.connect(lambda paths: done.append(paths))
packets = []
link.subscribe("video_packet", lambda payload: packets.append(payload))
pcm = []
link.subscribe("audio_pcm", lambda payload: pcm.append(payload))
n_before = len(packets)
assert recorder.start(folder)
pause(2.5)
adb.run(["shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "file:///sdcard/Download/kmsync.mp4", "-t", "video/mp4"], serial)
pause(SECS + 5)
recorder.stop()
pause(1.5)
adb.run(["shell", "input", "keyevent", "3"], serial)
adb.run(["shell", "rm", "-f", "/sdcard/Download/kmsync.mp4"], serial)
f = done[0][0]
print(f"[{label}] file {f.name} {f.stat().st_size / 1e6:.2f} MB")

c = av.open(str(f))
v = c.streams.video[0]
vf = [(float(fr.pts * v.time_base), float(fr.to_ndarray(format="gray")[::16, ::16].mean())) for fr in c.decode(v)]
c.close()
c = av.open(str(f))
a = c.streams.audio[0]
smp = [(float(fr.pts * a.time_base), fr.to_ndarray()) for fr in c.decode(a)]
c.close()
mono = np.concatenate([s[1][0] for s in smp]).astype(float)
t0a = smp[0][0]
# flashes: rising edges of brightness (the player's own background is dark; the flash is white)
br = np.array([b for _t, b in vf])
tv = np.array([t for t, _b in vf])
thr = (br.min() + br.max()) / 2
edges = [tv[i] for i in range(1, len(br)) if br[i] > thr >= br[i - 1]]
# clicks: first sample above the threshold after a quiet stretch
loud = np.abs(mono) > 0.05
clicks = []
i = 0
while i < len(loud):
    if loud[i]:
        clicks.append(t0a + i / 48000)
        i += 24000                                               # skip the rest of this click (0.5 s)
    else:
        i += 1
print(f"[{label}] flashes found {len(edges)}, clicks found {len(clicks)}")
pairs = []
for e in edges:
    near = [k for k in clicks if abs(k - e) < 0.5]
    if near:
        pairs.append((near[0] - e) * 1000)
if pairs:
    p = np.array(pairs)
    print(f"[{label}] sound minus picture (ms): mean {p.mean():+.0f}, median {np.median(p):+.0f}, min {p.min():+.0f}, max {p.max():+.0f}, spread(std) {p.std():.0f}, n={len(p)}")
    print(f"[{label}] each: " + " ".join(f"{x:+.0f}" for x in p))
else:
    print(f"[{label}] NO PAIRS FOUND")
# the raw sound (before AAC): where does each click start on the phone's clock, in the file's timeline (file time 0 = first key frame)
from kasamirror.arms.recorder.mp4 import split_annex_b  # noqa: E402
t0 = next(p for p, d in packets[n_before:] if any(n and (n[0] & 0x1F) == 5 for n in split_annex_b(d)))
raw = np.concatenate([np.frombuffer(b, dtype="<i2").reshape(-1, 2)[:, 0] for _p, b in pcm]).astype(float) / 32768
raw_t0 = pcm[0][0]
rl = np.abs(raw) > 0.05
rc = []
i = 0
while i < len(rl):
    if rl[i]:
        rc.append((raw_t0 + i * 1_000_000 / 48000 - t0) / 1e6)
        i += 24000
    else:
        i += 1
rp = [(next((k for k in rc if abs(k - e) < 0.5), None)) for e in edges]
rp = np.array([(k - e) * 1000 for k, e in zip(rp, edges) if k is not None])
if len(rp):
    print(f"[{label}] RAW sound (before AAC) minus picture (ms): mean {rp.mean():+.0f}, median {np.median(rp):+.0f}, n={len(rp)}  -> AAC/file part adds {np.mean(pairs) - rp.mean():+.0f} ms")
print(f"[{label}] video frame times in the file: first {vf[0][0]:.3f} s; audio first frame {t0a:.3f} s")
