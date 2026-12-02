# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Plays 48 kHz stereo 16-bit sound through Windows' own wave-out interface (winmm), so no sound library has to be shipped. A small ring of
20 ms buffers keeps the delay low (about 100-150 ms); when the PC falls behind, the oldest sound is thrown away instead of letting the
delay grow."""
from __future__ import annotations

import collections
import ctypes
import threading
import time
from ctypes import wintypes

RATE = 48000
CHANNELS = 2
BYTES_PER_FRAME = CHANNELS * 2
RING = 6                                       # buffers in the device queue (6 x 20 ms)
MAX_WAITING_BYTES = RATE * BYTES_PER_FRAME // 5           # more than 200 ms waiting: drop the oldest

WAVE_MAPPER = 0xFFFFFFFF
WHDR_DONE = 0x1
WHDR_PREPARED = 0x2
MMSYSERR_NOERROR = 0
TIME_SAMPLES = 2


class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD), ("nSamplesPerSec", wintypes.DWORD),
                ("nAvgBytesPerSec", wintypes.DWORD), ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD), ("cbSize", wintypes.WORD)]


class WAVEHDR(ctypes.Structure):
    pass


WAVEHDR._fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD), ("dwBytesRecorded", wintypes.DWORD),
                    ("dwUser", ctypes.c_size_t), ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                    ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]


class MMTIME(ctypes.Structure):
    _fields_ = [("wType", wintypes.UINT), ("sample", wintypes.DWORD), ("pad", wintypes.BYTE * 4)]


class WaveOutPlayer:
    def __init__(self):
        self._winmm = ctypes.WinDLL("winmm")
        self._handle = ctypes.c_void_p()
        self._headers: list[WAVEHDR] = []
        self._buffers: list = []
        self._waiting: collections.deque[bytes] = collections.deque()
        self._waiting_bytes = 0
        self._cond = threading.Condition()
        self._thread: threading.Thread | None = None
        self._running = False
        self.dropped_ms = 0
        self.played_frames = 0

    def start(self) -> bool:
        """Opens the default sound device. False when the PC has none (or it is busy): the picture is not affected."""
        if self._running:
            return True
        fmt = WAVEFORMATEX(1, CHANNELS, RATE, RATE * BYTES_PER_FRAME, BYTES_PER_FRAME, 16, 0)
        w = self._winmm
        w.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.UINT, ctypes.POINTER(WAVEFORMATEX), ctypes.c_size_t, ctypes.c_size_t, wintypes.DWORD]
        if w.waveOutOpen(ctypes.byref(self._handle), WAVE_MAPPER, ctypes.byref(fmt), 0, 0, 0) != MMSYSERR_NOERROR:
            return False
        for _ in range(RING):
            buf = ctypes.create_string_buffer(RATE // 50 * BYTES_PER_FRAME)
            hdr = WAVEHDR(ctypes.cast(buf, ctypes.c_void_p), len(buf), 0, 0, 0, 0, None, 0)
            w.waveOutPrepareHeader.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), wintypes.UINT]
            if w.waveOutPrepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr)) != MMSYSERR_NOERROR:
                self.stop()
                return False
            hdr.dwFlags |= WHDR_DONE                      # free
            self._buffers.append(buf)
            self._headers.append(hdr)
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="wave-out", daemon=True)
        self._thread.start()
        return True

    def feed(self, pcm: bytes) -> None:
        """Sound to play (any length). Quick: only queues it."""
        if not self._running:
            return
        with self._cond:
            self._waiting.append(pcm)
            self._waiting_bytes += len(pcm)
            while self._waiting_bytes > MAX_WAITING_BYTES and len(self._waiting) > 1:
                old = self._waiting.popleft()
                self._waiting_bytes -= len(old)
                self.dropped_ms += len(old) * 1000 // (RATE * BYTES_PER_FRAME)
            self._cond.notify()

    def _loop(self):
        w = self._winmm
        w.waveOutWrite.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), wintypes.UINT]
        carry = b""
        size = RATE // 50 * BYTES_PER_FRAME
        while self._running:
            free = next((i for i, h in enumerate(self._headers) if h.dwFlags & WHDR_DONE), None)
            if free is None:
                time.sleep(0.003)
                continue
            with self._cond:
                while len(carry) < size and self._waiting:
                    chunk = self._waiting.popleft()
                    self._waiting_bytes -= len(chunk)
                    carry += chunk
                if len(carry) < size and not self._waiting:
                    self._cond.wait(0.02)
                    if not self._waiting and len(carry) < size:
                        continue
            part, carry = carry[:size], carry[size:]
            hdr = self._headers[free]
            ctypes.memmove(self._buffers[free], part, len(part))
            hdr.dwBufferLength = len(part)
            hdr.dwFlags &= ~WHDR_DONE
            if w.waveOutWrite(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr)) != MMSYSERR_NOERROR:
                hdr.dwFlags |= WHDR_DONE
            else:
                self.played_frames += len(part) // BYTES_PER_FRAME

    def position_frames(self) -> int:
        """How many sound frames the device has really played so far (proof that it consumes the data)."""
        if not self._running:
            return 0
        t = MMTIME(TIME_SAMPLES, 0)
        self._winmm.waveOutGetPosition.argtypes = [ctypes.c_void_p, ctypes.POINTER(MMTIME), wintypes.UINT]
        if self._winmm.waveOutGetPosition(self._handle, ctypes.byref(t), ctypes.sizeof(t)) != MMSYSERR_NOERROR:
            return 0
        return t.sample

    def stop(self):
        self._running = False
        with self._cond:
            self._cond.notify_all()
        if self._thread is not None:
            self._thread.join(1.0)
            self._thread = None
        w = self._winmm
        if self._handle:
            w.waveOutReset(self._handle)
            for hdr in self._headers:
                w.waveOutUnprepareHeader(self._handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
            w.waveOutClose(self._handle)
            self._handle = ctypes.c_void_p()
        self._headers.clear()
        self._buffers.clear()
        self._waiting.clear()
        self._waiting_bytes = 0
