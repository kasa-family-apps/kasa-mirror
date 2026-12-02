# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One recording: turns the phone's messages (picture size, H.264 packets, AAC config and frames) into MP4 file(s). No Qt here: it runs on a
thread of its own so the connection's reading thread is never held up, and it can be tested on its own.

* The file starts at a key frame. If sound is wanted, the start waits (at most AUDIO_WAIT seconds) for the AAC configuration; if
  none arrives the recording is silent.
* When the picture size changes (the user chose another resolution, or the phone was turned) the file is completed and the
  next key frame starts a new part (name_p2.mp4 ...), because one MP4 holds one picture size.
* Whatever happens (stop, lost connection, program closing) `stop()` completes the file: fragments written so far are already playable."""
from __future__ import annotations

import queue
import threading
import time
from pathlib import Path
from typing import Callable

from .mp4 import Mp4Writer, split_annex_b, to_avcc

AUDIO_WAIT = 2.5                                   # seconds to wait for the AAC configuration before recording without sound
NAL_SLICE, NAL_IDR, NAL_SPS, NAL_PPS = 1, 5, 7, 8


class RecordingSession:
    def __init__(self, path_for_part: Callable[[int], Path], want_audio: bool, on_event: Callable[[str, dict], None]):
        self._path_for_part = path_for_part
        self._want_audio = want_audio
        self._on_event = on_event
        self._queue: queue.Queue = queue.Queue()
        self._writer: Mp4Writer | None = None
        self._part = 0
        self._size = (0, 0)
        self._writer_size = (0, 0)
        self._sps = self._pps = b""
        self._aac_config: bytes | None = None
        self._hold: list[tuple] = []                  # frames that wait until the file can be opened
        self._hold_since: float | None = None
        self._audio_given_up = False
        self._paths: list[Path] = []
        self._frames = self._audio_frames = 0
        self._clock: tuple[int, float] | None = None     # the newest time stamp seen (phone clock, us) and when it arrived here: the stop moment is placed on the phone's clock from it
        self._end_pts: int | None = None
        self._error = False
        self._thread = threading.Thread(target=self._work, name="recorder", daemon=True)
        self._thread.start()

    # ---- fed from the connection's reading thread (quick: only queues) -------------------------------------

    def feed_size(self, width: int, height: int):
        self._queue.put(("size", width, height))

    def feed_video(self, pts_us: int, data: bytes):
        self._queue.put(("video", pts_us, data))

    def feed_audio_config(self, config: bytes):
        self._queue.put(("config", config))

    def feed_audio(self, pts_us: int, frame: bytes):
        self._queue.put(("audio", pts_us, frame))

    def stop(self, wait: float = 5.0, extend: bool = True):
        """Complete the file. `extend`: the recording lasted until now (the user stopped it or the program closes), so a screen that stayed still is as long as the recording. False when
        the connection was lost: nothing is known about the time after the last packet."""
        self._queue.put(("stop", time.monotonic() if extend else None))
        self._thread.join(wait)

    @property
    def paths(self) -> list[Path]:
        return list(self._paths)

    # ---- the worker --------------------------------------------------------------------------------------

    def _note_clock(self, pts_us: int):
        if self._clock is None or pts_us >= self._clock[0]:
            self._clock = (pts_us, time.monotonic())

    def _work(self):
        try:
            while True:
                try:
                    item = self._queue.get(timeout=0.3)
                except queue.Empty:
                    self._maybe_give_up_audio(time.monotonic())
                    continue
                kind = item[0]
                if kind == "stop":
                    if item[1] is not None and self._clock is not None:
                        self._end_pts = self._clock[0] + max(0, int((item[1] - self._clock[1]) * 1_000_000))
                    break
                if kind == "size":
                    self._on_size(item[1], item[2])
                elif kind == "config":
                    self._aac_config = item[1]
                    self._try_open()
                elif kind == "video":
                    if item[1] > 0:
                        self._note_clock(item[1])
                    self._on_video(item[1], item[2], time.monotonic())
                elif kind == "audio":
                    self._note_clock(item[1])
                    self._on_audio(item[1], item[2])
        except OSError as e:
            self._error = True
            self._on_event("error", {"text": str(e)})
        finally:
            self._close_writer()
            self._on_event("stopped", {"paths": list(self._paths), "frames": self._frames, "audio_frames": self._audio_frames,
                                       "error": self._error})

    def _on_size(self, width: int, height: int):
        if (width, height) != self._size:
            self._size = (width, height)
            if self._writer is not None and (width, height) != self._writer_size:
                self._close_writer()                   # the next key frame (with the new parameter sets) opens the next part

    def _on_video(self, pts_us: int, data: bytes, now: float):
        key = False
        slices = []
        for nal in split_annex_b(data):
            if not nal:
                continue
            kind = nal[0] & 0x1F
            if kind == NAL_SPS:
                self._sps = nal
            elif kind == NAL_PPS:
                self._pps = nal
            elif kind in (NAL_SLICE, NAL_IDR):
                slices.append(nal)
                key = key or kind == NAL_IDR
        if not slices:
            return                                      # parameter sets only
        sample = (pts_us, to_avcc(slices), key)
        if self._writer is not None:
            self._writer.add_video(*sample)
            self._frames += 1
            return
        if not self._hold and not key:
            return                                      # wait for a key frame
        if not self._hold:
            self._hold_since = now
        self._hold.append(("video",) + sample)
        self._try_open()
        self._maybe_give_up_audio(now)

    def _on_audio(self, pts_us: int, frame: bytes):
        if self._writer is not None:
            self._writer.add_audio(pts_us, frame)
            self._audio_frames += 1
        elif self._hold:
            self._hold.append(("audio", pts_us, frame))

    def _maybe_give_up_audio(self, now: float):
        if self._writer is None and self._hold and self._hold_since is not None and self._want_audio \
                and self._aac_config is None and now - self._hold_since > AUDIO_WAIT:
            self._audio_given_up = True
            self._try_open()

    def _try_open(self):
        if self._writer is not None or not self._hold or not self._sps or not self._pps or self._size[0] <= 0:
            return
        if self._want_audio and self._aac_config is None and not self._audio_given_up:
            return                                      # still waiting for the sound's configuration
        self._part += 1
        path = self._path_for_part(self._part)
        self._writer = Mp4Writer(path, self._size[0], self._size[1], self._sps, self._pps,
                                 self._aac_config if self._want_audio and not self._audio_given_up else None)
        self._writer_size = self._size
        self._paths.append(path)
        self._on_event("part", {"path": path, "index": self._part, "audio": self._writer._has_audio})
        held, self._hold = self._hold, []
        for entry in held:
            if entry[0] == "video":
                self._writer.add_video(entry[1], entry[2], entry[3])
                self._frames += 1
            else:
                self._writer.add_audio(entry[1], entry[2])
                self._audio_frames += 1

    def _close_writer(self):
        if self._writer is not None:
            try:
                self._writer.close(self._end_pts)
            finally:
                self._writer = None
        self._hold = []
        self._hold_since = None
