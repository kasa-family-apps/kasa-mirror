# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The local door: a Windows named pipe that only the user who runs the program can open (owner-only access list, no connection from another computer). No TCP port, no
HTTP, no library. Each connection is served on its own thread; `drop_all` cuts every connection at once (the stop switch)."""
from __future__ import annotations

import ctypes
import threading
from ctypes import wintypes

from ...host import agent_wire as wire

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
adv = ctypes.WinDLL("advapi32", use_last_error=True)
HANDLE = ctypes.c_void_p
k32.CreateNamedPipeW.restype = HANDLE
k32.CreateNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID]
k32.ConnectNamedPipe.argtypes = [HANDLE, wintypes.LPVOID]
k32.ReadFile.argtypes = [HANDLE, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
k32.WriteFile.argtypes = [HANDLE, wintypes.LPCVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
k32.CloseHandle.argtypes = [HANDLE]
k32.DisconnectNamedPipe.argtypes = [HANDLE]
k32.CancelIoEx.argtypes = [HANDLE, wintypes.LPVOID]
k32.CreateFileW.restype = HANDLE
k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, HANDLE]
INVALID = ctypes.c_void_p(-1).value
FIRST_INSTANCE, REJECT_REMOTE = 0x00080000, 0x00000008
ACCEPTORS = 4                                           # waiting instances (several clients may arrive together)
DACL = "D:P(A;;GA;;;OW)"                                # full access for the OWNER of the process and for nobody else


class _SA(ctypes.Structure):
    _fields_ = [("nLength", wintypes.DWORD), ("lpSecurityDescriptor", wintypes.LPVOID), ("bInheritHandle", wintypes.BOOL)]


def _owner_only() -> _SA:
    psd = wintypes.LPVOID()
    if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(DACL, 1, ctypes.byref(psd), None):
        raise OSError(ctypes.get_last_error(), "security descriptor")
    return _SA(ctypes.sizeof(_SA), psd, False)


class Pipe:
    def __init__(self, name: str, handle_line, closed=None):
        """`handle_line(bytes, connection) -> dict` answers one request line and `closed(connection)` is told when it ends; both run on the connection's own thread."""
        self.name, self._handle, self._closed = name, handle_line, closed
        self._stop = threading.Event()
        self._conns: set = set()
        self._lock = threading.Lock()
        self._sa = _owner_only()
        self._threads: list[threading.Thread] = []

    def start(self) -> bool:
        """False when another process already owns the pipe name (then nothing is opened)."""
        first = self._create(FIRST_INSTANCE)
        if first is None:
            return False
        for i in range(ACCEPTORS):
            t = threading.Thread(target=self._accept, args=(first if i == 0 else None,), name="agent-pipe", daemon=True)
            t.start()
            self._threads.append(t)
        return True

    def _create(self, extra: int = 0):
        h = k32.CreateNamedPipeW(self.name, 3 | extra, REJECT_REMOTE, 255, 65536, 65536, 0, ctypes.byref(self._sa))        # duplex, byte stream, wait mode
        return None if h in (None, INVALID) else h

    def _accept(self, h):
        while not self._stop.is_set():
            if h is None:
                h = self._create()
                if h is None:
                    return
            ok = k32.ConnectNamedPipe(h, None) or ctypes.get_last_error() == 535        # 535: the client was faster than we were
            if self._stop.is_set() or not ok:
                k32.CloseHandle(h)
                h = None
                continue
            with self._lock:
                self._conns.add(h)
            threading.Thread(target=self._serve, args=(h,), name="agent-conn", daemon=True).start()
            h = None

    def _read_line(self, h) -> bytes | None:
        buf = bytearray()
        chunk = ctypes.create_string_buffer(4096)
        n = wintypes.DWORD()
        while b"\n" not in buf:
            if not k32.ReadFile(h, chunk, 4096, ctypes.byref(n), None) or n.value == 0:
                return None
            buf += chunk.raw[:n.value]
            if len(buf) > wire.MAX_MESSAGE:
                return b"\0TOO_BIG"
        return bytes(buf)

    def _serve(self, h):
        try:
            while not self._stop.is_set():
                line = self._read_line(h)
                if line is None:
                    break
                data = wire.encode(self._handle(line, h))
                n = wintypes.DWORD()
                if not k32.WriteFile(h, data, len(data), ctypes.byref(n), None):
                    break
        finally:
            with self._lock:
                self._conns.discard(h)
            k32.DisconnectNamedPipe(h)
            k32.CloseHandle(h)
            if self._closed is not None and not self._stop.is_set():
                self._closed(h)

    def drop_all(self):
        """Every open connection ends now: a read that waits is cancelled, a command in progress finds its connection gone."""
        with self._lock:
            conns = list(self._conns)
        self.drop(conns)

    def drop(self, conns):
        with self._lock:
            live = [h for h in conns if h in self._conns]
        for h in live:
            k32.CancelIoEx(h, None)
            k32.DisconnectNamedPipe(h)

    def close(self):
        self._stop.set()
        self.drop_all()
        for _ in range(ACCEPTORS):                                   # wake each waiting instance
            h = k32.CreateFileW(self.name, 0xC0000000, 0, None, 3, 0, None)
            if h not in (None, INVALID):
                k32.CloseHandle(h)
