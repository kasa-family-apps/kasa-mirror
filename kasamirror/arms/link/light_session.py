# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A connection to one phone's helper without a picture: the helper is started in its picture-less mode, authenticated like any other, and only the control connection is used
(the keep-active signals of a phone that is not mirrored). It ends with the connection: closing it, the program ending or dying, or the phone going away end the helper on the phone
too; one that stays silent for a minute ends itself."""
from __future__ import annotations

import collections
import threading

from . import server_launcher, wire
from .control_channel import ControlChannel
from .requests import Requests
from .screen_requests import ScreenRequests


class LightSession:
    def __init__(self, serial: str):
        self.serial = serial
        self.log: collections.deque[str] = collections.deque(maxlen=100)
        self._server: server_launcher.RunningServer | None = None
        self._channel = ControlChannel()
        self._requests = Requests()
        self._screen = ScreenRequests(self._requests, None, None, send_keep_active=self._channel.keep_active)
        self._alive = False

    def open(self) -> None:
        """Start the helper without a picture and connect; raises when that is not possible."""
        self._server = server_launcher.launch_light(self.serial, self.log)
        self._channel.attach(self._server.sock)
        self._alive = True
        threading.Thread(target=self._read, args=(self._server.sock,), name=f"light-{self.serial}", daemon=True).start()

    @property
    def alive(self) -> bool:
        return self._alive

    def keep_active(self):
        """(signalled, the screen's timeout in ms or -1), None when no answer came. Blocking: from a worker thread."""
        return self._screen.keep_active() if self._alive else None

    def close(self) -> None:
        self._alive = False
        self._channel.attach(None)
        server, self._server = self._server, None
        if server is not None:
            server_launcher.shutdown(server, self.serial)
        self._requests.drop()

    def _read(self, sock) -> None:
        try:
            while self._alive:
                kind, payload = wire.read_message(sock)
                if kind == "keep_active":
                    self._requests.answer(payload[0], payload)
        except Exception:
            pass                                    # the connection ended: whoever waits is told below
        finally:
            self._alive = False
            self._requests.drop()
