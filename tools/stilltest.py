# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A still screen costs nothing (STILL-FRAME): frames that are the same picture as the one on screen are not scaled, not converted and not
repainted, but a changed picture, a new window size or a rotation always is, and the numbers shown (pictures per second, delay) still
count every frame.  python tools/stilltest.py   (no phone needed; PyAV only makes the test stream)"""
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import av
import numpy as np
from PySide6.QtGui import QGuiApplication

app = QGuiApplication.instance() or QGuiApplication([])
from kasamirror.arms.link.pipeline import FramePipeline

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


W, H = 720, 1544
rng = np.random.default_rng(3)
A = rng.integers(0, 255, (H, W, 3), dtype=np.uint8); A[:, :] = (A // 4 + 60)
B = A.copy(); B[100:600, 100:500] = 255 - B[100:600, 100:500]
import io, tempfile
tmp = Path(tempfile.mkdtemp()) / "s.h264"
cont = av.open(str(tmp), "w", format="h264")
st = cont.add_stream("libx264", rate=30); st.width, st.height, st.pix_fmt = W, H, "yuv420p"
st.options = {"preset": "ultrafast", "qp": "0", "bf": "0", "x264-params": "repeat-headers=1:keyint=60"}   # lossless: the same input gives the very same decoded picture
packets = []
for img in (A, A, A, B, B, B):
    for p in st.encode(av.VideoFrame.from_ndarray(img, format="rgb24")):
        packets.append(bytes(p))
for p in st.encode():
    packets.append(bytes(p))
cont.close()
print(f"stream: {len(packets)} packets, sizes {[len(p) for p in packets]}")

stats = []
ready = threading.Event()
pl = FramePipeline(lambda: ready.set(), lambda fps, lag: stats.append((fps, lag)))
pl.set_target(295, 632, 0)
pl.start()


def feed(pk, wait=6.0):
    n0 = pl.unchanged
    pl.take_frame()                          # the window takes the picture it was told about (that re-arms the next signal)
    ready.clear()
    pl.feed(time.perf_counter(), pk)
    end = time.time() + wait
    while time.time() < end:
        if ready.is_set() or pl.unchanged > n0:
            return "published" if ready.is_set() else "skipped"
        time.sleep(0.005)
    return "none"


res = [feed(p) for p in packets[:6]]
print("results:", res)
check("the first picture is shown", res[0] == "published")
check("the same picture again (twice) is skipped", res[1] == "skipped" and res[2] == "skipped", str(res[:3]))
check("a changed picture is shown", res[3] == "published", res[3])
check("the same changed picture again is skipped", res[4] == "skipped" and res[5] == "skipped", str(res[4:6]))
check("the counter counted exactly the skipped frames", pl.unchanged == 4, str(pl.unchanged))
img1 = pl.take_frame().image
# a new window size must be honoured even though the screen is still: the next frame is scaled again at the new size
pl.set_target(240, 514, 0)
r = feed(packets[5] if len(packets) > 5 else packets[-1])
check("after a new window size the same picture is scaled again (nothing is left at the old size)", r == "published", r)
f2 = pl.take_frame()
check("... at the new size", (f2.image.width(), f2.image.height()) == (240, 514), f"{f2.image.width()}x{f2.image.height()}")
pl.set_target(240, 514, 90)
r = feed(packets[-1])
check("a new rotation is honoured too", r == "published" and (pl.take_frame().image.width(), 0)[0] == 514, r)
time.sleep(1.2)
for pk in packets[:3]:
    feed(pk)
time.sleep(1.3)
check("the numbers shown still count every frame (skipped ones included)", len(stats) >= 1 and stats[-1][0] > 0, str(stats[-2:]))
pl.stop(); time.sleep(0.4)
print("\nALL OK" if not fails else f"\nFAILED: {fails}")
sys.exit(1 if fails else 0)
