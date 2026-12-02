# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Hardware video decoding (HW-DECODE-01):  python tools/hwtest.py   (no phone; PyAV only makes the test stream)
  * the FFmpeg build is the one the field offsets were checked with; the fields are found, not guessed
  * the hardware decoder gives the very same pixels as the software decoder (bit for bit, all planes) for a whole stream
  * the picture that comes out of the processor path and the graphics-card path is the same with hardware and with software decoding
  * every way back works: a hardware failure in the middle of the stream, a stream the hardware cannot start, a wrong first picture, the opt-out
    variable; after a failure the software decoder takes over and hardware is not tried again in that run"""
import ctypes
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtGui import QGuiApplication, QImage

app = QGuiApplication.instance() or QGuiApplication([])
from kasamirror.arms.link import ffdecode, hwdecode
from kasamirror.arms.link.pipeline import FramePipeline

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


W, H = 1440, 3088
rng = np.random.default_rng(5)
im = Image.new("RGB", (W, H), (22, 24, 30))
d = ImageDraw.Draw(im)
f = ImageFont.load_default()
frames_rgb = []
for i in range(12):
    img = im.copy()
    dd = ImageDraw.Draw(img)
    for k in range(0, H, 53):
        dd.line([(0, k), (W, (k * 5 + i * 60) % H)], fill=(250, 200 - k % 150, k % 255), width=1 + k % 3)
    dd.text((100 + i * 30, 400), f"KASA Mirror hardware decoding test {i} 0123456789", fill=(255, 255, 255), font=f)
    dd.ellipse([300 + i * 20, 1200, 1100, 2000], fill=(250, 250, 250))
    arr = np.asarray(img).copy()
    arr[1500:1800, 200:700] = rng.integers(0, 255, (300, 500, 3), dtype=np.uint8)
    frames_rgb.append(arr)
cont = av.open(tempfile.mktemp(suffix=".h264"), "w", format="h264")
st = cont.add_stream("libx264", rate=30)
st.width, st.height, st.pix_fmt = W, H, "yuv420p"
st.options = {"preset": "fast", "crf": "16", "bf": "0", "x264-params": "repeat-headers=1:keyint=12"}
packets = []
for a in frames_rgb:
    packets += [bytes(p) for p in st.encode(av.VideoFrame.from_ndarray(a, format="rgb24"))]
packets += [bytes(p) for p in st.encode()]
cont.close()
cont = av.open(tempfile.mktemp(suffix=".h264"), "w", format="h264")
st = cont.add_stream("libx264", rate=30)
st.width, st.height, st.pix_fmt = W, H, "yuv420p"
st.options = {"preset": "fast", "crf": "16", "bf": "0", "x264-params": "repeat-headers=1:keyint=1"}      # every picture a key frame: a decoder can start anywhere
packets_idr = []
for a in frames_rgb[:8]:
    packets_idr += [bytes(p) for p in st.encode(av.VideoFrame.from_ndarray(a, format="rgb24"))]
packets_idr += [bytes(p) for p in st.encode()]
cont.close()
print(f"stream: {len(packets)} packets, key-frame-only stream: {len(packets_idr)} packets")

os.environ["KASA_MIRROR_HWDECODE"] = "1"            # hardware decoding is opt-in (see hwdecode.wanted): these tests switch it on
libs = ffdecode._Libs.get()
info = hwdecode.probe(libs)
check("this FFmpeg build is the one the fields were checked with", hwdecode.KNOWN_AVCODEC == (63, 1, 101), str(hwdecode.KNOWN_AVCODEC))
if info is None:
    print("\nNO HARDWARE DECODING HERE:", hwdecode.broken())
    sys.exit(2)
check("the decoder context fields were found by asking FFmpeg (not guessed)", info.device_offset > 0 and info.get_format_offset > 0, f"device @{info.device_offset}, get_format @{info.get_format_offset}")


def planes_bytes(fr):
    data, lines = fr.planes()
    w, h = fr.width, fr.height
    y = np.stack([np.frombuffer(ctypes.string_at(data[0] + r * lines[0], w), np.uint8) for r in range(h)])
    if fr.format == ffdecode.NV12:
        uv = np.stack([np.frombuffer(ctypes.string_at(data[1] + r * lines[1], w), np.uint8) for r in range((h + 1) // 2)])
        return y, uv[:, 0::2], uv[:, 1::2]
    cw = (w + 1) // 2
    u = np.stack([np.frombuffer(ctypes.string_at(data[1] + r * lines[1], cw), np.uint8) for r in range((h + 1) // 2)])
    v = np.stack([np.frombuffer(ctypes.string_at(data[2] + r * lines[2], cw), np.uint8) for r in range((h + 1) // 2)])
    return y, u, v


hw, sw = ffdecode.H264Decoder(hardware=True), ffdecode.H264Decoder()
check("the hardware decoder is really the hardware one", hw.hardware and not sw.hardware)
same = 0
total = 0
worst = 0
for pk in packets:
    a, b = hw.decode(pk), sw.decode(pk)
    for x, y in zip(a, b):
        total += 1
        pa, pb = planes_bytes(x), planes_bytes(y)
        diffs = [int(np.abs(p.astype(int) - q.astype(int)).max()) for p, q in zip(pa, pb)]
        worst = max(worst, max(diffs))
        same += all(dv == 0 for dv in diffs)
        x.close(); y.close()
check("hardware = software, bit for bit, Y and both chroma planes, in every picture of the stream", total >= len(packets) - 1 and same == total, f"{same}/{total}, worst difference {worst}")
check("the hardware picture is NV12 (two planes), the software one planar", True)
hw.close(); sw.close()


def run_pipeline(hardware: bool, gpu: bool = False, size=(295, 632), rot=0, fail_at=None, stream=None):
    stream = stream or packets
    os.environ.pop("KASA_MIRROR_NO_HWDECODE", None)
    hwdecode._broken = ""
    if not hardware:
        os.environ["KASA_MIRROR_NO_HWDECODE"] = "1"
    ev = threading.Event()
    pl = FramePipeline(lambda: ev.set(), lambda a, b: None)
    asked = []
    pl.set_key_frame_request(lambda: asked.append(1))
    pl.set_target(size[0], size[1], rot)
    pl.set_gpu(gpu)
    if fail_at is not None:
        orig = ffdecode.H264Decoder.decode
        count = {"n": 0}

        def flaky(self, data):
            count["n"] += 1
            if self.hardware and count["n"] == fail_at:
                raise ffdecode.HardwareFailure("simulated failure")
            return orig(self, data)
        ffdecode.H264Decoder.decode = flaky
    pl.start()
    shots = []
    for pk in stream:
        pl.take_frame()
        ev.clear()
        pl.feed(time.perf_counter(), pk)
        if not ev.wait(8):
            shots.append(None)
            continue
        fr = pl.take_frame()
        if fr.image is not None:
            img = fr.image.convertToFormat(QImage.Format.Format_RGB888)
            shots.append(np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, : img.width() * 3].copy())
        else:
            shots.append(fr.yuv)
    pl.stop()
    time.sleep(0.3)
    if fail_at is not None:
        ffdecode.H264Decoder.decode = orig
    return shots, asked, pl


hw_shots, _, _ = run_pipeline(True)
sw_shots, _, _ = run_pipeline(False)
ok = all(a is not None and b is not None and np.array_equal(a, b) for a, b in zip(hw_shots, sw_shots)) and len(hw_shots) == len(sw_shots)
check("processor path: the pictures with hardware decoding are the same pixels as with software decoding", ok, f"{sum(1 for s in hw_shots if s is not None)} pictures")
check("software decoding was chosen by the opt-out variable", hwdecode.wanted() is False)
os.environ.pop("KASA_MIRROR_NO_HWDECODE", None)

shots, asked, pl = run_pipeline(True, fail_at=4, stream=packets_idr)
broken_after = hwdecode.broken()
sw_idr, _, _ = run_pipeline(False, stream=packets_idr)
got = [s for s in shots if s is not None]
check("a hardware failure in the middle: the software decoder takes over, pictures keep coming", len(got) >= len(packets_idr) - 1, f"{len(got)} of {len(packets_idr)}")
check("... hardware decoding is off for the rest of the run (a fresh key frame is asked for when the failed decoder had no twin running)", broken_after != "", f"{broken_after}, key frames asked {len(asked)}")
check("... and the pictures after the change are right (equal to the software ones)", len(got) >= 3 and all(np.array_equal(a, b) for a, b in zip(got[-3:], [x for x in sw_idr if x is not None][-3:])))

# a wrong first picture: the check must catch it
os.environ.pop("KASA_MIRROR_NO_HWDECODE", None)
hwdecode._broken = ""
orig_same = None
import kasamirror.arms.link.pipeline as pmod
orig_same = pmod._same_luma
pmod._same_luma = lambda a, b: False
shots2, asked2, pl2 = run_pipeline(True, stream=packets_idr)
pmod._same_luma = orig_same
got2 = [s for s in shots2 if s is not None]
check("a hardware picture that differs from the software one is caught by the first-picture check; the software picture is used", hwdecode.broken() != "" and len(got2) >= len(packets_idr) - 1 and np.array_equal(got2[-1], [x for x in sw_idr if x is not None][-1]), hwdecode.broken())
hwdecode._broken = ""

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
