# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Developer tool: writes kasamirror/assets/engraved-dark.png and engraved-light.png from the master logo with the numpy reference
(tools/engrave_reference.py). Run it again only when assets/logo-retro.webp or the bevel settings change:  python tools/make_engraved.py
The pictures are lossless PNG with straight alpha; the program loads them and converts to premultiplied, which gives back exactly the
pixels the reference makes (tools/engravetest.py checks that)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PIL import Image
from PySide6.QtGui import QGuiApplication, QImage

import engrave_reference as ref

app = QGuiApplication.instance() or QGuiApplication([])
OUT = Path(__file__).resolve().parent.parent / "kasamirror" / "assets"
for dark, name in ((True, "engraved-dark.png"), (False, "engraved-light.png")):
    image = ref.engraved(dark).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    w, h = image.width(), image.height()
    arr = np.frombuffer(image.constBits(), np.uint8).reshape(h, image.bytesPerLine())[:, : w * 4].reshape(h, w, 4)   # BGRA premultiplied
    a = arr[..., 3]
    rgb = np.zeros((h, w, 3), np.uint8)
    lit = a > 0
    # premultiplied grey equals alpha for the white lip and 0 for the black shadow, so the straight colour is 255 or 0
    rgb[lit & (arr[..., 0] > 0)] = 255
    Image.fromarray(np.dstack([rgb, a]), "RGBA").save(OUT / name, optimize=True)
    print(name, w, h, (OUT / name).stat().st_size, "bytes")
