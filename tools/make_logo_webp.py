# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Converts the engraving source (branding/KASA_Mirror_Gravur_V2.png, the approved Family v2 drawing) to kasamirror/assets/logo-retro.webp.
Lossless WebP: every pixel and the transparency come out exactly as in the PNG, only the file is smaller.
Development tool (needs Pillow); the application ships and reads only the .webp."""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "branding" / "KASA_Mirror_Gravur_V2.png"
DST = ROOT / "kasamirror" / "assets" / "logo-retro.webp"


def main():
    image = Image.open(SRC).convert("RGBA")
    image.save(DST, "WEBP", lossless=True, quality=100, method=6, exact=True)       # exact: keep colours under transparent pixels too
    back = np.asarray(Image.open(DST).convert("RGBA"))
    same = np.array_equal(back, np.asarray(image))
    print(f"{SRC.name}: {SRC.stat().st_size:,} bytes -> {DST.name}: {DST.stat().st_size:,} bytes "
          f"({DST.stat().st_size / SRC.stat().st_size:.0%}); pixels identical: {same}")
    if not same:
        raise SystemExit("WebP does not reproduce the PNG exactly")


if __name__ == "__main__":
    main()
