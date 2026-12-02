# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Cost per frame of decoding and scaling: PyAV (reference) against the LGPL decoder, on identical packets."""
import sys
import time
from pathlib import Path

import av
from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.link import ffdecode  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

serial = sys.argv[1]
app = QCoreApplication([])
adb.run(["shell", "am", "start", "-a", "android.settings.SETTINGS"], serial)
time.sleep(1.0)
session = PhoneLink(serial, max_fps=60)
packets = []
real = session._pipeline.feed
session._pipeline.feed = lambda ts, data: (packets.append(data), real(ts, data))
session.start()
import subprocess, threading  # noqa: E402,E401
stop = threading.Event()


def motion():
    down = True
    while not stop.is_set():
        a, b = (2200, 700) if down else (700, 2200)
        subprocess.run([adb.adb_path(), "-s", serial, "shell", "input", "swipe", "700", str(a), "700", str(b), "400"], capture_output=True)
        down = not down


threading.Thread(target=motion, daemon=True).start()
t = time.time() + 6
while time.time() < t:
    app.processEvents()
    time.sleep(0.01)
stop.set()
session.stop()
app.processEvents()
print(f"{len(packets)} packets, {sum(map(len, packets)) / 1e6:.1f} MB (moving screen)")


def timed(fn, packets):
    t0 = time.perf_counter()
    n = fn(packets)
    return (time.perf_counter() - t0) * 1000 / max(n, 1), n


# --- decoding only ---
def pyav_decode(pk):
    c = av.CodecContext.create("h264", "r")
    c.thread_type = "SLICE"
    n = 0
    for d in pk:
        for p in c.parse(d):
            n += len(list(c.decode(p)))
    return n


def new_decode(pk):
    dec = ffdecode.H264Decoder()
    n = 0
    for d in pk:
        frames = dec.decode(d)
        n += len(frames)
        for f in frames:
            f.close()
    dec.close()
    return n


for label, fn in (("PyAV   decode only", pyav_decode), ("LGPL   decode only", new_decode)):
    ms, n = timed(fn, packets)
    print(f"{label}: {ms:6.2f} ms/frame over {n} frames")

# --- decode + scale to a typical window size, Lanczos ---
def pyav_scaled(pk):
    c = av.CodecContext.create("h264", "r")
    c.thread_type = "SLICE"
    n = 0
    for d in pk:
        for p in c.parse(d):
            for f in c.decode(p):
                f.reformat(width=416, height=877, format="rgb24", interpolation="LANCZOS").to_ndarray()
                n += 1
    return n


def new_scaled(pk):
    dec, sc = ffdecode.H264Decoder(), ffdecode.Scaler()
    n = 0
    for d in pk:
        for f in dec.decode(d):
            sc.rgb(f, 416, 877, "LANCZOS")
            f.close()
            n += 1
    dec.close()
    sc.close()
    return n


for label, fn in (("PyAV   decode+Lanczos", pyav_scaled), ("LGPL   decode+Lanczos", new_scaled)):
    ms, n = timed(fn, packets)
    print(f"{label}: {ms:6.2f} ms/frame over {n} frames")
print("cores:", __import__("os").cpu_count())
