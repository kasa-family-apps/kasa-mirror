# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How sharp is the mirrored picture compared with an ideal downscale of the phone's real screen?

Opens the real window on one phone, puts it at a few sizes, grabs the video widget and compares its
sharpness (variance of the Laplacian) with the full-resolution screenshot resized to the same size.
A ratio near 1.0 means the mirror is as sharp as it can be at that window size.
"""
import io
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from _rig import Rig  # noqa: E402

serial = sys.argv[1]
rig = Rig()
app = rig.app
window = rig.window


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def lap_var(gray: np.ndarray) -> float:
    g = gray.astype(float)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(lap.var())


def screenshot() -> Image.Image:
    raw = subprocess.run([adb.adb_path(), "-s", serial, "exec-out", "screencap", "-p"], capture_output=True).stdout
    return Image.open(io.BytesIO(raw)).convert("RGB")


adb.run(["shell", "input", "keyevent", "KEYCODE_HOME"], serial)
device = next(d for d in adb.list_devices() if d.serial == serial)
view = rig.open(device)
view.fit.set_locked(True)
pause(3.0)
reference = screenshot()
print(f"dpr {window.devicePixelRatioF()}, phone screenshot {reference.size}, stream {view.link.native_size}")

for width in (430, 300, 600, 800):
    window.resize(width, 1000)
    pause(1.5)
    v = view.canvas
    dpr = v.devicePixelRatioF()
    pix = v.grab()
    img = pix.toImage().convertToFormat(pix.toImage().Format.Format_RGB888)
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width() * 3]
    ours = arr.reshape(img.height(), img.width(), 3)
    # the frame is centred with black bars: take the box where the picture really is
    mask = ours.sum(axis=2) > 60
    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = ours[y0:y1, x0:x1]
    ideal = np.asarray(reference.resize((crop.shape[1], crop.shape[0]), Image.LANCZOS))
    gc = crop.mean(axis=2)
    gi = ideal.mean(axis=2)
    print(f"window {window.width()}x{window.height()}  picture {crop.shape[1]}x{crop.shape[0]} device px  "
          f"sharpness ours {lap_var(gc):7.1f}  ideal {lap_var(gi):7.1f}  ratio {lap_var(gc) / lap_var(gi):.2f}")
    Image.fromarray(crop).save(Path(__file__).parent / f"sharp_ours_{width}.png")
    Image.fromarray(ideal).save(Path(__file__).parent / f"sharp_ideal_{width}.png")

window.close()
pause(0.3)

