# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""An MP4 (H.264) file from raw pictures, written by Windows' own encoder (Media Foundation Sink Writer). Used where the program has to make a video itself (the recording of all phones
in one picture); a single phone's recording is not encoded here (the phone's own video is re-wrapped, recorder/mp4.py). Nothing is added to the program: the encoder is part of Windows.

One thread owns a writer from start to end: `VideoWriter(path, width, height, fps)`, `write(bgra, seconds)` for every picture (top-down BGRA, width x height), `close()`."""
from __future__ import annotations

import ctypes
import uuid
from ctypes import POINTER, byref, c_int64, c_uint32, c_uint64, c_void_p, c_wchar_p

MF_VERSION = 0x00020070


class VideoError(OSError):
    pass


class _GUID(ctypes.Structure):
    _fields_ = [("raw", ctypes.c_ubyte * 16)]


def _guid(text: str) -> _GUID:
    return _GUID((ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le))


MT_MAJOR = _guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f")
MT_SUBTYPE = _guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
MT_BITRATE = _guid("20332624-fb0d-4d9e-bd0d-cbf6786c102e")
MT_INTERLACE = _guid("e2724bb8-e676-4806-b4b2-a8d6efb44ccd")
MT_FRAME_SIZE = _guid("1652c33d-d6b2-4012-b834-72030849a37d")
MT_FRAME_RATE = _guid("c459a2e8-3d2c-4e44-b132-fee5156c7bb0")
MT_PIXEL_ASPECT = _guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6")
MT_STRIDE = _guid("644b4e48-1e02-4516-b0eb-c01ca9d49ac6")
VIDEO = _guid("73646976-0000-0010-8000-00aa00389b71")
H264 = _guid("34363248-0000-0010-8000-00aa00389b71")
RGB32 = _guid("00000016-0000-0010-8000-00aa00389b71")


def _ok(hr: int, what: str) -> None:
    if hr < 0:
        raise VideoError(f"{what}: 0x{hr & 0xFFFFFFFF:08X}")


def _call(obj: c_void_p, index: int, what: str, types: tuple = (), *args) -> None:
    """Method number `index` of a COM object."""
    table = ctypes.cast(ctypes.cast(obj, POINTER(c_void_p))[0], POINTER(c_void_p))
    method = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *types)(table[index])
    _ok(method(obj, *args), what)


def _release(obj: c_void_p) -> None:
    if obj:
        table = ctypes.cast(ctypes.cast(obj, POINTER(c_void_p))[0], POINTER(c_void_p))
        ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(table[2])(obj)


class VideoWriter:
    def __init__(self, path, width: int, height: int, fps: int, bit_rate: int = 0):
        if width % 2 or height % 2:
            raise VideoError("the picture size must be even")
        self.width, self.height, self.fps = width, height, fps
        self._writer = c_void_p()
        self._stream = c_uint32()
        self._plat = ctypes.OleDLL("mfplat")
        self._ole = ctypes.windll.ole32
        self._com = self._ole.CoInitializeEx(None, 0) in (0, 1)              # (this thread's own: the writer lives and dies on it)
        _ok(self._plat.MFStartup(MF_VERSION, 0), "Media Foundation")
        try:
            rw = ctypes.OleDLL("mfreadwrite")
            _ok(rw.MFCreateSinkWriterFromURL(c_wchar_p(str(path)), None, None, byref(self._writer)), "create the file")
            out = self._type(H264)
            _call(out, 21, "bit rate", (POINTER(_GUID), c_uint32), byref(MT_BITRATE), bit_rate or min(20_000_000, max(2_000_000, width * height * fps // 8)))
            _call(self._writer, 3, "video stream", (c_void_p, POINTER(c_uint32)), out, byref(self._stream))
            _release(out)
            raw = self._type(RGB32)
            _call(raw, 21, "stride", (POINTER(_GUID), c_uint32), byref(MT_STRIDE), width * 4)          # positive: the first line is the top one
            _call(self._writer, 4, "picture format", (c_uint32, c_void_p, c_void_p), self._stream, raw, None)
            _release(raw)
            _call(self._writer, 5, "begin")
        except Exception:
            self._shut()
            raise

    def _type(self, subtype: _GUID) -> c_void_p:
        t = c_void_p()
        _ok(self._plat.MFCreateMediaType(byref(t)), "media type")
        for key, value in ((MT_MAJOR, VIDEO), (MT_SUBTYPE, subtype)):
            _call(t, 24, "type", (POINTER(_GUID), POINTER(_GUID)), byref(key), byref(value))
        _call(t, 21, "progressive", (POINTER(_GUID), c_uint32), byref(MT_INTERLACE), 2)
        for key, high, low in ((MT_FRAME_SIZE, self.width, self.height), (MT_FRAME_RATE, self.fps, 1), (MT_PIXEL_ASPECT, 1, 1)):
            _call(t, 22, "size", (POINTER(_GUID), c_uint64), byref(key), (high << 32) | low)
        return t

    def write(self, bgra: bytes, seconds: float) -> None:
        """One picture at `seconds` from the start."""
        size = self.width * self.height * 4
        if len(bgra) < size:
            raise VideoError("short picture")
        buffer, sample = c_void_p(), c_void_p()
        try:
            _ok(self._plat.MFCreateMemoryBuffer(size, byref(buffer)), "buffer")
            data = c_void_p()
            _call(buffer, 3, "lock", (POINTER(c_void_p), c_void_p, c_void_p), byref(data), None, None)
            ctypes.memmove(data, bgra, size)
            _call(buffer, 4, "unlock")
            _call(buffer, 6, "length", (c_uint32,), size)
            _ok(self._plat.MFCreateSample(byref(sample)), "sample")
            _call(sample, 42, "add", (c_void_p,), buffer)
            _call(sample, 36, "time", (c_int64,), int(seconds * 10_000_000))
            _call(sample, 38, "duration", (c_int64,), 10_000_000 // self.fps)
            _call(self._writer, 6, "write", (c_uint32, c_void_p), self._stream, sample)
        finally:
            _release(sample)
            _release(buffer)

    def close(self) -> None:
        """Completes the file."""
        if not self._writer:
            return
        try:
            _call(self._writer, 11, "finish the file")
        finally:
            self._shut()

    def _shut(self) -> None:
        _release(self._writer)
        self._writer = c_void_p()
        self._plat.MFShutdown()
        if self._com:
            self._ole.CoUninitialize()
