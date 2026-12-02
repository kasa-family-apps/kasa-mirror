# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How busy the whole computer is (all programs together), 0.0 .. 1.0, from Windows' own processor times. Used by the Otomatik resolution to tell a computer
that is struggling from one that has room to spare."""
from __future__ import annotations

import ctypes
from ctypes import wintypes


class _FileTime(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

    @property
    def value(self) -> int:
        return (self.high << 32) | self.low


_last: tuple[int, int] | None = None


def _times() -> tuple[int, int] | None:
    """(busy, total) processor time since boot, in 100 ns units; None when Windows does not say."""
    try:
        idle, kernel, user = _FileTime(), _FileTime(), _FileTime()
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        total = kernel.value + user.value          # kernel time includes the idle time
        return total - idle.value, total
    except Exception:
        return None


def cpu_fraction() -> float | None:
    """The share of processor time in use since the last call (None for the first call and when it cannot be known)."""
    global _last
    now = _times()
    if now is None:
        return None
    prev, _last = _last, now
    if prev is None or now[1] <= prev[1]:
        return None
    return max(0.0, min(1.0, (now[0] - prev[0]) / (now[1] - prev[1])))
