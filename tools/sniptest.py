# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Screenshot and region snip, end to end on a real phone, checked against a separate screencap."""
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtTest import QTest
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


def wait_for(cond, timeout=10):
    t = time.time() + timeout
    while time.time() < t:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def to_array(image: QImage) -> np.ndarray:
    img = image.convertToFormat(QImage.Format.Format_RGB888)
    buf = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return buf[:, :img.width() * 3].reshape(img.height(), img.width(), 3).copy()   # copy: img is freed on return


adb.run(["shell", "input", "keyevent", "KEYCODE_HOME"], serial)
device = next(d for d in adb.list_devices() if d.serial == serial)
view = rig.open(device)
pause(3.0)
clip = QGuiApplication.clipboard()
reference = QImage.fromData(adb.screencap(serial), "PNG")
print(f"phone screen {reference.width()}x{reference.height()}")

# 1) whole screen, no overlay
clip.clear()
rig.capture(serial).take(False)
wait_for(lambda: not clip.image().isNull())
whole = clip.image()
print(f"whole screen to clipboard: {whole.width()}x{whole.height()}   status: {view.status.text()}")
diff = np.abs(to_array(whole).astype(int) - to_array(reference).astype(int)).mean()
print(f"  pixel difference to a separate screencap: {diff:.2f} (0 = identical; the clock may differ slightly)")

# 2) region with the overlay and a mouse drag
clip.clear()
rig.capture(serial).take(True)
wait_for(lambda: rig.capture(serial)._overlay is not None)
overlay = rig.capture(serial)._overlay
pause(0.5)
t = overlay._target
overlay_info = {"child": (not overlay.isWindow()) and overlay.parent() is view.canvas, "size": (overlay.width(), overlay.height()),
                "canvas": (view.canvas.width(), view.canvas.height())}
print(f"overlay {overlay.width()}x{overlay.height()}, picture shown at {t.width():.0f}x{t.height():.0f} "
      f"(real {reference.width()}x{reference.height()})")
x0, y0 = t.x() + t.width() * 0.15, t.y() + t.height() * 0.30
x1, y1 = t.x() + t.width() * 0.85, t.y() + t.height() * 0.42
QTest.mousePress(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x0), round(y0)))
for i in range(1, 9):
    QTest.mouseMove(overlay, QPoint(round(x0 + (x1 - x0) * i / 8), round(y0 + (y1 - y0) * i / 8)))
    pause(0.02)
QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                   QPoint(round(x1), round(y1)))
wait_for(lambda: not clip.image().isNull())
crop = clip.image()
shown_w, shown_h = abs(x1 - x0), abs(y1 - y0)
print(f"region: dragged {shown_w:.0f}x{shown_h:.0f} on screen -> clipboard {crop.width()}x{crop.height()} "
      f"(that is {crop.width() / shown_w:.1f}x the on-screen size)")
k = reference.width() / t.width()
ex, ey = round((x0 - t.x()) * k), round((y0 - t.y()) * k)
ref_crop = reference.copy(ex, ey, crop.width(), crop.height())
d = np.abs(to_array(crop).astype(int) - to_array(ref_crop).astype(int)).mean()
print(f"  difference of that region to the same place in a separate screencap: {d:.2f}")
crop.save(str(Path(__file__).parent / "ui_snip_region.png"))
print("overlay closed:", rig.capture(serial)._overlay is None, "| status:", view.status.text())
inside_window = overlay_info["child"] and overlay_info["size"] == overlay_info["canvas"]
print("SNIP-IN-WINDOW:", "OK" if inside_window else "FAIL", overlay_info, "| cut matches a separate screencap:", "OK" if d < 5 else "FAIL")

# 3) cancel with Esc
rig.capture(serial).take(True)
wait_for(lambda: rig.capture(serial)._overlay is not None)
clip.clear()
QTest.keyClick(rig.capture(serial)._overlay, Qt.Key.Key_Escape)
pause(0.3)
print("Esc: clipboard untouched:", clip.image().isNull(), "| status:", view.status.text())

# 4) rotated view: the cut is taken in the orientation the user sees
view.canvas.rotate_view(90)
pause(1.0)
clip.clear()
rig.capture(serial).take(False)
wait_for(lambda: not clip.image().isNull())
print(f"view rotated 90: whole screen {clip.image().width()}x{clip.image().height()}")

window.close()
pause(0.3)

