# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The PC side of the wire format (big endian). The phone side is video.StreamWriter and control.ControlArm.

Phone to PC:  type 1 size (u32 width, height, rotation) | type 2 packet (i64 pts, u32 length, H.264 bytes)
              type 3 audio state (u8 state, u8 reason) | 4 audio pcm (i64 pts, u32 length, 48 kHz stereo 16-bit) |
              5 audio aac (i64 pts, u32 length, one AAC frame) | 6 audio config (u32 length, AudioSpecificConfig)
              7 rotation answer (u32 request, u8 status, twice: u8 value, i64 revision; rotation.RotationArm)
              8 screenshot (u32 request, u8 status, u32 length, PNG bytes) | 9 screen timeout (u32 request, u8 status, i32 value, u8 length, serial number)
              14 keep active (u32 request, u8 status 0 signalled / 2 not possible, i32 the screen's timeout in ms, -1 not known)
PC to phone:  type 1 touch | 2 key | 3 text | 4 scroll | 5 audio (u8 capture, u8 aac) | 6 key frame | 7 rotation (u32 request, u8 op, u8 key, u8 value, i64 expected revision)
              8 screenshot (u32 request) | 9 screen timeout (u32 request, u8 op 0 read, i32 value, i32 expected: a read only) | 15 keep active (u32 request)
"""
from __future__ import annotations

import socket
import struct

from ...ports import tr

MAGIC = b"KMV2"
MSG_SIZE = 1
MSG_PACKET = 2
MSG_AUDIO_STATE = 3
MSG_AUDIO_PCM = 4
MSG_AUDIO_AAC = 5
MSG_AUDIO_CONFIG = 6
MSG_ROTATION = 7
MSG_SCREENSHOT = 8
MSG_TIMEOUT = 9
MSG_CLIPBOARD = 10
MSG_TREE = 11
TREE_LIMIT = 4 << 20
MSG_APPS = 12
MSG_KEEP_ACTIVE = 14                # phone to PC: the answer to a keep-active signal; the PC's request has number 15
MSG_DISPLAY = 13                    # the phone's physical screen: PC to phone (u32 request, u8 op: 0 read, 1 dark, 2 lit); answer (u32 request, u8 status 0 done / 1 not supported / 2 failed, u8 state 0 dark / 1 lit / 2 not known)
CLIPBOARD_LIMIT = 256 << 10             # the phone sends no longer text
PICTURE_LIMIT = 64 << 20             # no screen picture is larger; a length beyond it means the stream is not what it should be
ROTATION_NO_ROW = 254               # value codes of a rotation answer: 0..3, this, or anything else (unknown)


def read_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise EOFError(tr("err.device_closed"))
        buf += chunk
    return bytes(buf)


def read_message(sock: socket.socket):
    """One message from the phone: ("size", (width, height, rotation)), ("packet", (pts_us, h264_bytes)),
    ("audio_state", (state, reason)), ("audio_pcm", (pts_us, bytes)), ("audio_aac", (pts_us, bytes)), ("audio_config", bytes) or
    ("rotation", (request, status, ((value, revision), (value, revision)))), ("screenshot", (request, status, png)), ("timeout", (request, status, value, serial)) or ("keep_active", (request, status, timeout_ms))."""
    kind = read_exact(sock, 1)[0]
    if kind == MSG_SIZE:
        return "size", struct.unpack(">III", read_exact(sock, 12))
    if kind == MSG_PACKET:
        pts, length = struct.unpack(">qI", read_exact(sock, 12))
        return "packet", (pts, read_exact(sock, length))
    if kind == MSG_AUDIO_STATE:
        return "audio_state", struct.unpack(">BB", read_exact(sock, 2))
    if kind in (MSG_AUDIO_PCM, MSG_AUDIO_AAC):
        pts, length = struct.unpack(">qI", read_exact(sock, 12))
        return ("audio_pcm" if kind == MSG_AUDIO_PCM else "audio_aac"), (pts, read_exact(sock, min(length, 1 << 20)))
    if kind == MSG_AUDIO_CONFIG:
        (length,) = struct.unpack(">I", read_exact(sock, 4))
        return "audio_config", read_exact(sock, min(length, 1 << 16))
    if kind == MSG_ROTATION:
        request, status, *rows = struct.unpack(">IBBqBq", read_exact(sock, 23))
        return "rotation", (request, status, tuple(_row(rows[i], rows[i + 1]) for i in (0, 2)))
    if kind == MSG_SCREENSHOT:
        request, status, length = struct.unpack(">IBI", read_exact(sock, 9))
        if length > PICTURE_LIMIT:
            raise RuntimeError(f"Bilinmeyen mesaj: {kind} {length}")
        return "screenshot", (request, status, read_exact(sock, length))
    if kind == MSG_TIMEOUT:
        request, status, value, length = struct.unpack(">IBiB", read_exact(sock, 10))
        return "timeout", (request, status, value, read_exact(sock, length).decode("utf-8", "replace"))
    if kind == MSG_CLIPBOARD:
        request, status, length = struct.unpack(">IBI", read_exact(sock, 9))
        if length > CLIPBOARD_LIMIT:
            raise RuntimeError(f"Bilinmeyen mesaj: {kind} {length}")
        return "clipboard", (request, status, read_exact(sock, length).decode("utf-8", "replace"))
    if kind == MSG_DISPLAY:
        request, status, state = struct.unpack(">IBB", read_exact(sock, 6))
        return "display", (request, status, state)
    if kind == MSG_KEEP_ACTIVE:
        request, status, timeout = struct.unpack(">IBi", read_exact(sock, 9))
        return "keep_active", (request, status, timeout)
    if kind == MSG_APPS:
        request, status, length = struct.unpack(">IBI", read_exact(sock, 9))
        if length > TREE_LIMIT:
            raise RuntimeError(f"Bilinmeyen mesaj: {kind} {length}")
        return "apps", (request, status, read_exact(sock, length).decode("utf-8", "replace"))
    if kind == MSG_TREE:
        request, status, length = struct.unpack(">IBI", read_exact(sock, 9))
        if length > TREE_LIMIT:
            raise RuntimeError(f"Bilinmeyen mesaj: {kind} {length}")
        return "tree", (request, status, read_exact(sock, length).decode("utf-8", "replace"))
    raise RuntimeError(f"Bilinmeyen mesaj: {kind}")


def _row(code: int, revision: int) -> tuple[str, str]:
    """A settings row as the PC writes it down: ("0".."3", revision), ("null", "") for no row, ("?", "") for a value that is not understood."""
    if code == ROTATION_NO_ROW:
        return "null", ""
    return (str(code), str(revision)) if code <= 3 and revision >= 0 else ("?", "")


def pack_touch(action: int, x: int, y: int, frame_w: int, frame_h: int) -> bytes:
    return struct.pack(">BBiiii", 1, action, x, y, frame_w, frame_h)


def pack_key(action: int, keycode: int, meta: int) -> bytes:
    return struct.pack(">BBii", 2, action, keycode, meta)


def pack_text(text: str) -> bytes:
    data = text.encode("utf-8")
    return struct.pack(">Bi", 3, len(data)) + data


def pack_rotation(request: int, op: int, key: int, value: int, expected: int) -> bytes:
    return struct.pack(">BIBBBq", MSG_ROTATION, request, op, key, value, expected)


def pack_screenshot(request: int) -> bytes:
    return struct.pack(">BI", MSG_SCREENSHOT, request)


def pack_timeout(request: int, op: int, value: int, expected: int) -> bytes:
    return struct.pack(">BIBii", MSG_TIMEOUT, request, op, value, expected)


def pack_keep_active(request: int) -> bytes:
    return struct.pack(">BI", 15, request)


def pack_clipboard(request: int, op: int, text: str) -> bytes:
    data = text.encode("utf-8")
    return struct.pack(">BIBi", MSG_CLIPBOARD, request, op, len(data)) + data


def pack_tree(request: int) -> bytes:
    return struct.pack(">BI", MSG_TREE, request)


def pack_display(request: int, op: int) -> bytes:
    return struct.pack(">BIB", MSG_DISPLAY, request, op)


def pack_apps(request: int) -> bytes:
    return struct.pack(">BI", MSG_APPS, request)


def pack_picture_size(longest_side: int) -> bytes:
    """14: another picture size on the same connection (0 = the phone's own)."""
    return struct.pack(">Bi", 14, longest_side)


def pack_key_frame() -> bytes:
    return struct.pack(">B", 6)


def pack_audio(capture: bool, aac: bool) -> bytes:
    return struct.pack(">BBB", 5, 1 if capture else 0, 1 if aac else 0)


def pack_scroll(x: int, y: int, frame_w: int, frame_h: int, horizontal: float, vertical: float) -> bytes:
    return struct.pack(">Biiiiff", 4, x, y, frame_w, frame_h, horizontal, vertical)
