# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Several phone pictures side by side in one picture, each in its own shape: the arithmetic and the drawing, used by the screenshot and by the video of all phones.
Only the phones' own pictures are in it: nothing of the desktop or of other programs."""
from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

GAP = 16                                    # pixels between two phones (and around them)
GROUND = QColor(16, 16, 18)


def cells(sizes: list, height: int, gap: int = GAP) -> tuple:
    """(picture size, [cell of each phone]) for phones of `sizes` [(w, h)] drawn `height` pixels high, left to right. The picture's sides are even numbers (video)."""
    x, out = gap, []
    for w, h in sizes:
        wide = max(2, round(height * w / h)) if w and h else max(2, round(height * 9 / 19.5))
        out.append(QRect(x, gap, wide, height))
        x += wide + gap
    total, tall = x, height + 2 * gap
    return QSize(total + total % 2, tall + tall % 2), out


def draw(target: QImage, places: list, pictures: list) -> None:
    """Each picture into its cell, in its own shape (a phone turned meanwhile is fitted inside its cell); a phone without a picture leaves its cell dark."""
    target.fill(GROUND)
    p = QPainter(target)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    for cell, image in zip(places, pictures):
        if image is None or image.isNull():
            p.fillRect(cell, QColor(0, 0, 0))
            continue
        fitted = image.size().scaled(cell.size(), Qt.AspectRatioMode.KeepAspectRatio)
        box = QRect(cell.x() + (cell.width() - fitted.width()) // 2, cell.y() + (cell.height() - fitted.height()) // 2, fitted.width(), fitted.height())
        if image.size() != box.size():
            image = image.scaled(box.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p.drawImage(box.topLeft(), image)
    p.end()


def row(pictures: list) -> QImage:
    """One picture of all of them, at the height of the tallest (nobody loses detail)."""
    height = max(i.height() for i in pictures)
    size, places = cells([(i.width(), i.height()) for i in pictures], height)
    out = QImage(size, QImage.Format.Format_RGB32)
    draw(out, places, pictures)
    return out
