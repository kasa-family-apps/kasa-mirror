# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Recorder arm: records one phone's screen (with its sound when the phone can send it) as an MP4 file. Its control centre is RecorderArm;
the files are its suckers:

  mp4       the fragmented-MP4 writer (re-muxes the H.264 and AAC the phone already produces; nothing is encoded on the PC)
  session   turns the phone's messages into file(s) on a thread of its own: key-frame start, silent fallback, new part when the picture size changes

Recording and sound playback are independent: recording works with the live sound off, and the sound plays without recording. The folder is
chosen by the user in "Kayıt konumları" and remembered (by default the Windows Videos folder). Stopping, a lost connection and closing the program all complete the file."""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from ...host import save_places
from ...ports import Action, PhoneLinkPort, tr
from .session import RecordingSession


def _safe(name: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", name, flags=re.UNICODE).strip("_") or "phone"


class RecorderFeature(QObject):
    message = Signal(str, int)               # text for the status line and how long to show it (ms)
    indicator = Signal(str)                  # "" when idle, otherwise the text of the recording badge
    can_start = Signal(bool)                 # Kaydı başlat is usable only while no recording runs
    can_stop = Signal(bool)                  # Kaydı durdur is usable only while one runs
    finished = Signal(object)                # list of the files of a finished recording (for tests and the status line)
    saved = Signal(object)                   # the first file of a recording that ended well and was really written (never after a failed one)
    _event = Signal(str, object)             # from the recorder thread to the GUI thread

    def __init__(self, link: PhoneLinkPort, device_title: str, anchor):
        super().__init__()
        self._link = link
        self._title = _safe(device_title)
        self._anchor = anchor
        self._session: RecordingSession | None = None
        self._started = 0.0
        self._silent = False
        self._base = ""
        self._folder: Path | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._tick)
        self._event.connect(self._on_event)
        link.stopped.connect(self._on_link_stopped)

    # ---- start / stop ------------------------------------------------------------------------------------

    @property
    def recording(self) -> bool:
        return self._session is not None

    def start(self, folder: Path | None = None) -> bool:
        if self._session is not None:
            self.message.emit(tr("rec.already"), 3000)
            return False
        folder = folder or save_places.folder(save_places.VIDEOS)
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.message.emit(tr("rec.failed", error=e), 6000)
            return False
        self._folder = folder
        self._base = f"{self._title}_{datetime.now():%Y%m%d_%H%M%S}"

        def path_for(part: int) -> Path:
            return folder / (f"{self._base}.mp4" if part == 1 else f"{self._base}_p{part}.mp4")

        self._session = RecordingSession(path_for, True, lambda kind, info: self._event.emit(kind, info))
        self._link.subscribe("size", self._on_size)
        self._link.subscribe("video_packet", self._on_video)
        self._link.subscribe("audio_config", self._on_config)
        self._link.subscribe("audio_aac", self._on_audio)
        self._link.request_audio("recorder", True, True)            # sound for the file, if the phone can send it
        self._link.request_key_frame()                              # the file starts on a key frame, now (a still screen would wait for the next one)
        w, h = self._link.native_size
        if w and h:
            self._session.feed_size(w, h)
        if self._link.parameter_sets:
            self._session.feed_video(0, self._link.parameter_sets)       # parameter sets sent once at the start of the stream (no picture in it)
        self._started = time.monotonic()
        self._silent = False
        self._timer.start()
        self._tick()
        self.can_start.emit(False)
        self.can_stop.emit(True)
        return True

    def stop(self, extend: bool = True) -> None:
        session, self._session = self._session, None
        if session is None:
            return
        self._timer.stop()
        for kind, fn in (("size", self._on_size), ("video_packet", self._on_video), ("audio_config", self._on_config), ("audio_aac", self._on_audio)):
            self._link.unsubscribe(kind, fn)
        self._link.request_audio("recorder", False)
        session.stop(extend=extend)         # completes the file (the thread reports "stopped"); a lost connection does not stretch it
        self.indicator.emit("")
        self.can_start.emit(True)
        self.can_stop.emit(False)

    def close(self) -> None:
        """The program or this phone's tab is closing: complete the file now."""
        self.stop()

    def _on_link_stopped(self, _reason: str) -> None:
        if self._session is not None:
            self.message.emit(tr("rec.lost"), 6000)
            self.stop(extend=False)

    # ---- messages from the phone (reading thread: only queue) -----------------------------------------------

    def _on_size(self, payload) -> None:
        s = self._session
        if s is not None:
            s.feed_size(payload[0], payload[1])

    def _on_video(self, payload) -> None:
        s = self._session
        if s is not None:
            s.feed_video(payload[0], payload[1])

    def _on_config(self, payload) -> None:
        s = self._session
        if s is not None:
            s.feed_audio_config(payload)

    def _on_audio(self, payload) -> None:
        s = self._session
        if s is not None:
            s.feed_audio(payload[0], payload[1])

    # ---- GUI side ---------------------------------------------------------------------------------------

    def _on_event(self, kind: str, info) -> None:
        if kind == "part":
            self._silent = not info["audio"]
            if info["index"] > 1:
                self.message.emit(tr("rec.new_part", name=info["path"].name), 5000)
        elif kind == "error":
            self.message.emit(tr("rec.failed", error=info["text"]), 8000)
            self.stop()
        elif kind == "stopped":
            paths = info["paths"]
            self.finished.emit(paths)
            if paths:
                save_places.saved(save_places.VIDEOS, paths[-1])
                self.message.emit(tr("rec.saved", name=paths[0].name, count=len(paths)), 8000)
                if not info["error"] and paths[0].is_file():
                    self.saved.emit(paths[0])
            elif not info["error"]:
                self.message.emit(tr("rec.nothing"), 5000)

    def _tick(self) -> None:
        secs = int(time.monotonic() - self._started)
        stamp = f"{secs // 3600:d}:{secs // 60 % 60:02d}:{secs % 60:02d}" if secs >= 3600 else f"{secs // 60:02d}:{secs % 60:02d}"
        text = tr("rec.indicator", time=stamp)
        if self._silent:
            text += "  " + tr("rec.silent")
        self.indicator.emit(text)

    def actions(self) -> list[Action]:
        return [
            Action("rec.start", "rec.start_tip", self.start, where="both", order=24, icon="circle-dot", group="capture", separator_before=True, balloon="tip.rec_start",
                   enabled=not self.recording, enabled_signal=self.can_start),
            Action("rec.stop", "rec.stop_tip", self.stop, where="both", order=25, icon="square", group="capture", balloon="tip.rec_stop",
                   enabled=self.recording, enabled_signal=self.can_stop),
        ]


class RecorderArm:
    def attach(self, link: PhoneLinkPort, device_title: str, anchor) -> RecorderFeature:
        """Screen recording of one phone. `anchor` is the widget showing the phone (its window parents the folder dialog)."""
        return RecorderFeature(link, device_title, anchor)


__all__ = ["RecorderArm", "RecorderFeature"]
