# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The eight ways a file pane can show a folder (DOSYA-GORUNUM-01), the way Windows File Explorer's View menu does, and which one each pane remembers. Only the facts of the
views live here (sizes, how they flow, whether pictures are shown as thumbnails); drawing is in iconview.py and panel.py, reading pictures in thumbs.py."""
from __future__ import annotations

from dataclasses import dataclass

from ...host import device_prefs

DETAILS = "details"
_NAME = "xfer_view"


@dataclass(frozen=True)
class Mode:
    key: str
    title: str            # catalogue key of the menu entry
    icon: int             # logical pixels of the icon
    layout: str           # "table" (Details) | "grid" (icon above the name) | "flow" (icon beside the text, filling rows) | "column" (icon beside the text, filling columns) | "rows" (one wide row each)
    cell: tuple           # (width, height) of one cell in logical pixels; width 0 = the whole row
    thumbs: bool          # pictures are shown as real thumbnails (the three small ones keep the drawn type icon: a 16 px thumbnail says nothing and would cost a read per file)
    lines: int = 1        # lines of text beside the icon (tiles, content)


MODES: tuple[Mode, ...] = (
    Mode("xl", "xfer.view.xl", 256, "grid", (276, 300), True),
    Mode("lg", "xfer.view.lg", 96, "grid", (110, 130), True),
    Mode("md", "xfer.view.md", 48, "grid", (88, 88), True),
    Mode("sm", "xfer.view.sm", 16, "flow", (170, 22), False),
    Mode("list", "xfer.view.list", 16, "column", (200, 22), False),
    Mode(DETAILS, "xfer.view.details", 20, "table", (0, 0), False),
    Mode("tiles", "xfer.view.tiles", 48, "flow", (250, 56), True, 3),
    Mode("content", "xfer.view.content", 48, "rows", (0, 54), True, 3),
)
BY_KEY = {m.key: m for m in MODES}
DEFAULT = DETAILS


def mode_of(key: str) -> Mode:
    return BY_KEY.get(key, BY_KEY[DEFAULT])


def saved(slot: str) -> str:
    """The view this pane (`slot`: "left" or "right") shows: its own choice, Details until it has made one."""
    key = device_prefs.get(f"pane.{slot}", _NAME, DEFAULT)
    return key if key in BY_KEY else DEFAULT


def remember(slot: str, key: str) -> None:
    if key in BY_KEY:
        device_prefs.put(f"pane.{slot}", _NAME, key)
