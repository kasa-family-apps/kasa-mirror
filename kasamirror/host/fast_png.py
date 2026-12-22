# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A PNG written quickly: every pixel kept (lossless, the picture's own size), compressed lightly and without the row filtering that makes Qt's own writer take seconds on a
big picture (a row of several phones at their real resolution). The file is larger in exchange."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

from PySide6.QtGui import QImage

LEVEL = 3


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind)))


def encode(image: QImage) -> bytes:
    alpha = image.hasAlphaChannel()
    pixels = image.convertToFormat(QImage.Format.Format_RGBA8888 if alpha else QImage.Format.Format_RGB888)
    width, height, stride = pixels.width(), pixels.height(), pixels.bytesPerLine()
    row = width * (4 if alpha else 3)
    view = memoryview(pixels.constBits())
    pack = zlib.compressobj(LEVEL)
    body = [pack.compress(b"\0" + bytes(view[y * stride:y * stride + row])) for y in range(height)]        # (0: this row is not filtered)
    body.append(pack.flush())
    head = struct.pack(">IIBBBBB", width, height, 8, 6 if alpha else 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", head) + _chunk(b"IDAT", b"".join(body)) + _chunk(b"IEND", b"")


def write(path: Path, image: QImage) -> bool:
    """True when the whole file was written; nothing half-written stays."""
    if image.isNull():
        return False
    data = encode(image)
    try:
        if path.write_bytes(data) == len(data):
            return True
    except OSError:
        pass
    path.unlink(missing_ok=True)
    return False
