# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What magnetic windows need to know of Windows (MANYETIK-PENCERE-FIKRI-01): all in physical pixels of the virtual screen, so several monitors and scales are one plain
coordinate system. Windows draws a window with invisible resize borders around it (about 7 px on the left, right and bottom at 100 %): two windows only look flush when their VISIBLE
frames touch, so this module gives the visible frame (DWM's extended frame bounds), the invisible borders, and moves a window to a given visible frame. Also the free area of each
monitor (without the task bar) and a window's scale. Nothing else: no state, no Qt."""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

WIN = sys.platform == "win32"
DWMWA_EXTENDED_FRAME_BOUNDS = 9
SWP_NOZORDER, SWP_NOACTIVATE = 0x0004, 0x0010
MONITOR_DEFAULTTONEAREST = 2
SW_MAXIMIZE_STATE = 3


def _user32():
    return ctypes.windll.user32


def window_rect(hwnd: int) -> tuple:
    r = wintypes.RECT()
    _user32().GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def visible_rect(hwnd: int) -> tuple:
    r = wintypes.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        return window_rect(hwnd)
    return (r.left, r.top, r.right, r.bottom)


def borders(hwnd: int) -> tuple:
    """(left, top, right, bottom): how far the window rectangle reaches beyond the visible frame (the invisible resize borders)."""
    w, v = window_rect(hwnd), visible_rect(hwnd)
    return (v[0] - w[0], v[1] - w[1], w[2] - v[2], w[3] - v[3])


def to_visible(rect: tuple, b: tuple) -> tuple:
    return (rect[0] + b[0], rect[1] + b[1], rect[2] - b[2], rect[3] - b[3])


def to_window(rect: tuple, b: tuple) -> tuple:
    return (rect[0] - b[0], rect[1] - b[1], rect[2] + b[2], rect[3] + b[3])


def set_visible_rect(hwnd: int, vis: tuple, b: tuple | None = None) -> None:
    """Move and size a window (without activating it, without changing its stacking) so that its VISIBLE frame is `vis`."""
    w = to_window(vis, b if b is not None else borders(hwnd))
    _user32().SetWindowPos(hwnd, 0, w[0], w[1], w[2] - w[0], w[3] - w[1], SWP_NOZORDER | SWP_NOACTIVATE)


def scale_of(hwnd: int) -> float:
    try:
        return max(1.0, _user32().GetDpiForWindow(hwnd) / 96.0)
    except Exception:
        return 1.0


def work_areas() -> list:
    """The free area (without the task bar) of every monitor, physical pixels."""
    out = []
    MONITORENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    def cb(hmon, _hdc, _rect, _lp):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        if _user32().GetMonitorInfoW(hmon, ctypes.byref(mi)):
            out.append((mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom))
        return 1

    _user32().EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
    return out


def shift_held() -> bool:
    return bool(_user32().GetKeyState(0x10) & 0x8000)


def is_zoomed_or_iconic(hwnd: int) -> bool:
    return bool(_user32().IsZoomed(hwnd) or _user32().IsIconic(hwnd))
