# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Proof that a test moved no real mouse and pressed no real key: low-level hooks count the INJECTED events of the whole desktop (a real device does not set the flag).
A positive control (`control()`) injects one mouse event and one key and must be counted, or the proof itself is worthless."""
import ctypes
import threading
import time
from ctypes import wintypes

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.GetModuleHandleW.restype = ctypes.c_void_p
u32.SetWindowsHookExW.restype = ctypes.c_void_p
u32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
u32.CallNextHookEx.restype = ctypes.c_ssize_t
u32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class _Hook(ctypes.Structure):
    _fields_ = [("a", wintypes.LONG), ("b", wintypes.LONG), ("c", wintypes.DWORD), ("flags", wintypes.DWORD), ("t", wintypes.DWORD), ("extra", ctypes.c_void_p)]


class KBHook(ctypes.Structure):
    _fields_ = [("vk", wintypes.DWORD), ("scan", wintypes.DWORD), ("flags", wintypes.DWORD), ("t", wintypes.DWORD), ("extra", ctypes.c_void_p)]


class InputWatch:
    def __init__(self):
        self.mouse_injected = self.key_injected = self.mouse_all = self.key_all = 0
        self._ready = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(5)

    def _run(self):
        def mouse(n, w, l):
            if n >= 0:
                self.mouse_all += 1
                if ctypes.cast(l, ctypes.POINTER(_Hook)).contents.flags & 1:
                    self.mouse_injected += 1
            return u32.CallNextHookEx(None, n, w, l)

        def key(n, w, l):
            if n >= 0:
                self.key_all += 1
                if ctypes.cast(l, ctypes.POINTER(KBHook)).contents.flags & 0x10:
                    self.key_injected += 1
            return u32.CallNextHookEx(None, n, w, l)
        self._m, self._k = HOOKPROC(mouse), HOOKPROC(key)
        mod = k32.GetModuleHandleW(None)
        u32.SetWindowsHookExW(14, self._m, mod, 0)
        u32.SetWindowsHookExW(13, self._k, mod, 0)
        self._ready.set()
        msg = wintypes.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))

    def snapshot(self):
        return (self.mouse_injected, self.key_injected)

    def control(self) -> bool:
        """Inject a mouse move of one pixel and back and one key (F24): both must be seen as injected."""
        m0, k0 = self.snapshot()
        u32.mouse_event(0x0001, 1, 0, 0, 0)                           # a relative move by one pixel and back
        u32.mouse_event(0x0001, ctypes.c_ulong(-1 & 0xFFFFFFFF).value, 0, 0, 0)
        u32.keybd_event(0x87, 0, 0, 0)
        u32.keybd_event(0x87, 0, 2, 0)
        time.sleep(0.3)
        m1, k1 = self.snapshot()
        return m1 > m0 and k1 > k0
