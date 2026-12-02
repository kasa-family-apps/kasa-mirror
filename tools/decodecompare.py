# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Old decoder (PyAV) against the new one (PySide6's LGPL FFmpeg through ctypes) on identical packets.

PyAV is only imported here, as a reference; the application itself no longer uses it.
"""
import sys
import time
from pathlib import Path

import av
import numpy as np
from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.link import ffdecode  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

serial = sys.argv[1]
app = QCoreApplication([])
adb.run(["shell", "input", "keyevent", "KEYCODE_HOME"], serial)

session = PhoneLink(serial, max_fps=30)
packets = []
real_put = session._pipeline.feed


def tap(ts, data):
    packets.append(data)
    real_put(ts, data)


session._pipeline.feed = tap
session.start()
t = time.time() + 4
while time.time() < t:
    app.processEvents()
    time.sleep(0.01)
session.stop()
app.processEvents()
print(f"captured {len(packets)} packets, {sum(map(len, packets)) / 1e6:.2f} MB")
print("FFmpeg in use by the app:", ffdecode.library_license(), "| directory:", ffdecode._Libs.get().directory)

# reference: PyAV
ref_codec = av.CodecContext.create("h264", "r")
ref_native, ref_small = [], []
for data in packets:
    for pkt in ref_codec.parse(data):
        for fr in ref_codec.decode(pkt):
            ref_native.append(fr.reformat(format="rgb24").to_ndarray())
            ref_small.append(fr.reformat(width=424, height=893, format="rgb24", interpolation="LANCZOS").to_ndarray())

# new: ctypes on Qt's FFmpeg
dec, scaler = ffdecode.H264Decoder(), ffdecode.Scaler()
new_native, new_small = [], []
for data in packets:
    for fr in dec.decode(data):
        new_native.append(scaler.rgb(fr, fr.width, fr.height, "BICUBIC"))
        new_small.append(scaler.rgb(fr, 424, 893, "LANCZOS"))
        fr.close()
dec.close()
scaler.close()

print(f"frames decoded: PyAV {len(ref_native)}, new {len(new_native)}")
n = min(len(ref_native), len(new_native))
for label, a, b in (("native size", ref_native, new_native), ("424x893 Lanczos", ref_small, new_small)):
    diffs = [np.abs(a[i].astype(int) - b[i].astype(int)).mean() for i in range(n)]
    worst = max(np.abs(a[i].astype(int) - b[i].astype(int)).max() for i in range(n))
    print(f"{label:<16} mean abs difference {np.mean(diffs):.4f}  (max over frames {max(diffs):.4f}, worst pixel {worst})")
print("frame shape new:", new_native[0].shape, "| first frames identical to PyAV:", np.array_equal(ref_native[0], new_native[0]))
