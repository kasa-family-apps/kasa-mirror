# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The graphics-card picture (GPU-01):  python tools/gltest.py   (no phone; PyAV only makes the test stream; needs a window station)
The same decoded pictures are drawn by the graphics-card path and by the software path inside a real Canvas; the two are compared with each other and
with the original picture shrunk by a good filter. The card must be at least as faithful and as sharp as the software, in every size and rotation the
program uses, and the software path must keep working when the card path is switched off or fails."""
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QObject, QSize, Signal
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from kasamirror.arms.link.pipeline import FramePipeline
from kasamirror.arms.viewer import glpicture
from kasamirror.arms.viewer.canvas import Canvas

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


check("OpenGL 3.3 is available on this computer", glpicture.available())
if not glpicture.available():
    print("\nNO GRAPHICS CARD PATH HERE: nothing more to test")
    sys.exit(1)

W, H = 1440, 3088
im = Image.new("RGB", (W, H), (22, 24, 30))
d = ImageDraw.Draw(im)
f = ImageFont.load_default()
for i, y in enumerate(range(60, H - 60, 86)):
    t = Image.new("RGB", (W // 3, 16), (22, 24, 30))
    ImageDraw.Draw(t).text((2, 2), f"Wi-Fi settings {i:03d} Bluetooth Notifications 0123456789", fill=(235, 235, 240), font=f)
    im.paste(t.resize((t.width * 3, t.height * 3), Image.NEAREST), (40, y))
    d.line([(40, y + 60), (W - 40, y + 60)], fill=(120, 120, 130), width=2)
d.ellipse([300, 1200, 1100, 2000], fill=(250, 250, 250))
d.ellipse([500, 1400, 900, 1800], fill=(200, 40, 40))
for k in range(0, H, 23):
    d.line([(0, k), (W, (k * 7) % H)], fill=(250, 200 - k % 150, k % 255), width=1)
cont = av.open(tempfile.mktemp(suffix=".h264"), "w", format="h264")
st = cont.add_stream("libx264", rate=30)
st.width, st.height, st.pix_fmt = W, H, "yuv420p"
st.options = {"preset": "fast", "crf": "10", "bf": "0", "x264-params": "repeat-headers=1"}
packets = [bytes(p) for p in st.encode(av.VideoFrame.from_image(im))] + [bytes(p) for p in st.encode()]
cont.close()


class StubLink(QObject):
    frame_ready = Signal()
    is_running = True

    def __init__(self):
        super().__init__()
        self.serial = "STUB"
        self.gpu = False
        self.pipe = FramePipeline(self.frame_ready.emit, lambda a, b: None)
        self.pipe.start()

    def set_target(self, w, h, r=0):
        self.pipe.set_target(w, h, r)

    def set_gpu_output(self, on):
        self.gpu = on
        self.pipe.set_gpu(on)

    def take_frame(self):
        return self.pipe.take_frame()

    def send_touch(self, *a): pass
    def send_key(self, *a): pass
    def tap_key(self, *a): pass
    def send_text(self, *a): pass
    def send_scroll(self, *a): pass


def pump(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


def render(gpu: bool, size, rotation=0, zoom=None):
    glpicture._PROBE = bool(gpu)
    link = StubLink()
    cv = Canvas(link)
    cv.resize(*size)
    cv.show()
    pump(0.4)
    if rotation:
        cv.rotate_view(rotation)
    if zoom is not None:
        cv.set_zoom_size(QSize(*zoom))
    link.pipe.feed(time.perf_counter(), packets[0])
    t = time.time() + 15
    while time.time() < t and not cv.native_size()[0]:
        pump(0.05)
    pump(0.8)
    for _ in range(4):                      # the picture again, now that the window's size is known (a still phone keeps sending its picture)
        link.pipe.feed(time.perf_counter(), packets[0])
        pump(0.6)
    ok_mode = (cv.gpu_active == gpu)
    if gpu and not ok_mode:
        print('   card path error:', getattr(cv, '_gl_error', '?'))
    img = cv.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
    w, h = img.width(), img.height()
    a = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, : w * 3].reshape(h, w, 3).astype(np.float32).copy()
    shown = cv.picture_size()
    res = (a, ok_mode, shown, cv.view_rotation)
    cv.hide()
    link.pipe.stop()
    cv.dispose()                            # what the program does when a tab closes: the graphics objects are freed in their own context
    cv.deleteLater()
    pump(0.2)
    return res


def lap(z):
    l = z[1:-1, 1:-1] * 4 - z[:-2, 1:-1] - z[2:, 1:-1] - z[1:-1, :-2] - z[1:-1, 2:]
    return float(l.var())


def gray(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


for label, size, rot, zoom in (("fills the area 300x643", (300, 643), 0, None), ("smaller 220x470", (220, 470), 0, None),
                               ("rotated 90 degrees 643x300", (643, 300), 90, None), ("rotated 180 degrees 300x643", (300, 643), 180, None),
                               ("rotated 270 degrees 643x300", (643, 300), 270, None), ("bigger than the area (zoom 400x858 in 300x500)", (300, 500), 0, (400, 858)),
                               ("nearly the phone's own size 1000x2144", (1000, 2144), 0, None)):
    cpu, ok1, shown_c, _ = render(False, size, rot, zoom)
    gpu, ok2, shown_g, _ = render(True, size, rot, zoom)
    check(f"[{label}] the two paths ran as asked (software / graphics card)", ok1 and ok2, f"cpu path {ok1}, card path {ok2}")
    if not (ok1 and ok2):
        continue
    pw, ph = shown_c
    # the reference: the original picture shrunk by a good filter to the shown size, rotated like the view
    ref = im.resize((int(pw), int(ph)) if rot % 180 == 0 else (int(ph), int(pw)), Image.LANCZOS)
    ref = np.asarray(ref.rotate(-rot, expand=True)).astype(np.float32)
    # find the picture inside the grab (the background is 12,12,14): the picture starts where the software path puts it
    def crop(a):
        h, w = ref.shape[:2]
        x0 = max(0, (a.shape[1] - w) // 2) if zoom is None else 0
        y0 = 0
        return a[y0:y0 + h, x0:x0 + w]
    c, g = crop(cpu), crop(gpu)
    import os
    if os.environ.get('GLDUMP') and label.startswith('fills'):
        Image.fromarray(cpu.astype(np.uint8)).save(os.environ['GLDUMP'] + '/cpu_full.png'); Image.fromarray(gpu.astype(np.uint8)).save(os.environ['GLDUMP'] + '/gpu_full.png'); Image.fromarray(ref.astype(np.uint8)).save(os.environ['GLDUMP'] + '/ref.png')
    r = ref[: c.shape[0], : c.shape[1]]
    d_cg = float(np.abs(c - g).mean())
    mad_c, mad_g = float(np.abs(c - r).mean()), float(np.abs(g - r).mean())
    sh_c, sh_g = lap(gray(c)) / lap(gray(r)), lap(gray(g)) / lap(gray(r))
    check(f"[{label}] graphics card vs software: the pictures are practically the same", d_cg < 5.0, f"mean difference {d_cg:.2f} / 255, size {c.shape[1]}x{c.shape[0]}")
    check(f"[{label}] the card is as faithful to the original as the software", mad_g <= mad_c + 0.6, f"card {mad_g:.2f}, software {mad_c:.2f}")
    check(f"[{label}] the card is as sharp as the software", sh_g >= sh_c - 0.04, f"card {sh_g:.3f}, software {sh_c:.3f}")

# while an edge is held the card draws in one cheap pass; it must look like the full filter (same place, same colours, a little softer), and the full filter is back the moment the edge is let go
from kasamirror.ports import resizing  # noqa: E402
for label, size, rot in (("300x643", (300, 643), 0), ("rotated 90 degrees 643x300", (643, 300), 90)):
    full, ok_f, _s, _r = render(True, size, rot)
    resizing.set(True)
    quick, ok_q, _s2, _r2 = render(True, size, rot)
    resizing.set(False)
    again, ok_a, _s3, _r3 = render(True, size, rot)
    if not (ok_f and ok_q and ok_a):
        check(f"[drag filter {label}] the card path ran", False)
        continue
    h_ = min(full.shape[0], quick.shape[0]); w_ = min(full.shape[1], quick.shape[1])
    def pooled(x):                                        # the picture in 8 x 8 blocks: the same places and colours, whatever the fine detail does
        x = x[: h_ // 8 * 8, : w_ // 8 * 8]
        return x.reshape(x.shape[0] // 8, 8, x.shape[1] // 8, 8, 3).mean(axis=(1, 3))
    d = float(np.abs(pooled(full[:h_, :w_]) - pooled(quick[:h_, :w_])).mean())
    check(f"[drag filter {label}] the cheap picture is the same picture: same places and colours (blocks differ by {d:.2f} / 255; the finest detail is softer while dragging)", d < 4.0)
    h2 = min(full.shape[0], again.shape[0]); w2 = min(full.shape[1], again.shape[1])
    check(f"[drag filter {label}] once the edge is let go the full filter draws again (identical to before)", float(np.abs(full[:h2, :w2] - again[:h2, :w2]).mean()) < 0.5)

# the fallback: a card path that fails hands over to the software path
glpicture._PROBE = True
link = StubLink()
cv = Canvas(link)
cv.resize(300, 643)
cv.show()
pump(0.4)
cv._gl._fail("test failure")
pump(0.6)
check("a failing card path is dropped and the link is told to send scaled pictures again", cv._gl is None and link.gpu is False)
link.pipe.feed(time.perf_counter(), packets[0])
t = time.time() + 15
while time.time() < t and not cv.native_size()[0]:
    pump(0.05)
pump(0.5)
img = cv.grab().toImage()
check("... and the software path shows the picture afterwards", cv.native_size()[0] > 0 and img.width() > 0)
link.pipe.stop()
cv.dispose()                                 # the program's way out: the picture's graphics objects are freed in their own context, then the widget goes
cv.close()
cv.deleteLater()
from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
pump(0.3)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
