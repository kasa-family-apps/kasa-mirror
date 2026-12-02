# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The scaler's result must never be a window onto FFmpeg's own buffer (it is reused and freed when the size changes).
That used to happen exactly when the row length was already aligned (width a multiple of 32/64), so crashes showed up only at some window sizes."""
import ctypes, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QCoreApplication
from kasamirror.arms.link import PhoneLink, ffdecode
from kasamirror.arms.link.ffdecode import _OFF_DATA
from ctypes import c_void_p

serial = sys.argv[1]
app = QCoreApplication([])
link = PhoneLink(serial, max_fps=30)
packets = []
real = link._pipeline.feed
link._pipeline.feed = lambda ts, data: (packets.append(data), real(ts, data))
link.start()
t = time.time() + 4
while time.time() < t: app.processEvents(); time.sleep(0.01)
link.stop(); app.processEvents()
dec = ffdecode.H264Decoder(); frames = []
for p in packets:
    try: frames += dec.decode(p)
    except ffdecode.DecodeError: pass
print("decoded frames:", len(frames))
sc = ffdecode.Scaler(); bad = 0
for width in (320, 384, 448, 480, 512, 640, 1280, 431, 437):
    arr = sc.rgb(frames[-1], width, int(width * 2.14), "BICUBIC")
    dst = c_void_p.from_address(sc._dst + _OFF_DATA).value
    stride = ctypes.c_int.from_address(sc._dst + ffdecode._OFF_LINESIZE).value
    inside = dst <= arr.ctypes.data < dst + stride * arr.shape[0]
    print(f"width {width}: stride {stride} (row {width*3})  shares FFmpeg buffer: {inside}")
    bad += inside
print("FAILED" if bad else "ALL OK")
sys.exit(1 if bad else 0)
