# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""From H.264 packets to a picture sized for the window: decode, then scale, on two threads.

Two threads on purpose: if scaling is slow the picture skips frames, the decoder is never held back.
"""
from __future__ import annotations

import os
import queue
import threading
import time
from typing import Callable

from PySide6.QtGui import QImage, QTransform

from ...ports import Frame, YuvFrame
from . import ffdecode, hwdecode

LANCZOS_MAX_PIXELS = 1_100_000      # above this the slower Lanczos scaler would hold the picture back


def _nal_units(data: bytes):
    """(start, end) of every NAL unit of an Annex B packet (start code excluded)."""
    marks = []
    i = 0
    n = len(data)
    while True:
        j = data.find(b"\x00\x00", i)
        if j < 0:
            break
        marks.append(j + 3)
        i = j + 3
    out = []
    for k, st in enumerate(marks):
        end = marks[k + 1] - 3 if k + 1 < len(marks) else n
        while end > st and data[end - 1] == 0:
            end -= 1
        out.append((st, end))
    return out


class ParameterSetFilter:
    """The hardware decoder starts over whenever it is shown a parameter set (SPS/PPS) again, even an identical one, and that restart is where it is
    fragile. The phone repeats the same sets in front of every key frame, so the repeats are left out; a set that really differs passes through."""

    def __init__(self):
        self._seen: dict[int, bytes] = {}

    def __call__(self, data: bytes) -> bytes:
        units = _nal_units(data)
        keep = []
        changed = False
        for st, end in units:
            kind = data[st] & 0x1F
            body = data[st:end]
            if kind in (7, 8):
                if self._seen.get(kind) == body:
                    changed = True
                    continue
                self._seen[kind] = body
            keep.append(body)
        if not changed:
            return data
        return b"".join(b"\x00\x00\x00" + b for b in keep)


def _same_luma(a, b) -> bool:
    """The brightness plane of two decoded pictures (any layout) is the same, pixel for pixel."""
    import ctypes
    if (a.width, a.height) != (b.width, b.height):
        return False
    (da, la), (db, lb) = a.planes(), b.planes()
    w, h = a.width, a.height
    return all(ctypes.string_at(da[0] + y * la[0], w) == ctypes.string_at(db[0] + y * lb[0], w) for y in range(0, h, 7)) and \
        ctypes.string_at(da[0] + (h - 1) * la[0], w) == ctypes.string_at(db[0] + (h - 1) * lb[0], w)


class FramePipeline:
    def __init__(self, on_frame_ready: Callable[[], None], on_stats: Callable[[float, float], None]):
        self._on_frame_ready = on_frame_ready
        self._on_stats = on_stats
        self._stopping = threading.Event()
        self._packets: queue.Queue = queue.Queue()
        self._target = (0, 0, 0)
        self._raw = None
        self._raw_ready = threading.Condition()
        self._latest: Frame | None = None
        self._pending = False
        self._request_key: Callable[[], None] | None = None
        self._check_budget = 60                   # packets the first-picture check may wait for a picture of each decoder
        self._gpu = False                        # True: pictures go out as YUV planes (the graphics card scales them), not as scaled images
        self.unchanged = 0                       # frames that were the same picture as the one already shown (nothing was done for them)
        self._lock = threading.Lock()
        self._threads = [threading.Thread(target=self._decode_loop, name="decode", daemon=True),
                         threading.Thread(target=self._scale_loop, name="scale", daemon=True)]

    # --- public -----------------------------------------------------------------------------

    def start(self):
        for t in self._threads:
            t.start()

    def stop(self):
        self._stopping.set()

    def feed(self, arrived: float, data: bytes):
        self._packets.put((arrived, data))

    def set_target(self, width: int, height: int, rotation: int = 0):
        """Size to scale frames to before they are rotated by `rotation` degrees clockwise (device
        pixels), 0 = native. Doing both here lets the widget draw the picture 1:1 without resampling."""
        self._target = (max(0, int(width)), max(0, int(height)), rotation % 360)

    def set_gpu(self, on: bool):
        self._gpu = bool(on)

    def take_frame(self) -> Frame | None:
        with self._lock:
            self._pending = False
            return self._latest

    # --- stage 1: decode --------------------------------------------------------------------

    def _decode_loop(self):
        decoder, checker = self._open_decoders()
        hw_filter = ParameterSetFilter()
        try:
            while not self._stopping.is_set():
                try:
                    arrived, data = self._packets.get(timeout=0.2)
                except queue.Empty:
                    continue
                try:
                    feed = data
                    if decoder.hardware and hw_filter is not None:
                        feed = hw_filter(data)
                        if not feed:
                            continue
                    frames = decoder.decode(feed)
                    if checker is not None:
                        frames, decoder, checker = self._verified(frames, data, decoder, checker)
                except ffdecode.HardwareFailure as e:
                    decoder, checker = self._back_to_software(decoder, checker, str(e))
                    continue
                except OSError as e:                              # a memory access error inside the hardware decoder (ctypes reports it instead of ending the program)
                    if not decoder.hardware:
                        raise
                    decoder, checker = self._back_to_software(decoder, checker, f"memory access error in the hardware decoder: {e}")
                    continue
                except ffdecode.DecodeError:
                    continue  # a damaged packet; the next key frame repairs the picture
                for frame in frames:
                    with self._raw_ready:
                        stale, self._raw = self._raw, (arrived, frame)   # the scaler only ever wants the newest
                        self._raw_ready.notify()
                    if stale is not None:
                        stale[1].close()
        finally:
            decoder.close()
            if checker is not None:
                checker.close()

    # --- hardware decoding: tried first, checked against the software decoder, and given up at the first doubt ----------------

    def set_key_frame_request(self, request: Callable[[], None]):
        """What to call when the decoder had to be replaced and needs a fresh key frame."""
        self._request_key = request

    def _open_decoders(self):
        if hwdecode.wanted():
            try:
                decoder = ffdecode.H264Decoder(hardware=True)
                if decoder.hardware:
                    return decoder, ffdecode.H264Decoder()       # the software decoder checks the hardware one's first picture
                return decoder, None
            except ffdecode.DecodeError as e:
                hwdecode.mark_broken(str(e))
        return ffdecode.H264Decoder(), None

    def _verified(self, hw_frames, data, decoder, checker):
        """While the checker lives, both decoders get every packet; the first picture they both produce must be the same pixels."""
        sw_frames = checker.decode(data)
        if not hw_frames or not sw_frames:
            for f in sw_frames:
                f.close()                                           # only one of them has a picture yet: the check waits for the next packet
            self._check_budget -= 1
            if self._check_budget <= 0:                              # no picture to compare after all this time: not trusted
                hwdecode.mark_broken("no picture to check")
                for f in hw_frames:
                    f.close()
                decoder.close()
                return sw_frames, checker, None
            return hw_frames, decoder, checker
        same = len(hw_frames) == len(sw_frames) and all(_same_luma(a, b) for a, b in zip(hw_frames, sw_frames))
        for f in (sw_frames if same else hw_frames):
            f.close()
        if same:
            hwdecode.note("first picture checked: same pixels as the software decoder; hardware decoding stays on")
            checker.close()
            return hw_frames, decoder, None
        hwdecode.mark_broken("the first picture differs from the software decoder's")
        decoder.close()
        return sw_frames, checker, None

    def _back_to_software(self, decoder, checker, why: str):
        hwdecode.mark_broken(why)
        try:
            decoder.close()
        except OSError:
            pass                                                   # the failed decoder may not even be able to close; it is dropped
        if checker is not None:
            return checker, None                                   # already running on the same packets
        software = ffdecode.H264Decoder()
        if self._request_key is not None:
            self._request_key()                                    # the new decoder needs a picture it can start from
        return software, None

    # --- stage 2: scale and convert ---------------------------------------------------------

    def _scale_loop(self):
        shown, lag_sum, window_start = 0, 0.0, time.perf_counter()
        scaler = ffdecode.Scaler()
        last, last_target = None, None           # the picture on screen: a frame identical to it at the same size needs no work at all
        try:
            while not self._stopping.is_set():
                with self._raw_ready:
                    if self._raw is None:
                        self._raw_ready.wait(0.2)
                    taken, self._raw = self._raw, None
                if taken is None:
                    continue
                arrived, frame = taken
                target = self._target
                if last is not None and target == last_target and frame.same_picture(last):
                    self.unchanged += 1                  # still screen: no scaling, no colour conversion, no repaint
                    frame.close()
                else:
                    try:
                        self._publish(frame, scaler)
                    except Exception:
                        frame.close()
                        continue
                    if last is not None:
                        last.close()
                    last, last_target = frame, target
                shown += 1
                lag_sum += (time.perf_counter() - arrived) * 1000
                now = time.perf_counter()
                if now - window_start >= 1.0:
                    self._on_stats(shown / (now - window_start), lag_sum / shown)
                    shown, lag_sum, window_start = 0, 0.0, now
        finally:
            scaler.close()
            if last is not None:
                last.close()
            with self._raw_ready:
                leftover, self._raw = self._raw, None
            if leftover is not None:
                leftover[1].close()

    def _publish(self, frame, scaler):
        native_w, native_h = frame.width, frame.height
        if self._gpu and frame.format in ffdecode.GPU_FORMATS:
            self._publish_yuv(frame)
            return
        tw, th, rotation = self._target
        if 0 < tw < native_w and 0 < th < native_h:
            # Downscaling is where sharpness is lost: bilinear (the default) halves it, Lanczos keeps ~95%.
            method = "LANCZOS" if tw * th <= LANCZOS_MAX_PIXELS else "BICUBIC"
            width, height = tw, th
        else:
            method = "BICUBIC"                                               # same size: only the colour conversion
            width, height = native_w, native_h
        pixels, stride = scaler.rgb(frame, width, height, method)
        image = QImage(pixels, width, height, stride, QImage.Format.Format_RGB888)
        if rotation:
            image = image.transformed(QTransform().rotate(rotation))         # clockwise, like the view rotation; exact for multiples of 90
            pixels = b""                                                      # the rotated picture owns its pixels
        with self._lock:
            self._latest = Frame(image, pixels, native_w, native_h, rotation)
            if self._pending:
                return
            self._pending = True
        self._on_frame_ready()

    def _publish_yuv(self, frame):
        """No scaling and no colour conversion here: the graphics card does both. The planes stay where the decoder put them (one more reference to
        the frame keeps them alive until the picture has been drawn)."""
        keep = frame.clone()
        data, lines = keep.planes()
        w, h = frame.width, frame.height
        cw, ch = (w + 1) // 2, (h + 1) // 2
        if frame.format == ffdecode.NV12:
            yuv = YuvFrame(w, h, ((data[0], lines[0], w, h), (data[1], lines[1], cw, ch)), keep, nv12=True)
        else:
            yuv = YuvFrame(w, h, ((data[0], lines[0], w, h), (data[1], lines[1], cw, ch), (data[2], lines[2], cw, ch)), keep)
        with self._lock:
            self._latest = Frame(None, b"", w, h, 0, yuv)
            if self._pending:
                return
            self._pending = True
        self._on_frame_ready()
