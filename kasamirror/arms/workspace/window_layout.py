# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How big the phone's picture should be on this monitor, and where a window may stand. Pure calculations, no widgets of their own.

The aim is that the phone looks about as big on the PC as it is in the hand. That needs two facts that are never guessed:
  - the phone's own screen: Android reports the panel's pixels and its real dots per inch (dumpsys display)
  - the monitor: its physical width and height in millimetres (what the monitor tells Windows), turned into dots per inch
When either is missing or not believable, no real size is claimed: the picture gets a comfortable size (most of the screen's height)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize

MONITOR_DPI = (50.0, 400.0)         # a monitor outside this is a wrong report (a monitor that gave no size shows up as a made-up one)
PHONE_DPI = (100.0, 800.0)
DIAGONAL_IN = (1.0, 120.0)          # a diagonal the user types in (inches) must be inside this to be taken
COMFORT = 0.8                       # the comfortable size: this share of the free screen height (or width for a wide picture)
MARGIN = 24                         # free space kept between a window and the screen edges when it is placed


def monitor_dpi(screen, diag_in: float | None = None) -> float | None:
    """The monitor's real dots per inch from its physical size, or None when the report is missing or not believable.
    `diag_in` is the diagonal the user typed in (inches): it takes the place of what the monitor reports."""
    mm = screen.physicalSize()
    dpr = screen.devicePixelRatio()
    size = screen.size()
    if diag_in and diag_in >= DIAGONAL_IN[0] and size.width() > 0:
        return (size.width() ** 2 + size.height() ** 2) ** 0.5 * dpr / diag_in
    if mm.width() <= 0 or mm.height() <= 0 or size.width() <= 0:
        return None
    dx = size.width() * dpr / (mm.width() / 25.4)
    dy = size.height() * dpr / (mm.height() / 25.4)
    if not (MONITOR_DPI[0] <= dx <= MONITOR_DPI[1] and MONITOR_DPI[0] <= dy <= MONITOR_DPI[1]):
        return None
    if abs(dx - dy) / max(dx, dy) > 0.12:                    # square pixels: a different x and y means the size is made up
        return None
    return (dx + dy) / 2


def phone_inches(panels, rw: int, rh: int, diag_in: float | None = None) -> tuple[float, float] | None:
    """The phone screen's real (width, height) in inches, turned like the picture (rw x rh), or None when the phone did not say.
    With more than one built-in screen (a foldable) the one whose shape is closest to the picture's is used.
    `diag_in` is the diagonal the user typed in for this phone (inches): the picture's own shape is then given that diagonal."""
    if diag_in and diag_in >= DIAGONAL_IN[0] and rw and rh:
        k = diag_in / (rw ** 2 + rh ** 2) ** 0.5
        return rw * k, rh * k
    best = None
    for pw, ph, xd, yd in panels or ():
        if not (PHONE_DPI[0] <= xd <= PHONE_DPI[1] and PHONE_DPI[0] <= yd <= PHONE_DPI[1]) or abs(xd - yd) / max(xd, yd) > 0.15:
            continue
        w_in, h_in = pw / xd, ph / yd
        if (rw >= rh) != (w_in >= h_in):                      # the picture is turned the other way than the panel's native shape
            w_in, h_in = h_in, w_in
        miss = abs((w_in / h_in) - (rw / rh)) / (rw / rh)
        if best is None or miss < best[0]:
            best = (miss, w_in, h_in)
    if best is None or best[0] > 0.1:                         # no screen of the phone has the picture's shape: do not claim a size
        return None
    return best[1], best[2]


def picture_size(screen, free: QRect, chrome: QSize, rw: int, rh: int, panels, monitor_diag: float | None = None,
                 phone_diag: float | None = None) -> tuple[QSize, str]:
    """(size of the picture area in device-independent pixels, basis) for the FIRST picture: 100 %, the phone's real size on this monitor.
    basis is "real" (from what the phone and the monitor report), "user" (from a diagonal the user typed in) or "comfortable" (the real size
    is not known). A real size that does not fit the screen is shrunk to the largest size that does (the caller says so); it is never
    made bigger than real."""
    max_w = max(120, free.width() - chrome.width() - 2 * MARGIN)
    max_h = max(240, free.height() - chrome.height() - 2 * MARGIN)
    real = real_size(screen, rw, rh, panels, monitor_diag, phone_diag)
    if real is not None:
        size, basis = real
        w, h = size.width(), size.height()
    else:
        scale = min(max_w * COMFORT / rw, max_h * COMFORT / rh)
        w, h = rw * scale, rh * scale
        basis = "comfortable"
    shrink = min(1.0, max_w / w, max_h / h)
    return exact_size(max(w, h) * shrink, rw, rh), basis


def exact_size(long_side: float, rw: int, rh: int) -> QSize:
    """The picture area for a phone of shape rw x rh whose longer side is `long_side`: whole pixels in the phone's own shape, so the
    picture fills the area to the pixel (no black bar of a pixel or two, no stretching)."""
    if rw >= rh:
        w = max(1, round(long_side))
        return QSize(w, max(1, round(w * rh / rw)))
    h = max(1, round(long_side))
    return QSize(max(1, round(h * rw / rh)), h)


def fit_limit(free: QRect, chrome: QSize, rw: int, rh: int) -> QSize:
    """The largest picture whose window (picture + chrome) still keeps MARGIN of free space from every edge of the free screen area."""
    max_w = max(120, free.width() - chrome.width() - 2 * MARGIN)
    max_h = max(240, free.height() - chrome.height() - 2 * MARGIN)
    scale = min(max_w / rw, max_h / rh)
    return exact_size(max(rw, rh) * scale, rw, rh)


def viewport_limit(free: QRect, chrome: QSize) -> QSize:
    """The largest picture AREA (not in the phone's shape) a window can have on this screen with MARGIN left on every side. A picture bigger
    than this is shown in a window of exactly this area and moved inside it (never shrunk, never a window larger than the screen)."""
    return QSize(max(120, free.width() - chrome.width() - 2 * MARGIN), max(240, free.height() - chrome.height() - 2 * MARGIN))


def real_size(screen, rw: int, rh: int, panels, monitor_diag: float | None = None, phone_diag: float | None = None) -> tuple[QSize, str] | None:
    """(the phone's real size on this monitor in device-independent pixels in the phone's shape, basis) or None when either the phone or the
    monitor did not report believable sizes and the user typed none in. basis is "real" (both reported) or "user" (a diagonal typed in for the
    monitor or the phone is used). Never rounded up or down to look nicer: 100 % means exactly this."""
    inches = phone_inches(panels, rw, rh, phone_diag)
    dpi = monitor_dpi(screen, monitor_diag)
    if inches is None or dpi is None:
        return None
    k = dpi / screen.devicePixelRatio()
    return exact_size(max(inches[0], inches[1]) * k, rw, rh), ("user" if (monitor_diag or phone_diag) else "real")


def reference_size(screen, free: QRect, chrome: QSize, rw: int, rh: int, panels, monitor_diag: float | None = None,
                   phone_diag: float | None = None) -> tuple[QSize, str]:
    """What 100 % means: the phone's real size on this monitor ("real" / "user"), or, when that is not known, the comfortable size
    ("comfortable", COMFORT of the free height)."""
    real = real_size(screen, rw, rh, panels, monitor_diag, phone_diag)
    if real is not None:
        return real
    max_w = max(120, free.width() - chrome.width() - 2 * MARGIN)
    max_h = max(240, free.height() - chrome.height() - 2 * MARGIN)
    scale = min(max_w * COMFORT / rw, max_h * COMFORT / rh)
    return exact_size(max(rw, rh) * scale, rw, rh), "comfortable"


def clamp_into(frame: QRect, free: QRect) -> QPoint:
    """The top-left corner that puts `frame` (a window frame) wholly inside `free`, as near as it already is. A frame larger than
    `free` keeps its top-left at the free area's top-left."""
    x = min(max(frame.x(), free.x()), free.right() + 1 - frame.width())
    y = min(max(frame.y(), free.y()), free.bottom() + 1 - frame.height())
    return QPoint(max(x, free.x()), max(y, free.y()))


def centred(size: QSize, free: QRect) -> QPoint:
    return QPoint(free.x() + (free.width() - size.width()) // 2, free.y() + (free.height() - size.height()) // 2)


START = QSize(680, 950)             # the first window ever (owner's reference)
SMALLEST = QSize(430, 640)          # the device list is not made smaller than this (owner's reference width)
WIDEST_MINIMUM = 560
TITLE_ROOM = 32                     # the window's own title bar, which the sizes above do not count


def start_size(free: QRect) -> QSize:
    """The first window ever: about 680 x 950, never past the free area of its screen."""
    return QSize(min(START.width(), free.width() - 2 * MARGIN), min(START.height(), free.height() - 2 * MARGIN - TITLE_ROOM))


def list_minimum(free: QRect, menubar_width: int, height: int = 0) -> QSize:
    """The smallest window while the device list is in front: wide enough for the menu titles (very wide words only up to WIDEST_MINIMUM: the bar then offers the rest itself),
    never past a small screen."""
    return QSize(min(max(SMALLEST.width(), min(menubar_width, WIDEST_MINIMUM)), free.width() - 2 * MARGIN), min(max(SMALLEST.height(), height), free.height() - 2 * MARGIN - TITLE_ROOM))
