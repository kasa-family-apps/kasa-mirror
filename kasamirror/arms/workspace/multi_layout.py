# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where the phones go in the multi view (COKLU-EKRAN-GORUNUMU-01): the rule that turns "n phones in this much room" into cells. Pure arithmetic, no
widgets, so it can be checked on its own with any number of phones.

THE RULE: as square a grid as the number allows (columns = the next whole number at or above the square root of n, rows as many as that takes):
  1 -> 1x1    2 -> 2x1 (side by side)    3 -> 2x2 (one cell empty: the last row shares its width)    4 -> 2x2    5 -> 3x2    6 -> 3x2    7..9 -> 3x3 ...
The grid is turned (columns and rows swapped) when that gives the pictures clearly more room: portrait phones stand side by side even in a narrow tall window. Cells of one row share the row's width equally,
so a short last row has bigger cells instead of a hole. A phone's picture is never stretched: the cell only gives the room, the picture inside it keeps
its own shape (the canvas draws it centred in the cell)."""
from __future__ import annotations

import math

from PySide6.QtCore import QRect

PORTRAIT = 0.46             # width / height of a typical phone picture; used until the real shapes are known
GAP = 6                     # between cells, in pixels
MIN_CELL_W = 280            # a cell is never narrower than the nine toolbar buttons need


def picture_area(columns: int, rows: int, count: int, width: int, height: int, aspect: float) -> float:
    """How much picture the shape gives in total: every phone's picture (width / height = aspect) fits its cell without being stretched."""
    total = 0.0
    placed = 0
    cell_h = (height - GAP * (rows - 1)) / rows
    for _ in range(rows):
        in_row = min(columns, count - placed)
        if in_row <= 0:
            break
        cell_w = (width - GAP * (in_row - 1)) / in_row
        w = min(cell_w, cell_h * aspect)
        total += in_row * w * (w / aspect)
        placed += in_row
    return total


def grid_shape(count: int, width: int, height: int, aspect: float = PORTRAIT) -> tuple[int, int]:
    """(columns, rows) for `count` phones in a room of `width` x `height`: the squarest grid (see the table above), turned the way that gives the phones'
    pictures the most room (portrait phones stand side by side even in a narrow tall window, never one above the other with a small picture each)."""
    if count <= 1:
        return 1, 1
    if count == 2:
        return 2, 1                          # two phones are ALWAYS side by side (the owner's rule), whatever the room
    columns = math.ceil(math.sqrt(count))
    rows = math.ceil(count / columns)
    best = (columns, rows)
    if columns != rows:
        other = (rows, columns)
        if picture_area(*other, count, width, height, aspect) > picture_area(columns, rows, count, width, height, aspect) * 1.02:
            best = other
    return best


def arrange(count: int, width: int, height: int, gap: int = GAP, aspect: float = PORTRAIT) -> list[QRect]:
    """One rectangle per phone, in reading order (left to right, top to bottom), filling the room. The rows share the height equally, the cells of a row
    share the row's width equally."""
    if count <= 0 or width <= 0 or height <= 0:
        return []
    columns, rows = grid_shape(count, width, height, aspect)
    cell_h = (height - gap * (rows - 1)) / rows
    rects: list[QRect] = []
    placed = 0
    for r in range(rows):
        in_row = min(columns, count - placed)
        cell_w = (width - gap * (in_row - 1)) / in_row
        top = round(r * (cell_h + gap))
        bottom = round(r * (cell_h + gap) + cell_h)
        for c in range(in_row):
            left = round(c * (cell_w + gap))
            right = round(c * (cell_w + gap) + cell_w)
            rects.append(QRect(left, top, max(1, right - left), max(1, bottom - top)))
        placed += in_row
    return rects


def wanted_size(count: int, basis_w: int, basis_h: int, free_w: int, free_h: int, aspect: float = PORTRAIT) -> tuple[int, int]:
    """The window size the multi view wants for `count` phones when ONE phone has a window of `basis_w` x `basis_h` (chrome included): the cells are about that
    big, side by side as the grid says, so nothing is wasted above or below the pictures. Never bigger than the screen allows; when it is, every cell
    shrinks by the same factor (the pictures keep their shape)."""
    columns, rows = grid_shape(count, free_w, free_h, aspect)
    want_w = columns * basis_w + (columns - 1) * GAP + 4
    want_h = rows * basis_h + (rows - 1) * GAP + 4
    k = min(1.0, free_w * 0.96 / want_w, free_h * 0.96 / want_h)
    w = max(round(want_w * k), columns * MIN_CELL_W + (columns - 1) * GAP + 4)         # a cell is never narrower than its toolbar needs
    return min(w, round(free_w * 0.96)), round(want_h * k)


def merge_order(saved: list[str], present: list[str]) -> list[str]:
    """The saved order of the phones the user arranged, kept for the ones that are here, and every other phone after them in the order they came."""
    seen = set()
    out = []
    for key in saved:
        if key in present and key not in seen:
            out.append(key)
            seen.add(key)
    for key in present:
        if key not in seen:
            out.append(key)
            seen.add(key)
    return out
