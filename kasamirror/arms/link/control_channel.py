# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""PC to phone: touch, keys, text and scrolling over the authenticated connection."""
from __future__ import annotations

import socket
import threading

from . import wire


class ControlChannel:
    def __init__(self):
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()

    def attach(self, sock: socket.socket | None):
        self._sock = sock

    def _send(self, data: bytes) -> bool:
        sock = self._sock
        if sock is None:
            return False
        try:
            with self._lock:
                sock.sendall(data)
        except OSError:
            return False  # the read loop notices the broken connection
        return True

    def rotation(self, request: int, op: int, key: int, value: int, expected: int) -> bool:
        """A question about the phone's rotation settings (see rotation_requests); False when there is no connection to send it on."""
        return self._send(wire.pack_rotation(request, op, key, value, expected))

    def screenshot(self, request: int) -> bool:
        return self._send(wire.pack_screenshot(request))

    def clipboard(self, request: int, op: int, text: str) -> bool:
        return self._send(wire.pack_clipboard(request, op, text))

    def tree(self, request: int) -> bool:
        return self._send(wire.pack_tree(request))

    def apps(self, request: int) -> bool:
        return self._send(wire.pack_apps(request))

    def display_power(self, request: int, op: int) -> bool:
        return self._send(wire.pack_display(request, op))

    def screen_timeout(self, request: int, op: int, value: int, expected: int) -> bool:
        return self._send(wire.pack_timeout(request, op, value, expected))

    def keep_active(self, request: int) -> bool:
        """One "the phone is in use" signal (see awake_keeper); False when there is no connection to send it on."""
        return self._send(wire.pack_keep_active(request))

    def touch(self, action: int, x: int, y: int, frame_w: int, frame_h: int):
        """action: 0 down, 1 up, 2 move. x, y are pixels of the decoded frame."""
        self._send(wire.pack_touch(action, x, y, frame_w, frame_h))

    def key(self, action: int, keycode: int, meta: int = 0):
        """action: 0 down, 1 up. keycode is an Android KEYCODE."""
        self._send(wire.pack_key(action, keycode, meta))

    def tap(self, keycode: int, meta: int = 0):
        self.key(0, keycode, meta)
        self.key(1, keycode, meta)

    def text(self, text: str):
        self._send(wire.pack_text(text))

    def picture_size(self, longest_side: int) -> bool:
        """Another picture size without reconnecting; False when there is no connection to send it on."""
        return self._send(wire.pack_picture_size(longest_side))

    def key_frame(self):
        """Ask the phone's encoder for a key frame now (a recording starts on one)."""
        self._send(wire.pack_key_frame())

    def audio(self, capture: bool, aac: bool):
        """Ask the phone to send its sound output (capture) and, during a recording with sound, also encoded as AAC."""
        self._send(wire.pack_audio(capture, aac))

    def scroll(self, x: int, y: int, frame_w: int, frame_h: int, horizontal: float, vertical: float):
        self._send(wire.pack_scroll(x, y, frame_w, frame_h, horizontal, vertical))
