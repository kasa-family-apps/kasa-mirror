# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""adb's own file protocol (the "sync" service), spoken to the local adb server: the way `adb push` and `adb pull` move files, but one piece at a time so the caller keeps its own
progress, SHA-256 and cancel. Nothing is installed on the phone and nothing leaves the computer: it is the same local connection to the adb server (127.0.0.1) every adb command uses.

Why not a `cat` on the phone: a file written through `adb exec-in cat > file` (or read through `exec-out cat`) travels as a raw stream that adbd on the phone feeds to a shell process
in small pieces; measured on a Galaxy S22 Ultra, that made the phone's mirrored picture drop to half its pictures per second while a file was copied (and the copy itself was slow, about
22 MB/s). The sync service moves the same bytes in 64 KB messages straight into the file with adbd's own file code: the mirrored picture keeps its pictures per second and the copy is faster.

Protocol (adb's SYNC.TXT): after `host:transport:<serial>` and `sync:` every message is a 4-letter id and a 32-bit little-endian number.
  push: SEND <len>"path,mode"  then DATA <len>bytes (at most 64 KB each) ... then DONE <mtime>;  the phone answers OKAY or FAIL <len>"reason"
  pull: RECV <len>"path"  then the phone sends DATA <len>bytes ... and DONE, or FAIL <len>"reason"."""
from __future__ import annotations

import os
import socket
import struct
import time

CHUNK = 64 * 1024                                   # the largest DATA message the protocol allows
FILE_MODE = 0o100644


class SyncError(OSError):
    """The phone (or the adb server) said no, or the connection ended: `.reason` is what it said."""

    def __init__(self, reason: str, no_space: bool = False, lost: bool = False):
        super().__init__(reason)
        self.reason = reason
        self.no_space = no_space
        self.lost = lost                                           # the connection itself broke (not a refusal by the phone)


def _address() -> tuple[str, int]:
    return "127.0.0.1", int(os.environ.get("ANDROID_ADB_SERVER_PORT", "5037") or 5037)


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    parts, left = [], n
    while left:
        piece = sock.recv(left)
        if not piece:
            raise SyncError("connection closed", lost=True)
        parts.append(piece)
        left -= len(piece)
    return b"".join(parts)


def _smart(sock: socket.socket, payload: str) -> None:
    """One request to the adb server (4 hex digits of length, then the text); it answers OKAY or FAIL with a reason."""
    data = payload.encode("utf-8")
    sock.sendall(f"{len(data):04x}".encode("ascii") + data)
    answer = _recv_exact(sock, 4)
    if answer != b"OKAY":
        size = int(_recv_exact(sock, 4), 16) if answer == b"FAIL" else 0
        raise SyncError(_recv_exact(sock, size).decode("utf-8", "replace") if size else answer.decode("ascii", "replace"))


def open_sync(serial: str, timeout: float = 10.0) -> socket.socket:
    """A connection to the phone's sync service (raises SyncError / OSError when the server or the phone cannot be reached)."""
    sock = socket.create_connection(_address(), timeout)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)       # the 8-byte message heads must not wait for the next acknowledgement
    try:
        _smart(sock, f"host:transport:{serial}")
        _smart(sock, "sync:")
    except BaseException:
        sock.close()
        raise
    sock.settimeout(None)                                          # a big file takes as long as it takes; a cancel closes the socket under it
    return sock


def _fail_text(sock: socket.socket) -> str:
    size = struct.unpack("<I", _recv_exact(sock, 4))[0]
    return _recv_exact(sock, min(size, 4096)).decode("utf-8", "replace")


class SyncWriter:
    """write(data) ... close(): the bytes become the file `path` on the phone (made or emptied first). close() only returns when the phone has said it holds the whole file."""

    def __init__(self, serial: str, path: str, mode: int = FILE_MODE):
        self._sock = open_sync(serial)
        self._closed = False
        try:
            target = f"{path},{mode}".encode("utf-8")
            self._sock.sendall(b"SEND" + struct.pack("<I", len(target)) + target)
        except BaseException:
            self.abort()
            raise

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        try:
            for start in range(0, len(view), CHUNK):
                piece = view[start:start + CHUNK]
                self._sock.sendall(b"DATA" + struct.pack("<I", len(piece)))
                self._sock.sendall(piece)
        except SyncError:
            raise
        except OSError as exc:
            raise SyncError(str(exc), lost=True) from exc

    def close(self) -> None:
        if self._closed:
            return
        try:
            self._sock.sendall(b"DONE" + struct.pack("<I", int(time.time())))
            answer = _recv_exact(self._sock, 4)
            reason = ""
            if answer == b"FAIL":
                reason = _fail_text(self._sock)
            elif answer == b"OKAY":
                _recv_exact(self._sock, 4)
            else:
                reason = "unexpected answer"
            if reason:
                low = reason.lower()
                raise SyncError(reason, no_space="space" in low or "quota" in low)
            try:
                self._sock.sendall(b"QUIT" + struct.pack("<I", 0))
            except OSError:
                pass
        finally:
            self._closed = True
            self._sock.close()

    def abort(self) -> None:
        self._closed = True
        try:
            self._sock.close()
        except OSError:
            pass


class SyncReader:
    """read(n) returns up to n bytes of the file `path` on the phone, b"" at its end."""

    def __init__(self, serial: str, path: str):
        self._sock = open_sync(serial)
        self._buffer = bytearray()
        self._left = 0                                             # bytes of the current DATA message still to come
        self._done = False
        try:
            target = path.encode("utf-8")
            self._sock.sendall(b"RECV" + struct.pack("<I", len(target)) + target)
        except BaseException:
            self.abort()
            raise

    def _next(self) -> None:
        """Take the next message: DATA (its bytes join the buffer), DONE (the end) or FAIL."""
        head = _recv_exact(self._sock, 8)
        kind, size = head[:4], struct.unpack("<I", head[4:])[0]
        if kind == b"DATA":
            self._buffer += _recv_exact(self._sock, size)
        elif kind == b"DONE":
            self._done = True
        elif kind == b"FAIL":
            raise SyncError(_recv_exact(self._sock, min(size, 4096)).decode("utf-8", "replace"))
        else:
            raise SyncError("unexpected answer")

    def read(self, n: int) -> bytes:
        try:
            while len(self._buffer) < n and not self._done:
                self._next()
        except SyncError:
            raise
        except OSError as exc:
            raise SyncError(str(exc), lost=True) from exc
        out = bytes(self._buffer[:n])
        del self._buffer[:n]
        return out

    def close(self) -> None:
        try:
            self._sock.sendall(b"QUIT" + struct.pack("<I", 0))
        except OSError:
            pass
        self._sock.close()

    def abort(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass
