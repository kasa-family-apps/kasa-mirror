# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Sizes that follow the user's text size. The reference is the Windows default message font, 9 pt. Everything the
workspace sizes in pixels for text (icon size, button height, the picker's width) is multiplied by `ui_scale()`, so
larger Windows text (Settings > Accessibility > Text size, applied to the application font by `theme`) gives larger
controls, while the screen scale (100/125/150/200 %) is already handled by Qt and is not applied twice."""
from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget

REFERENCE_PT = 9.0


def ui_scale() -> float:
    """Application font size relative to the 9 pt Windows default (never below 1)."""
    return max(1.0, QApplication.font().pointSizeF() / REFERENCE_PT)


def px(value: int) -> int:
    return round(value * ui_scale())


def sized(widget: QWidget, factor: float) -> None:
    """Give `widget` the application font times `factor` (a heading is 1.67 times, a card title 1.25 times). Weight and colour
    stay in the style sheet; size comes from the font so it follows the text size instead of being a fixed pixel count."""
    font = QFont(QApplication.font())
    font.setPointSizeF(font.pointSizeF() * factor)
    widget.setFont(font)
