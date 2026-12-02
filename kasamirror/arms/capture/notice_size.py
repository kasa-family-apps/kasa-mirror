# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How big the screenshot notice is, worked out from the part of the picture that is really visible (EKRAN-GORUNTUSU-BILDIRIMI-01). One central rule for the single view and the
multi view: the plate and its text grow and shrink with the visible picture, never need more than the picture is wide, use the short wording where the full one does not fit on one
line, and never split into more than two lines. Pure arithmetic over a font: no widget, so it is tested with any size."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QFont, QFontMetrics

MIN_POINT = 7.0                       # never smaller than this, whatever the tile
MAX_LINES = 2
MAX_HEIGHT_SHARE = 0.45               # the plate never covers more than this share of the visible picture's height


@dataclass(frozen=True)
class NoticePlan:
    text: str                         # what is written (the full wording, the short one, or the short one shortened with an ellipsis)
    point_size: float
    width: int
    height: int
    lines: int
    short: bool
    elided: bool
    margin: int                       # the free space kept between the plate and the edges of the picture
    pad_x: int
    pad_y: int
    check: int                        # the diameter of the check mark's circle
    gap: int                          # between the check mark and the text
    extra_right: int                  # room kept at the right for a symbol (the "show in folder" one), 0 when there is none


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _measure(font: QFont, text: str, room: int) -> tuple[int, int, int]:
    """(widest line, lines, line height) of `text` wrapped at word boundaries into `room` pixels."""
    fm = QFontMetrics(font)
    rect = fm.boundingRect(QRect(0, 0, max(1, room), 4000), int(Qt.TextFlag.TextWordWrap), text)
    line = max(1, fm.lineSpacing())
    return rect.width(), max(1, round(rect.height() / line)), line


def plan(picture: QSize, base: QFont, full: str, short: str, with_symbol: bool = False) -> NoticePlan:
    """The notice for a visible picture of `picture` size. `base` is the application's font."""
    pw, ph = max(1, picture.width()), max(1, picture.height())
    base_pt = base.pointSizeF() if base.pointSizeF() > 0 else 9.0
    scale = _clamp(min(pw, ph * 0.62) / 380.0, 0.78, 1.25)
    top_pt = _clamp(base_pt * 1.15 * scale, max(MIN_POINT, base_pt * 0.85), base_pt * 1.2)
    margin = int(_clamp(round(pw * 0.03), 6, 16))
    max_w = max(60, pw - 2 * margin)

    def build(text: str, pt: float, short_used: bool, elide: bool = False) -> NoticePlan | None:
        font = QFont(base)
        font.setPointSizeF(pt)
        font.setWeight(QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        check = int(_clamp(round(fm.height() * 1.35), 14, 26))
        pad_x = int(_clamp(round(fm.height() * 0.8), 8, 16))
        pad_y = int(_clamp(round(fm.height() * 0.5), 5, 12))
        gap = int(_clamp(round(fm.height() * 0.6), 6, 10))
        extra = (check + gap) if with_symbol else 0
        room = max_w - 2 * pad_x - check - gap - extra
        if room < 24:
            return None
        if elide:
            written = fm.elidedText(text, Qt.TextElideMode.ElideRight, room)
            width_text, lines, line_h = fm.horizontalAdvance(written), 1, fm.lineSpacing()
        else:
            width_text, lines, line_h = _measure(font, text, room)
            written = text
            if width_text > room:                                # a single word wider than the room: this size cannot hold it
                return None
        w = min(max_w, width_text + 2 * pad_x + check + gap + extra + 2)
        h = max(lines * line_h, check) + 2 * pad_y
        return NoticePlan(written, pt, int(w), int(h), lines, short_used, elide, margin, pad_x, pad_y, check, gap, extra)

    # 1. the full wording on ONE line, at the natural size, then a little smaller; 2. the short wording on one line, at the natural size and then smaller; 3. the short wording
    # on two lines; 4. the short wording shortened with an ellipsis at the smallest size
    sizes = [top_pt, max(MIN_POINT, top_pt * 0.92), max(MIN_POINT, top_pt * 0.84)]
    for pt, text, is_short in ((sizes[0], full, False), (sizes[1], full, False), (sizes[0], short, True), (sizes[1], short, True), (sizes[2], short, True)):
        p = build(text, pt, is_short)
        if p is not None and p.lines == 1 and p.height <= ph * MAX_HEIGHT_SHARE:
            return p
    for pt in sizes[1:]:
        p = build(short, pt, True)
        if p is not None and p.lines <= MAX_LINES and p.height <= ph * MAX_HEIGHT_SHARE:
            return p
    last = build(short, MIN_POINT, True, elide=True)
    if last is not None:
        return last
    # a picture too small for anything: the smallest plate that still shows a check mark and the first letters
    font = QFont(base)
    font.setPointSizeF(MIN_POINT)
    fm = QFontMetrics(font)
    return NoticePlan(short[:1], MIN_POINT, min(max_w, 40), fm.height() + 10, 1, True, True, margin, 6, 5, 14, 4, 0)
