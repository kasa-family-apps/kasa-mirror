# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""From H.264 packets to a picture sized for the window: decode, then scale, on two threads.

Two threads on purpose: if scaling is slow the picture skips frames, the decoder is never held back.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from PySide6.QtGui import QImage, QTransform

from ...ports import Frame, YuvFrame
from . import ffdecode, hwdecode
from .livequeue import LiveQueue, MAX_AGE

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
        self._packets = LiveQueue()
        self._sample = (0.0, 0.0, 0.0)
        self._latest_stamp = (0, 0.0)
        self._confirmed = (-1, 0.0)
        self._late = 0.0
        self._next_confirm = 0.0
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
        self._packets.close()
        with self._raw_ready:
            self._raw_ready.notify()

    def feed(self, arrived: float, data: bytes, pts_us=None):
        self._packets.put(arrived, data, pts_us)

    def metrics(self):
        at, lag, changed = self._sample
        epoch, arrived = self._confirmed
        queue = self._packets.snapshot()
        # A timely picture stays current during encoder silence. An unconfirmed newer
        # picture, a slow hand-over or a lost stream must never validate an agent preview.
        live = (not self._stopping.is_set() and epoch == queue["resets"] and not self._pending
                and (arrived >= queue["newest"] or time.perf_counter() - arrived <= MAX_AGE))
        return dict(queue, sampled_at=at, lag_ms=lag, changed_fps=changed, live=live, last_late=self._late)

    def set_target(self, width: int, height: int, rotation: int = 0):
        """Size to scale frames to before they are rotated by `rotation` degrees clockwise (device
        pixels), 0 = native. Doing both here lets the widget draw the picture 1:1 without resampling."""
        self._target = (max(0, int(width)), max(0, int(height)), rotation % 360)

    def set_gpu(self, on: bool):
        self._gpu = bool(on)

    def take_frame(self) -> Frame | None:
        late = False
        with self._lock:
            epoch, arrived = self._latest_stamp
            if self._stopping.is_set() or epoch != self._packets.epoch:
                self._latest = None
            elif self._pending:
                late = time.perf_counter() - arrived > MAX_AGE
                self._confirmed = (-1, 0.0) if late else self._latest_stamp
            self._pending = False
            picture = self._latest
        # A late hand-over does not prove the picture current, and a still phone may send nothing more: ask it for a fresh one.
        if late and self._request_key is not None and time.perf_counter() >= self._next_confirm:
            self._next_confirm = time.perf_counter() + 2.0
            self._request_key()
        return picture

    # --- stage 1: decode --------------------------------------------------------------------

    def _decode_loop(self):
        decoder, checker = self._open_decoders()
        hw_filter = ParameterSetFilter()
        try:
            while not self._stopping.is_set():
                packet = self._packets.get()
                if packet is None:
                    if not self._stopping.is_set() and self._request_key is not None:
                        self._request_key()
                    continue
                arrived, data, epoch, restart = packet
                try:
                    if restart:
                        decoder.flush()
                        if checker is not None:
                            checker.flush()
                        hw_filter = ParameterSetFilter()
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
                    if restart:
                        self._packets.failed_restart(epoch)
                    continue  # a damaged packet; the next key frame repairs the picture
                if frames:
                    self._packets.decoded(epoch)
                for frame in frames:
                    with self._raw_ready:
                        if self._stopping.is_set() or epoch != self._packets.epoch:
                            frame.close()
                            continue
                        stale, self._raw = self._raw, (arrived, frame, epoch)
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
        shown, changed, lag_sum, window_start = 0, 0, 0.0, time.perf_counter()
        last_epoch = 0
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
                arrived, frame, epoch = taken
                now = time.perf_counter()
                if epoch != self._packets.epoch:
                    frame.close()
                    continue
                if now - arrived > MAX_AGE:
                    self._late = time.monotonic()
                if epoch != last_epoch or now - window_start > 2.5:
                    shown, changed, lag_sum, window_start = 0, 0, 0.0, now
                    if epoch != last_epoch:
                        last_target = None
                    last_epoch = epoch
                target = self._target
                if last is not None and target == last_target and frame.same_picture(last):
                    self.unchanged += 1                  # still screen: no scaling, no colour conversion, no repaint
                    with self._lock:
                        self._latest_stamp = epoch, arrived
                        if not self._pending and now - arrived <= MAX_AGE:
                            self._confirmed = self._latest_stamp
                    frame.close()
                else:
                    try:
                        if not self._publish(frame, scaler, epoch, arrived):
                            frame.close()
                            continue
                    except Exception:
                        frame.close()
                        continue
                    if last is not None:
                        last.close()
                    last, last_target = frame, target
                    changed += 1
                shown += 1
                now = time.perf_counter()
                lag_sum += (now - arrived) * 1000
                if now - window_start >= 1.0:
                    self._sample = (time.monotonic(), lag_sum / shown, changed / (now - window_start))
                    self._on_stats(shown / (now - window_start), lag_sum / shown)
                    shown, changed, lag_sum, window_start = 0, 0, 0.0, now
        finally:
            scaler.close()
            if last is not None:
                last.close()
            with self._raw_ready:
                leftover, self._raw = self._raw, None
            if leftover is not None:
                leftover[1].close()

    def _publish(self, frame, scaler, epoch, arrived):
        native_w, native_h = frame.width, frame.height
        if self._gpu and frame.format in ffdecode.GPU_FORMATS:
            return self._commit(self._yuv(frame), epoch, arrived)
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
        return self._commit(Frame(image, pixels, native_w, native_h, rotation), epoch, arrived)

    def _yuv(self, frame):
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
        return Frame(None, b"", w, h, 0, yuv)

    def _commit(self, picture, epoch, arrived):
        with self._lock:
            if self._stopping.is_set() or epoch != self._packets.epoch:
                return False
            if time.perf_counter() - arrived > MAX_AGE:
                self._late = time.monotonic()
            self._latest = picture
            self._latest_stamp = epoch, arrived
            if self._pending:
                return True
            self._pending = True
        self._on_frame_ready()
        return True
