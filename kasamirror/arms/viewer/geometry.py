# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where the picture sits in the widget and how a point on screen maps back to the phone. Pure
arithmetic, no widgets: everything is in device pixels so the picture can be drawn without resampling."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Placement:
    scale: float          # device pixels per phone pixel
    width: int            # size of the displayed picture (already rotated)
    height: int
    x: int                # top-left corner inside the widget
    y: int


def rotated_size(native_w: int, native_h: int, rotation: int) -> tuple[int, int]:
    return (native_h, native_w) if rotation in (90, 270) else (native_w, native_h)


def place(widget_w: float, widget_h: float, rotated_w: int, rotated_h: int, wanted: tuple[float, float] | None = None,
          scroll: tuple[float, float] | None = None) -> Placement | None:
    """Fit a rotated_w x rotated_h picture into the widget (both in device pixels), centred, in whole pixels.
    `wanted` (device pixels) is the size the picture must have: smaller than the widget it is drawn in the middle of it (the window cannot get as
    small as the picture); BIGGER than the widget it is drawn at exactly that size and the widget shows a part of it (the picture is never
    shrunk to fit). `scroll` (device pixels) is how far the visible part has moved from the picture's top-left corner; None = the top, centred
    sideways. The picture is always in the phone's own shape and never stretched."""
    if not rotated_w or not rotated_h:
        return None
    if wanted is not None and wanted[0] > 0 and wanted[1] > 0:
        scale = min(wanted[0] / rotated_w, wanted[1] / rotated_h)
    else:
        scale = min(widget_w / rotated_w, widget_h / rotated_h)
    w, h = max(1, round(rotated_w * scale)), max(1, round(rotated_h * scale))
    return Placement(scale, w, h, _axis(widget_w, w, None if scroll is None else scroll[0], centre_default=True),
                     _axis(widget_h, h, None if scroll is None else scroll[1], centre_default=False))


def scroll_range(widget_w: float, widget_h: float, p: Placement) -> tuple[int, int]:
    """How far the picture can be moved in each direction (device pixels); 0 where the picture fits the widget."""
    return max(0, p.width - int(widget_w)), max(0, p.height - int(widget_h))


def _axis(widget: float, picture: int, scroll: float | None, centre_default: bool) -> int:
    """Where the picture starts along one axis: centred when it is smaller than the widget; when it is bigger, the visible part starts
    `scroll` into it (clamped so the picture always covers the widget) - by default sideways centred and at the top."""
    if picture <= widget:
        return int((widget - picture) // 2)
    most = picture - int(widget)
    start = most / 2 if scroll is None and centre_default else (0 if scroll is None else scroll)
    return -int(min(max(start, 0), most))


def decoder_target(p: Placement, rotation: int) -> tuple[int, int]:
    """The decoder scales first and rotates afterwards, so it needs the size before rotation."""
    return (p.height, p.width) if rotation in (90, 270) else (p.width, p.height)


def to_native(x_px: float, y_px: float, p: Placement, native_w: int, native_h: int, rotation: int,
              clamp: bool = False) -> tuple[int, int] | None:
    """A point in the widget (device pixels) to phone pixels, undoing the view rotation.
    Returns None for points on the black bars unless clamp is set."""
    u, v = x_px - p.x, y_px - p.y                         # inside the displayed picture
    inside = 0 <= u < p.width and 0 <= v < p.height
    if not inside and not clamp:
        return None
    u, v = min(max(u, 0.0), p.width - 1.0), min(max(v, 0.0), p.height - 1.0)
    s = p.scale
    if rotation == 0:
        x, y = u / s, v / s
    elif rotation == 90:
        x, y = v / s, native_h - u / s
    elif rotation == 180:
        x, y = native_w - u / s, native_h - v / s
    else:
        x, y = native_w - v / s, u / s
    return int(min(max(x, 0), native_w - 1)), int(min(max(y, 0), native_h - 1))
