# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The phone's quick PNG writer (server .../platform/FastPng.java), run on the PC with the JDK: what comes out opens as a PNG and has exactly the pixels that went in,
also with row padding, with fewer rows than threads and with rows that depend on the row above across two threads' bands. No phone."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication, QImage

app = QGuiApplication.instance() or QGuiApplication([])
javac = Path(os.environ.get("JAVA_HOME") or r"C:\Program Files\Android\Android Studio\jbr") / "bin" / "javac.exe"
failed = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        failed.append(name)


with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp)
    subprocess.run([str(javac), "-encoding", "utf-8", "--release", "8", "-Xlint:-options", "-d", str(out), str(ROOT / "server/src/dev/kasamirror/server/platform/FastPng.java"),
                    str(ROOT / "tools/PngHarness.java")], check=True)
    for width, height, padding in ((1, 1, 0), (7, 3, 0), (333, 257, 64), (1440, 3088, 0)):
        stride = width * 4 + padding
        raw = bytearray(os.urandom(stride * height))
        for y in range(height // 2, height):                       # half noise, half flat colour: both kinds of data
            raw[y * stride:y * stride + width * 4] = bytes((10, 20, 30, 255)) * width
        (out / "raw").write_bytes(raw)
        subprocess.run([str(javac.with_name("java.exe")), "-cp", str(out), "PngHarness", str(out / "raw"), str(width), str(height), str(stride), str(out / "a.png")], check=True)
        image = QImage.fromData((out / "a.png").read_bytes(), "PNG")
        ok = not image.isNull() and (image.width(), image.height()) == (width, height)
        if ok:
            image = image.convertToFormat(QImage.Format.Format_RGB888)
            line = image.bytesPerLine()
            got = memoryview(image.constBits())
            for y in range(height):
                source = raw[y * stride:y * stride + width * 4]
                del source[3::4]
                if bytes(got[y * line:y * line + width * 3]) != bytes(source):
                    ok = False
                    break
        check(f"{width}x{height}, {padding} bytes of row padding: a PNG with exactly the same pixels", ok)

print("\nfailed:", ", ".join(failed) if failed else "none")
sys.exit(1 if failed else 0)
