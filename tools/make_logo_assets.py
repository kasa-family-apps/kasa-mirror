# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Makes the logo pictures of KASA Mirror from the official logos (the A - Universal set of the family logo folder):  python tools/make_logo_assets.py
  branding/KASA_Mirror_windows_icon.svg        the official square logo (Kare, MIR-01)         -> used from 49 px up
  branding/KASA_Mirror_windows_icon_small.svg  its compact optical size (thicker strokes, filled symbols; same identity, colours and ring) -> used up to 48 px
Writes kasamirror/assets/icon.ico (every size in ONE file: program, taskbar, window, shortcuts, Setup) and every picture of packaging/msix/assets at the size it already has
(scales and target sizes of the Store package). Also the round logo of the program itself, kasamirror/assets/logo-256.png and logo-1024.png, from branding/KASA_Mirror.svg (the official round logo, Silindir).
Nothing else is touched; the engraving (logo-retro.webp, engraved-*.png) and the website logos are not made here."""
from __future__ import annotations

import io
import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF
from PySide6.QtGui import QImage, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parent.parent
BIG = QSvgRenderer(str(ROOT / "branding" / "KASA_Mirror_windows_icon.svg"))
SMALL = QSvgRenderer(str(ROOT / "branding" / "KASA_Mirror_windows_icon_small.svg"))
COMPACT_UP_TO = 48
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def picture(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    (SMALL if size <= COMPACT_UP_TO else BIG).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return image


def png_bytes(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def write_ico(path: Path) -> None:
    frames = [(size, png_bytes(picture(size))) for size in ICO_SIZES]
    head = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    directory, data = b"", b""
    for size, png in frames:
        directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    path.write_bytes(head + directory + data)


def main() -> None:
    write_ico(ROOT / "kasamirror" / "assets" / "icon.ico")
    from PIL import Image                        # (only to read the size each Store picture already has)
    count = 0
    for target in sorted((ROOT / "packaging" / "msix" / "assets").glob("*.png")):
        with Image.open(target) as old:
            size = old.size[0]
        picture(size).save(str(target), "PNG")
        count += 1
    round_logo = QSvgRenderer(str(ROOT / "branding" / "KASA_Mirror.svg"))
    for size in (256, 1024):
        image = QImage(size, size, QImage.Format.Format_ARGB32)
        image.fill(QColor(0, 0, 0, 0))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        round_logo.render(painter, QRectF(0, 0, size, size))
        painter.end()
        image.save(str(ROOT / "kasamirror" / "assets" / f"logo-{size}.png"), "PNG")
    print(f"icon.ico: {len(ICO_SIZES)} sizes; Store pictures: {count}; program logo pictures: 2")


if __name__ == "__main__":
    main()
