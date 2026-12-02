# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Region snip in a rotated view (POLISH-01): the part the user drags on the frozen picture must come from the same place of the phone's
screen, in portrait and landscape phones and in all four view rotations. No phone needed: a synthetic screenshot whose every pixel
encodes its own coordinates goes through the real capture path (rotation + overlay + mouse drag), and the cut is compared with what
the viewer's own geometry (the one that maps clicks to the phone) says lies under the dragged rectangle.
Run: python tools/snipregiontest.py"""
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _rig import Rig  # noqa: E402
from kasamirror.arms.capture import CaptureFeature  # noqa: E402
from kasamirror.arms.viewer import geometry  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig("tr")
app = rig.app


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def coord_image(w, h):
    """Every pixel says where it is: R,G = x,y low bytes; B = x,y high bits."""
    ys, xs = np.mgrid[0:h, 0:w]
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 0], arr[..., 1] = xs & 255, ys & 255
    arr[..., 2] = (xs >> 8) | ((ys >> 8) << 4)
    arr[..., 3] = 255
    img = QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    return img


def native_xy(img, px, py):
    c = img.pixelColor(px, py)
    return c.red() | ((c.blue() & 15) << 8), c.green() | ((c.blue() >> 4) << 8)


anchor = QWidget()
anchor.resize(420, 700)
anchor.show()
# the drag, as fractions of the displayed picture: from (0.20, 0.10) to (0.70, 0.45)
FR = (0.20, 0.10, 0.70, 0.45)
for label, nw, nh in (("portrait phone 400x880", 400, 880), ("landscape phone 880x400", 880, 400)):
    native = coord_image(nw, nh)
    for rot in (0, 90, 180, 270):
        feature = CaptureFeature("TEST", "Test", anchor, lambda r=rot: r)
        got = []
        feature._region = True
        feature._on_grabbed(native, "")
        ov = feature._overlay
        ov.finished.connect(got.append)
        pause(0.1)
        t = ov._target
        rw, rh = geometry.rotated_size(nw, nh, rot)
        x0, y0 = t.x() + FR[0] * t.width(), t.y() + FR[1] * t.height()
        x1, y1 = t.x() + FR[2] * t.width(), t.y() + FR[3] * t.height()
        QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x0), round(y0)))
        QTest.mouseMove(ov, QPoint(round(x1), round(y1)))
        QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x1), round(y1)))
        pause(0.1)
        crop = got[0] if got else None
        if crop is None:
            check(f"{label}, view {rot}: a cut was made", False)
            continue
        # what the viewer's geometry says lies under the dragged corners (displayed picture = the overlay's target, in whole pixels)
        pl = geometry.Placement(t.width() / rw, round(t.width()), round(t.height()), round(t.x()), round(t.y()))
        a = geometry.to_native(round(x0), round(y0), pl, nw, nh, rot, clamp=True)
        b = geometry.to_native(round(x1), round(y1), pl, nw, nh, rot, clamp=True)
        exp = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))     # expected native box (approx.)
        # the cut, mapped back to the phone: its corner pixels carry the phone coordinates they came from
        W, H = crop.width(), crop.height()
        pts = [native_xy(crop, px, py) for px, py in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1))]
        got_box = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        tol = 3 / pl.scale + 2                                        # a few screen pixels of aiming round-off, in phone pixels
        ok = all(abs(g - e) <= tol for g, e in zip(got_box, exp))
        # shape: a cut that is wider than tall on the screen must be wider than tall in the picture the user sees
        shown_ratio = (FR[2] - FR[0]) * rw / ((FR[3] - FR[1]) * rh)
        ok_shape = abs(W / H - shown_ratio) < 0.06 * shown_ratio
        check(f"{label}, view rotated {rot}: cut comes from the dragged place", ok, f"expected box {exp}, got {got_box}, tol {tol:.1f}")
        ok_orient = all(abs(g - e) <= tol for g, e in zip(pts[0] + pts[3], a + b))        # top-left of the cut = where the drag began, bottom-right = where it ended (no flip/mirror)
        check(f"{label}, view rotated {rot}: cut is not mirrored or turned (its corners are the dragged corners)", ok_orient, f"{pts[0]}->{a}, {pts[3]}->{b}")
        check(f"{label}, view rotated {rot}: cut has the shape the user dragged and is upright (as seen)", ok_shape, f"{W}x{H}, wanted ratio {shown_ratio:.2f}")
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
