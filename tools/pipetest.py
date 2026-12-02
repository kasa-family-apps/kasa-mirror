# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The picture path (decode, scale, rotate, hand to Qt) gives exactly the same pixels as the earlier numpy version, for every size and
rotation the program uses:  python tools/pipetest.py [baseline git commit, default eeb9dce]
A made-up H.264 stream (PyAV, developer tool only) is decoded by the baseline source tree (git archive) and by this tree, frame by frame, and the
final pictures are compared byte for byte. No phone is needed. The program itself imports no numpy and no PyAV."""
import os
import pickle
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "eeb9dce"
CONFIGS = [(0, 0, 0), (295, 632, 0), (300, 643, 90), (632, 295, 180), (295, 632, 270), (800, 1700, 0), (1440, 3088, 0), (400, 800, 90)]

RUNNER = r'''
import pickle, sys, threading, time
sys.path.insert(0, sys.argv[1])
from PySide6.QtGui import QGuiApplication, QImage
app = QGuiApplication.instance() or QGuiApplication([])
from kasamirror.arms.link.pipeline import FramePipeline
packets = pickle.load(open(sys.argv[2], "rb")); configs = pickle.load(open(sys.argv[3], "rb")); out = []
for tw, th, rot in configs:
    ev = threading.Event(); pl = FramePipeline(lambda: ev.set(), lambda f, l: None); pl.set_target(tw, th, rot); pl.start(); shots = []
    for pk in packets:
        ev.clear(); pl.feed(time.perf_counter(), pk)
        if not ev.wait(20): shots.append(None); continue
        fr = pl.take_frame(); img = fr.image.convertToFormat(QImage.Format.Format_RGB888)
        w, h = img.width(), img.height(); bpl = img.bytesPerLine(); raw = bytes(img.constBits())
        shots.append((w, h, b"".join(raw[y * bpl: y * bpl + w * 3] for y in range(h)), fr.native_w, fr.native_h, fr.view_rotation))
    pl.stop(); time.sleep(0.4); out.append(shots)
pickle.dump(out, open(sys.argv[4], "wb"))
'''


def make_stream(path):
    import av
    import numpy as np
    from PIL import Image, ImageDraw
    w, h, n = 1440, 3088, 5
    c = av.open(str(path), "w", format="h264")
    s = c.add_stream("libx264", rate=30); s.width, s.height, s.pix_fmt = w, h, "yuv420p"
    s.options = {"preset": "ultrafast", "crf": "18", "bf": "0", "x264-params": "repeat-headers=1:keyint=30"}
    rng = np.random.default_rng(7)
    pk = []
    for i in range(n):
        im = Image.new("RGB", (w, h), (20 + i * 5, 60, 90))
        d = ImageDraw.Draw(im)
        for k in range(0, h, 37):
            d.line([(0, k), (w, (k * 3 + i * 40) % h)], fill=(250, 250 - k % 200, k % 255), width=1 + k % 3)
        d.text((100 + i * 20, 300), "KASA Mirror sharpness test 0123456789", fill=(255, 255, 255))
        a = np.asarray(im).copy(); a[500:900, 300:700] = rng.integers(0, 255, (400, 400, 3), dtype=np.uint8)
        for p in s.encode(av.VideoFrame.from_ndarray(a, format="rgb24")): pk.append(bytes(p))
    for p in s.encode(): pk.append(bytes(p))
    c.close()
    return pk


def run(tree, packets_file, configs_file):
    out = Path(tempfile.mkdtemp()) / "out.pkl"
    code = Path(tempfile.mkdtemp()) / "run.py"; code.write_text(RUNNER, encoding="utf-8")
    r = subprocess.run([sys.executable, str(code), str(tree), str(packets_file), str(configs_file), str(out)], capture_output=True, text=True, timeout=600)
    if r.returncode:
        print(r.stderr[-1500:]); raise SystemExit(2)
    return pickle.loads(out.read_bytes())


tmp = Path(tempfile.mkdtemp())
(tmp / "old").mkdir()
subprocess.run(["git", "-C", str(ROOT), "archive", "--format=zip", "-o", str(tmp / "old.zip"), BASE, "kasamirror"], check=True)
import zipfile
zipfile.ZipFile(tmp / "old.zip").extractall(tmp / "old")
packets = make_stream(tmp / "s.h264"); pf = tmp / "p.pkl"; pf.write_bytes(pickle.dumps(packets)); cf = tmp / "c.pkl"; cf.write_bytes(pickle.dumps(CONFIGS))
print(f"baseline {BASE}: {len(packets)} packets")
old = run(tmp / "old", pf, cf); new = run(ROOT, pf, cf)
bad = 0
for cfg, so, sn in zip(CONFIGS, old, new):
    ok = len(so) == len(sn) and all(a is not None and b is not None and a == b for a, b in zip(so, sn))
    size = None if not so or so[0] is None else (so[0][0], so[0][1])
    print(("OK    " if ok else "FAIL  ") + f"target {cfg}: {len(sn)} pictures, {size}, identical to the baseline byte for byte" if ok else f"FAIL  target {cfg}: pictures differ")
    bad += not ok
print("\nALL OK" if not bad else f"\n{bad} FAILED")
sys.exit(1 if bad else 0)
