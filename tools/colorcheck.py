# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Which colour conversion matches the phone's real screen: PyAV's, or plain swscale defaults?

Compares the last decoded frame (screen is static) with a lossless screencap taken at the same time.
"""
import io
import subprocess
import sys
import time
from pathlib import Path

import av
import numpy as np
from PIL import Image
from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.link import ffdecode  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

serial = sys.argv[1]
app = QCoreApplication([])
adb.run(["shell", "input", "keyevent", "KEYCODE_HOME"], serial)
time.sleep(1.0)
session = PhoneLink(serial, max_fps=30)
packets = []
real_put = session._pipeline.feed
session._pipeline.feed = lambda ts, data: (packets.append(data), real_put(ts, data))
session.start()
t = time.time() + 4
while time.time() < t:
    app.processEvents()
    time.sleep(0.01)
shot = np.asarray(Image.open(io.BytesIO(adb.screencap(serial))).convert("RGB")).astype(int)
session.stop()
app.processEvents()

codec = av.CodecContext.create("h264", "r")
last_av = None
for d in packets:
    for p in codec.parse(d):
        for f in codec.decode(p):
            last_av = f
av_rgb = last_av.reformat(format="rgb24").to_ndarray().astype(int)
print("PyAV frame metadata: colorspace", last_av.colorspace, "| color_range", last_av.color_range, "| format", last_av.format.name)

dec, scaler = ffdecode.H264Decoder(), ffdecode.Scaler()
last = None
for d in packets:
    for f in dec.decode(d):
        if last:
            last.close()
        last = f
new_rgb = scaler.rgb(last, last.width, last.height, "BICUBIC").astype(int)

h = min(shot.shape[0], av_rgb.shape[0], new_rgb.shape[0])
w = min(shot.shape[1], av_rgb.shape[1], new_rgb.shape[1])
for label, img in (("PyAV (uses frame colour tags)", av_rgb), ("new, swscale defaults", new_rgb)):
    err = np.abs(img[:h, :w] - shot[:h, :w])
    print(f"{label:<30} mean error vs real screen {err.mean():.3f}   per channel R,G,B bias "
          f"{(img[:h, :w] - shot[:h, :w]).reshape(-1, 3).mean(axis=0).round(2)}")
