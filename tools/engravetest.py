# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The shipped engraved-logo pictures are exactly what the numpy reference makes (both themes, every pixel), and the program's own
engrave module needs no numpy:  python tools/engravetest.py"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PySide6.QtGui import QGuiApplication, QImage

import engrave_reference as ref
from kasamirror.arms.workspace import engrave

app = QGuiApplication.instance() or QGuiApplication([])
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def raw(img):
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, : img.width() * 4].copy()


for dark in (True, False):
    a, b = engrave.engraved(dark), ref.engraved(dark)
    same = a.size() == b.size() and np.array_equal(raw(a), raw(b))
    check(f"engraved({dark}): the shipped picture equals the numpy reference, pixel for pixel", same, f"{a.width()}x{a.height()}")
    check(f"engraved({dark}): premultiplied ARGB32, as before", a.format() == QImage.Format.Format_ARGB32_Premultiplied)
check("the engrave module imports no numpy", not any((isinstance(n, ast.Import) and any(x.name.split('.')[0] == "numpy" for x in n.names))
      or (isinstance(n, ast.ImportFrom) and (n.module or "").split('.')[0] == "numpy") for n in ast.walk(ast.parse(Path(engrave.__file__).read_text(encoding="utf-8")))))
print("\nALL OK" if not fails else f"\nFAILED: {fails}")
sys.exit(1 if fails else 0)
