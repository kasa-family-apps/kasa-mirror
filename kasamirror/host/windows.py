# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The few Windows calls the application needs."""
from __future__ import annotations

import os
import sys


def set_app_user_model_id(app_id: str):
    """Without its own id Windows groups the taskbar button under python and shows python's icon."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)


def allow_foreground_for(pid: int):
    """This process just got the click: let exactly the one process `pid` (the already running instance) take the focus. Never every process."""
    if sys.platform == "win32" and pid > 0:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(int(pid))


def set_title_bar_colors(hwnd: int, caption: "str | None", text: "str | None") -> bool:
    """Colours Windows' own title bar of one window ("#rrggbb"; None gives back Windows' own colours). Windows keeps drawing the bar and its buttons and managing the window; a
    Windows too old for this (before Windows 11) simply keeps its own colours and False is returned."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    ok = True
    try:
        set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        set_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        set_attribute.restype = ctypes.c_long
        for attribute, color in ((35, caption), (36, text)):                 # DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR
            value = wintypes.DWORD(0xFFFFFFFF if color is None else int(color[5:7] + color[3:5] + color[1:3], 16))      # (COLORREF is blue-green-red; all ones: Windows' default)
            ok = set_attribute(wintypes.HWND(hwnd), attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0 and ok
    except (AttributeError, OSError):
        return False
    return ok


def mouse_button_down() -> bool:
    """A mouse button is held at this moment (also while Windows itself runs a window drag, when the program hears nothing of the mouse)."""
    if sys.platform != "win32":
        return False
    import ctypes
    return any(ctypes.windll.user32.GetAsyncKeyState(button) & 0x8000 for button in (0x01, 0x02))      # left and right: the buttons may be swapped


def text_scale_percent() -> int:
    """Windows Settings > Accessibility > Text size (100..225). Windows does not hand this to Win32/Qt applications by
    itself (their font stays 9 pt), so the application reads it and follows it. 100 when unset or unreadable."""
    if sys.platform != "win32":
        return 100
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Accessibility") as key:
            value, _kind = winreg.QueryValueEx(key, "TextScaleFactor")
        return min(225, max(100, int(value)))
    except (OSError, ValueError):
        return 100


def downloads_folder() -> str:
    """The user's Downloads folder as Windows says it is (it may have been moved), falling back to ~/Downloads."""
    import ctypes
    from ctypes import wintypes
    from pathlib import Path
    try:
        guid = (ctypes.c_byte * 16).from_buffer_copy(__import__("uuid").UUID("374DE290-123F-4565-9164-39C4925E467B").bytes_le)
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, wintypes.HANDLE(0), ctypes.byref(out)) == 0 and out.value:
            path = out.value
            ctypes.windll.ole32.CoTaskMemFree(out)
            return path
    except Exception:
        pass
    return str(Path.home() / "Downloads")


# --- one running instance: a named mutex says "I am the first", a named event carries "bring your window forward", a tiny named memory block tells the second launch
# which process to let take the focus. All three live in the user's own session ("Local\\"): another user, or another session, can neither see nor signal them; the
# default security of the creating process (that user and the system) applies. No socket, no network. ---
_ERROR_ALREADY_EXISTS = 183
_EVENT_MODIFY_STATE = 0x0002
_FILE_MAP_READ = 0x0004
_FILE_MAP_WRITE = 0x0002
_PAGE_READWRITE = 0x04
_INVALID_HANDLE = -1


def _kernel32():
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = wintypes.HANDLE
    k.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    k.CreateEventW.restype = wintypes.HANDLE
    k.CreateEventW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
    k.OpenEventW.restype = wintypes.HANDLE
    k.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    k.SetEvent.argtypes = (wintypes.HANDLE,)
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k.CreateFileMappingW.restype = wintypes.HANDLE
    k.CreateFileMappingW.argtypes = (wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR)
    k.OpenFileMappingW.restype = wintypes.HANDLE
    k.OpenFileMappingW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    k.MapViewOfFile.restype = wintypes.LPVOID
    k.MapViewOfFile.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t)
    k.UnmapViewOfFile.argtypes = (wintypes.LPCVOID,)
    return k


def _names(name: str):
    base = "Local\\" + name
    return base, base + ".show", base + ".pid"


def _write_pid(k, mapping, pid: int):
    import ctypes
    view = k.MapViewOfFile(mapping, _FILE_MAP_WRITE, 0, 0, 4)
    if view:
        ctypes.c_uint32.from_address(view).value = pid
        k.UnmapViewOfFile(view)


def _read_pid(k, name: str) -> int:
    import ctypes
    mapping = k.OpenFileMappingW(_FILE_MAP_READ, False, name)
    if not mapping:
        return 0
    try:
        view = k.MapViewOfFile(mapping, _FILE_MAP_READ, 0, 0, 4)
        if not view:
            return 0
        pid = ctypes.c_uint32.from_address(view).value
        k.UnmapViewOfFile(view)
        return pid
    finally:
        k.CloseHandle(mapping)


def claim_instance(name: str):
    """Claims the name for this process. Returns (True, None) when another instance already owns it, otherwise (False, handles) which the caller keeps for as long as
    the program runs. Two launches at the very same moment cannot both win: the event and the memory block are created or opened by BOTH before the mutex decides, so the
    loser always finds them. If the call itself fails the answer is 'first', so that the program still starts."""
    if sys.platform != "win32":
        return False, None
    import ctypes
    k = _kernel32()
    mutex_name, event_name, pid_name = _names(name)
    event = k.CreateEventW(None, False, False, event_name)                       # auto-reset: one signal, one "come forward"
    mapping = k.CreateFileMappingW(_INVALID_HANDLE, None, _PAGE_READWRITE, 0, 4, pid_name)
    mutex = k.CreateMutexW(None, False, mutex_name)
    if not mutex:
        return False, None
    if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
        k.CloseHandle(mutex)
        for h in (event, mapping):
            if h:
                k.CloseHandle(h)
        return True, None
    if mapping:
        _write_pid(k, mapping, os.getpid())
    return False, (mutex, event, mapping)


def signal_instance(name: str) -> bool:
    """Tells the running instance to bring its window forward, and lets that one process (not every process) take the focus. True when the signal was sent."""
    if sys.platform != "win32":
        return False
    import time
    k = _kernel32()
    _, event_name, pid_name = _names(name)
    pid = 0
    for _ in range(10):                                                          # the owner may still be writing its process number: about a second at most
        pid = _read_pid(k, pid_name)
        if pid:
            break
        time.sleep(0.1)
    event = k.OpenEventW(_EVENT_MODIFY_STATE, False, event_name)
    if not event:
        return False
    allow_foreground_for(pid)
    ok = bool(k.SetEvent(event))
    k.CloseHandle(event)
    return ok


def wait_for_signal(event) -> bool:
    """Blocks (no CPU) until the event is signalled; True when it was. For a worker thread."""
    if sys.platform != "win32":
        return False
    return _kernel32().WaitForSingleObject(event, 0xFFFFFFFF) == 0
