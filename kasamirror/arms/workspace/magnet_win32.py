# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What magnetic windows need to know of Windows (MANYETIK-PENCERE-FIKRI-01): all in physical pixels of the virtual screen, so several monitors and scales are one plain
coordinate system. Windows draws a window with invisible resize borders around it (about 7 px on the left, right and bottom at 100 %): two windows only look flush when their VISIBLE
frames touch, so this module gives the visible frame (DWM's extended frame bounds), the invisible borders, and moves a window to a given visible frame. Also the free area of each
monitor (without the task bar) and a window's scale. Nothing else: no state, no Qt."""
from __future__ import annotations

import ctypes
import functools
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


def client_origin(hwnd: int) -> tuple:
    """Where the inside of the window (below its title bar, within its borders) starts on the screen."""
    p = wintypes.POINT(0, 0)
    _user32().ClientToScreen(hwnd, ctypes.byref(p))
    return (p.x, p.y)


def set_window_rect(hwnd: int, rect: tuple) -> None:
    """Move and size a window (its whole rectangle), taking a change of its style into account, without activating it or changing its stacking."""
    _user32().SetWindowPos(hwnd, 0, rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1], SWP_NOZORDER | SWP_NOACTIVATE | 0x0020)          # SWP_FRAMECHANGED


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


def set_visible_rects(moves: list) -> None:
    """Move and size SEVERAL windows in one go: `moves` is [(hwnd, visible rect, borders)]. Windows applies them together (one layout pass, no window seen half-way: the joined windows of a
    group resize as one piece), and a window that is already exactly there is not touched at all. If the batch cannot be made each window is moved on its own."""
    todo = []
    for hwnd, vis, b in moves:
        w = to_window(vis, b)
        if window_rect(hwnd) != w:
            todo.append((hwnd, w))
    if not todo:
        return
    user32 = _user32()
    user32.BeginDeferWindowPos.restype = ctypes.c_void_p
    user32.DeferWindowPos.restype = ctypes.c_void_p
    user32.DeferWindowPos.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.EndDeferWindowPos.argtypes = [ctypes.c_void_p]
    handle = user32.BeginDeferWindowPos(len(todo))
    for hwnd, w in todo:
        if not handle:
            break
        handle = user32.DeferWindowPos(handle, hwnd, 0, w[0], w[1], w[2] - w[0], w[3] - w[1], SWP_NOZORDER | SWP_NOACTIVATE)
    if handle and user32.EndDeferWindowPos(handle):
        return
    for hwnd, w in todo:                                  # (no batch: one by one, as before)
        user32.SetWindowPos(hwnd, 0, w[0], w[1], w[2] - w[0], w[3] - w[1], SWP_NOZORDER | SWP_NOACTIVATE)


def to_front(hwnd: int) -> None:
    """Put a window above every other (not always-on-top) window without activating it."""
    _user32().SetWindowPos(hwnd, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def set_region(hwnd: int, rects: list) -> None:
    """Shape a window as the union of `rects` (left, top, right, bottom), counted from the window's own top left corner (physical pixels)."""
    gdi, user = ctypes.windll.gdi32, _user32()
    gdi.CreateRectRgn.restype = ctypes.c_void_p
    gdi.CombineRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    whole = gdi.CreateRectRgn(0, 0, 0, 0)
    for l, t, r, b in rects:
        part = gdi.CreateRectRgn(l, t, r, b)
        gdi.CombineRgn(ctypes.c_void_p(whole), ctypes.c_void_p(whole), ctypes.c_void_p(part), 2)           # RGN_OR
        gdi.DeleteObject(ctypes.c_void_p(part))
    user.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL]
    user.SetWindowRgn(hwnd, ctypes.c_void_p(whole), True)                    # (the system owns the region from now on)


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _Thumb(ctypes.Structure):
    _fields_ = [("flags", wintypes.DWORD), ("dest", _Rect), ("src", _Rect), ("opacity", ctypes.c_ubyte), ("visible", wintypes.BOOL), ("client_only", wintypes.BOOL)]


def thumbnail_register(dest: int, source: int):
    """Windows' own live picture of `source` inside `dest` (DWM thumbnail): the compositor scales it, with no drawing by the program, and it stays live (a phone's picture keeps moving) also
    while the source window is invisible. Gives the handle, or None."""
    handle = ctypes.c_void_p()
    if ctypes.windll.dwmapi.DwmRegisterThumbnail(dest, source, ctypes.byref(handle)) != 0:
        return None
    return handle


def thumbnail_show(handle, dest_rect: tuple, source_rect: tuple) -> None:
    p = _Thumb()
    p.flags = 0x1 | 0x2 | 0x4 | 0x8                         # destination, source, opacity, visible
    p.dest, p.src, p.opacity, p.visible = _Rect(*dest_rect), _Rect(*source_rect), 255, True
    ctypes.windll.dwmapi.DwmUpdateThumbnailProperties(handle, ctypes.byref(p))


def thumbnail_drop(handle) -> None:
    ctypes.windll.dwmapi.DwmUnregisterThumbnail(handle)


def scale_of(hwnd: int) -> float:
    try:
        return max(1.0, _user32().GetDpiForWindow(hwnd) / 96.0)
    except Exception:
        return 1.0


def window_stack(ignore: set) -> list:
    """Every window that can be seen, from the top one down: [(visible rectangle, belongs to another program)]. Only looked at, nothing is changed. Left out: hidden, minimised and cloaked
    windows, the desktop and the task bar (the free area of a monitor stands for those), click-through or tool overlays, and the windows in `ignore` (the ones being dragged)."""
    user = _user32()
    mine = ctypes.windll.kernel32.GetCurrentProcessId()
    out: list = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.LPARAM)

    def seen(hwnd, _lp):
        hwnd = int(hwnd or 0)
        if not hwnd or hwnd in ignore or not user.IsWindowVisible(hwnd) or user.IsIconic(hwnd):
            return 1
        ex = user.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if ex & (0x00000080 | 0x00000020 | 0x08000000):          # WS_EX_TOOLWINDOW, WS_EX_TRANSPARENT, WS_EX_NOACTIVATE
            return 1
        cloaked = ctypes.c_int(0)
        ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        if cloaked.value:
            return 1
        name = ctypes.create_unicode_buffer(64)
        user.GetClassNameW(hwnd, name, 64)
        if name.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return 1
        r = visible_rect(hwnd)
        if r[2] - r[0] < 80 or r[3] - r[1] < 80:
            return 1
        pid = wintypes.DWORD(0)
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append((r, pid.value != mine))
        return 1

    user.EnumWindows(enum_proc(seen), 0)
    return out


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


GW_HWNDPREV, GWL_EXSTYLE, WS_EX_TOPMOST = 3, -20, 0x00000008
SWP_NOMOVE, SWP_NOSIZE = 0x0002, 0x0001
HWND_TOP, HWND_TOPMOST = 0, -1
DWMWA_CLOAKED = 14


def _above(hwnd: int) -> int:
    """The window directly above `hwnd` in Windows' stacking order (0: it is the top one)."""
    return int(_user32().GetWindow(hwnd, GW_HWNDPREV) or 0)


def stacking(a: int, b: int) -> tuple:
    """(higher, lower): which of two windows is higher in Windows' own stacking order."""
    h = _above(a)
    for _ in range(4000):
        if not h:
            return a, b
        if h == b:
            return b, a
        h = _above(h)
    return a, b


def put_above(line: int, ref: int) -> None:
    """Stack the window `line` directly above `ref` (above it and below every window that is above `ref`), without activating it: it follows Windows' order, it is never always-on-top
    unless `ref` is."""
    ex = _user32().GetWindowLongW(ref, GWL_EXSTYLE)
    after = _above(ref)
    if after == line:
        return
    if not after:
        after = HWND_TOPMOST if ex & WS_EX_TOPMOST else HWND_TOP
    _user32().SetWindowPos(line, after, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def raise_group(active: int, others: list) -> None:
    """The windows of a magnetic group come to the front together (MANYETIK-ODAK-01): `others` are stacked one under the other directly below `active`, keeping the order they had, none of them
    activated and none made always-on-top (the stacking stays Windows' own: a window of another program that is clicked later goes above them as always)."""
    ordered = sorted(others, key=functools.cmp_to_key(lambda a, b: -1 if stacking(a, b)[0] == a else 1))
    prev = active
    for h in ordered:
        _user32().SetWindowPos(h, prev, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        prev = h


def covering(low: int, high: int, ignore: set) -> list:
    """The visible rectangles of the windows that are stacked between `low` and `high` (above `low`, below `high`): they cover part of `low` although the line sits above `high`.
    Hidden, minimised and cloaked windows and the windows in `ignore` (the lines themselves) are not counted."""
    out, h = [], _above(low)
    for _ in range(4000):
        if not h or h == high:
            break
        if h not in ignore and _user32().IsWindowVisible(h) and not _user32().IsIconic(h):
            cloaked = ctypes.c_int(0)
            ctypes.windll.dwmapi.DwmGetWindowAttribute(h, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            r = visible_rect(h)
            if not cloaked.value and r[2] > r[0] and r[3] > r[1]:
                out.append(r)
        h = _above(h)
    return out


def shift_held() -> bool:
    return bool(_user32().GetKeyState(0x10) & 0x8000)


def is_zoomed_or_iconic(hwnd: int) -> bool:
    return bool(_user32().IsZoomed(hwnd) or _user32().IsIconic(hwnd))
