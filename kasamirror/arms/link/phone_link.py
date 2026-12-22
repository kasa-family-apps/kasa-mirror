# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One connected phone: the link's own control centre. It only runs the sequence and wires the parts:
server_launcher (start and connect), wire (read messages), FramePipeline (picture), ControlChannel (input), Requests (questions to the helper and their answers) with
RotationRequests (the phone's rotation settings) and ScreenRequests (a full-size picture, the screen timeout, the keep-active signal)."""
from __future__ import annotations

import collections
import threading
import time

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from ...host import adb
from ...ports import Frame, tr
from . import ffdecode, server_launcher, wire
from .clipboard_requests import ClipboardRequests
from .control_channel import ControlChannel
from .pipeline import FramePipeline
from .pulse import Pulse
from .requests import Requests
from .rotation_requests import RotationRequests
from .screen_requests import ScreenRequests


class PhoneLink(QObject):
    frame_ready = Signal()
    audio_state = Signal(int, int)           # 0 stopped / 1 running / 2 unavailable, and the reason code (see wire)
    size_changed = Signal(int, int, int)     # native width, height, display rotation
    stats = Signal(float, float)             # frames per second, average lag in ms
    stopped = Signal(str)
    session_started = Signal()               # a (new) connection to the phone's helper is up: the first one, and every one after a restart (resolution, quality)
    session_ended = Signal()                 # the connection of that session ended (the helper restored what it had changed on the phone)

    def __init__(self, serial: str, *, max_size: int = 0, bit_rate: int = 16_000_000, max_fps: int = 60,
                 parent=None):
        super().__init__(parent)
        self.serial = serial
        self.rotation = 0
        self.native_size = (0, 0)
        self.server_log: collections.deque[str] = collections.deque(maxlen=100)
        self._opts = (max_size, bit_rate, max_fps)
        self._stopping = threading.Event()
        self._server: server_launcher.RunningServer | None = None
        self._channel = ControlChannel()
        self._requests = Requests()
        self._display_dark = False                          # FIZIKSEL-EKRAN-01: this program darkened the phone's physical screen
        self._rotation = RotationRequests(self._channel.rotation, requests=self._requests)
        self._screen = ScreenRequests(self._requests, self._channel.screenshot, self._channel.screen_timeout, self._channel.tree, self._channel.apps, self._channel.display_power,
                                     self._channel.keep_active)
        self._clipboard = ClipboardRequests(self._requests, self._channel.clipboard)
        self._pipeline = FramePipeline(self.frame_ready.emit, self.stats.emit)
        self._pipeline.set_key_frame_request(self.request_key_frame)
        self._target = (0, 0, 0)
        self._gpu_output = False                        # the picture is handed over as it is for the graphics card (kept for a new pipeline after a reconnect)
        self._restart = threading.Event()               # the user changed the resolution: reconnect with the new options
        self._started = False
        self._scaler = None                                 # for picture_of (made when first asked)
        self._session = None
        self._pulse: Pulse | None = None                  # hears whether the phone still answers
        self.parameter_sets: bytes | None = None        # the newest SPS/PPS-only packet (some encoders send them once, at the start of the stream)
        self._audio_requests: dict[str, tuple[bool, bool]] = {}      # who wants what: owner -> (sound capture, AAC for a recording)
        self._audio = (False, False)                    # the combined wish; sent again after a reconnect
        self._taps: dict[str, list] = {}                # kind -> callbacks run on the reading thread (the recorder, the audio player)
        self._thread =threading.Thread(target=self._run, name=f"link-{serial}", daemon=True)

    # --- life -------------------------------------------------------------------------------

    def start(self):
        self._started = True
        self._thread.start()

    def stop(self):
        self._stopping.set()
        if self._display_dark:                              # a physical screen this program darkened is given back (the helper does it too when the connection ends)
            self._channel.display_power(0, 2)
        self._pipeline.stop()
        if self._server is not None:
            server_launcher.close_socket(self._server)

    @property
    def is_running(self) -> bool:
        return not self._stopping.is_set()

    @property
    def video_session(self):
        """Opaque identity of the attached socket, invalid as soon as a restart is requested."""
        return self._session if self.is_running and not self._restart.is_set() else None

    def set_max_size(self, longest_side: int):
        """The picture the phone sends is limited to this many pixels on its longest side (0 = its own size). Before the
        connection starts this only remembers the value. On a live connection the phone's helper restarts only its capture: nothing reconnects, sound, control and a darkened
        physical screen stay as they are. While a connection is still coming up this one phone starts it again (other phones are never touched)."""
        longest_side = max(0, int(longest_side))
        if longest_side == self._opts[0]:
            return
        self._opts = (longest_side, *self._opts[1:])
        if self._started and not self._stopping.is_set():
            if self._session is not None and not self._restart.is_set() and self._channel.picture_size(longest_side):
                return
            self._restart.set()
            if self._server is not None:
                server_launcher.close_socket(self._server)

    def _run(self):
        reason = tr("err.closed")
        while True:
            try:
                self._server = server_launcher.launch(self.serial, *self._opts, log=self.server_log)
                self._channel.attach(self._server.sock)
                self._session = object()
                self.session_started.emit()
                self._pulse = Pulse(lambda: self._channel.screen_timeout(0, 0, 0, -1))      # a read; number 0 is nobody's question
                self._pipeline.start()
                if self._audio != (False, False):
                    self._channel.audio(*self._audio)
                self._read_loop(self._server.sock)
            except Exception as e:
                if not self._stopping.is_set() and not self._restart.is_set():
                    reason = str(e) or e.__class__.__name__
            self._session = None
            self._display_dark = False                      # the helper gave the light back when its connection ended
            self.session_ended.emit()
            if self._pulse is not None:
                self._pulse.stop()
            self._pipeline.stop()
            self._channel.attach(None)
            self._requests.drop()                          # whoever waits for an answer of this connection is told now
            if self._server is not None:
                server_launcher.shutdown(self._server, self.serial)
                self._server = None
            if self._restart.is_set() and not self._stopping.is_set():
                self._restart.clear()
                self._pipeline = FramePipeline(self.frame_ready.emit, self.stats.emit)       # fresh decoder for the new stream
                self._pipeline.set_key_frame_request(self.request_key_frame)
                self._pipeline.set_target(*self._target)
                self._pipeline.set_gpu(self._gpu_output)            # (without this the new stream came as processor pictures and the card's picture froze)
                continue
            break
        self._stopping.set()
        try:
            self.stopped.emit(reason)
        except RuntimeError:
            pass        # the application is already shutting down

    def _read_loop(self, sock):
        while not self._stopping.is_set() and not self._restart.is_set():
            kind, payload = wire.read_message(sock)
            if self._pulse is not None:
                self._pulse.heard()
            if kind == "size":
                w, h, rot = payload
                self.native_size = (w, h)
                self.rotation = rot
                self.size_changed.emit(w, h, rot)
            elif kind == "packet":
                self._pipeline.feed(time.perf_counter(), payload[1], payload[0])
                kind = "video_packet"
                if len(payload[1]) < 512 and (payload[1][:4] == bytes((0, 0, 0, 1)) or payload[1][:3] == bytes((0, 0, 1))) and (payload[1][payload[1].index(1) + 1] & 0x1F) == 7:
                    self.parameter_sets = payload[1]
            elif kind in ("rotation", "screenshot", "timeout", "clipboard", "tree", "apps", "display", "keep_active"):
                self._requests.answer(payload[0], payload)
            elif kind == "audio_state":
                self.audio_state.emit(*payload)
            for tap in self._taps.get(kind, ()):
                try:
                    tap(payload)
                except Exception:
                    pass        # a listener's trouble never stops the picture

    def subscribe(self, kind: str, callback) -> None:
        """Run callback(payload) for every message of `kind` ("size", "video_packet", "audio_pcm", "audio_aac", "audio_config") on the
        reading thread: callbacks must be quick and hand the work to a thread of their own."""
        self._taps.setdefault(kind, []).append(callback)

    def unsubscribe(self, kind: str, callback) -> None:
        if callback in self._taps.get(kind, []):
            self._taps[kind].remove(callback)

    def request_key_frame(self) -> None:
        self._channel.key_frame()

    def request_audio(self, owner: str, capture: bool, aac: bool = False) -> None:
        """The audio player and the recorder both need this phone's sound; each asks under its own name and the phone gets the combined wish
        (capture while anyone wants it, AAC only while a recording with sound runs)."""
        self._audio_requests[owner] = (bool(capture), bool(aac) and bool(capture))
        wishes = self._audio_requests.values()
        self._audio = (any(c for c, _a in wishes), any(a for _c, a in wishes))
        self._channel.audio(*self._audio)

    # --- picture ----------------------------------------------------------------------------

    def set_target(self, width: int, height: int, rotation: int = 0):
        self._target = (width, height, rotation)
        self._pipeline.set_target(width, height, rotation)

    def set_gpu_output(self, on: bool):
        self._gpu_output = on
        self._pipeline.set_gpu(on)

    def take_frame(self) -> Frame | None:
        return self._pipeline.take_frame()

    def picture_of(self, decoded, width: int, height: int) -> QImage:
        """A decoded picture (YuvFrame.keep) as an RGB image of this size; for the video of all phones (the interface thread only)."""
        if self._scaler is None:
            self._scaler = ffdecode.Scaler()
        pixels, stride = self._scaler.rgb(decoded, width, height, "BILINEAR")
        return QImage(pixels, width, height, stride, QImage.Format.Format_RGB888).copy()

    def video_metrics(self) -> dict:
        pipeline = self._pipeline
        metrics = pipeline.metrics()
        pulse = self._pulse
        if self.video_session is None or pipeline is not self._pipeline or pulse is None or not pulse.alive():
            metrics["live"] = False
        return metrics

    # --- input: PC to phone -----------------------------------------------------------------

    def send_touch(self, action: int, x: int, y: int, frame_w: int, frame_h: int):
        self._channel.touch(action, x, y, frame_w, frame_h)

    def send_key(self, action: int, keycode: int, meta: int = 0):
        self._channel.key(action, keycode, meta)

    def tap_key(self, keycode: int, meta: int = 0):
        self._channel.tap(keycode, meta)

    def send_text(self, text: str):
        self._channel.text(text)

    def send_scroll(self, x: int, y: int, frame_w: int, frame_h: int, horizontal: float, vertical: float):
        self._channel.scroll(x, y, frame_w, frame_h, horizontal, vertical)

    # --- the phone's rotation settings, over this connection (blocking: from a worker thread) ----

    def rotation_rows(self):
        return self._rotation.rows()

    def rotation_put(self, index: int, value: str, expected):
        return self._rotation.put(index, value, expected)

    # --- the phone's screen, over this connection (blocking: from a worker thread) -------------

    def screenshot(self):
        return self._screen.picture()

    def app_list(self):
        return self._screen.apps()

    def screen_tree(self):
        return self._screen.tree()

    def screen_timeout(self):
        return self._screen.timeout()

    def display_state(self, op: int = 0):
        """FIZIKSEL-EKRAN-01: (status, state) of the phone's physical screen after `op` (0 read, 1 darken, 2 light); None when there was no answer. Blocking: call it from a worker thread."""
        reply = self._screen.display(op)
        if reply is not None and reply[0] == 0:
            self._display_dark = reply[1] == 0
        return reply

    def keep_active(self):
        """The keep-active signal over this connection (see awake_keeper): (signalled, screen timeout in ms or -1), None when no answer came. Blocking: from a worker thread."""
        return self._screen.keep_active()

    # --- the phone's clipboard, over this connection (blocking: from a worker thread) -----------

    def clipboard_text(self):
        return self._clipboard.read()

    def clipboard_stamp(self):
        return self._clipboard.stamp()

    def set_clipboard_text(self, text: str) -> bool:
        return self._clipboard.write(text)

    # --- adb shell on this phone, for features that change phone settings -------------------

    def shell_result(self, command, timeout=10):
        """Run one adb shell command on a worker thread and return its complete output."""
        return adb.shell_output(command, self.serial, timeout)
