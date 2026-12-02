# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""H.264 decoding and scaling through the LGPL FFmpeg libraries that ship with PySide6.

PySide6 (Qt Multimedia) carries its own FFmpeg build next to Qt: avcodec, avutil, swscale, swresample.
It is configured without --enable-gpl, --enable-version3 and without x264/x265, and reports
"LGPL version 2.1 or later". Using those files means KASA Mirror needs no extra FFmpeg of its own and
no GPL code is linked. This module only uses the public C API of those libraries through ctypes.
"""
from __future__ import annotations

import ctypes
import os
import sys
from ctypes import POINTER, byref, c_char_p, c_int, c_size_t, c_void_p
from pathlib import Path


from ...ports import tr
from . import hwdecode

AV_PIX_FMT_RGB24 = 2
AV_OPT_SEARCH_CHILDREN = 1
AV_INPUT_BUFFER_PADDING_SIZE = 64
EAGAIN = -11                                   # AVERROR(EAGAIN) on Windows
AVERROR_INVALIDDATA = -1094995529              # FFERRTAG('I','N','D','A')
SWS_CS_ITU709 = 1

# swscale resampling methods
SWS = {"BILINEAR": 2, "BICUBIC": 4, "AREA": 0x20, "LANCZOS": 0x200}

# Byte offsets of the AVFrame fields we read (FFmpeg 7-9 layout, checked at run time by _check_frame).
_OFF_DATA, _OFF_LINESIZE, _OFF_WIDTH, _OFF_HEIGHT, _OFF_FORMAT = 0, 64, 104, 108, 116


class DecodeError(Exception):
    pass


class HardwareFailure(DecodeError):
    """The hardware decoder failed: the caller switches to software decoding."""


def _library_dir() -> Path:
    """The folder with avcodec, avutil and swscale: KASA Mirror's own small LGPL build (packaging/ffmpeg/build-ffmpeg.sh) when it is there, else the
    FFmpeg libraries that ship with PySide6 (a development computer without the build keeps working)."""
    import PySide6
    candidates = [Path(PySide6.__file__).resolve().parent]
    if getattr(sys, "frozen", False):                       # a packaged build keeps them in a folder of their own beside the program
        here = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        candidates = [here / "ffmpeg", Path(sys.executable).resolve().parent / "ffmpeg", here / "PySide6"]
    else:
        candidates.insert(0, Path(__file__).resolve().parents[3] / "packaging" / "ffmpeg" / "bin")
    for d in candidates:
        if (d / "avcodec-63.dll").exists() and (d / "avutil-61.dll").exists() and (d / "swscale-10.dll").exists():
            return d
    raise DecodeError(tr("err.ffmpeg_missing"))


class _Libs:
    _instance = None

    def __init__(self):
        root = _library_dir()
        os.add_dll_directory(str(root))
        os.environ["PATH"] = str(root) + os.pathsep + os.environ.get("PATH", "")
        self.util = ctypes.CDLL(str(root / "avutil-61.dll"))
        self.codec = ctypes.CDLL(str(root / "avcodec-63.dll"))
        self.scale = ctypes.CDLL(str(root / "swscale-10.dll"))
        self.directory = root
        self._declare()

    @classmethod
    def get(cls) -> "_Libs":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _declare(self):
        u, c, s = self.util, self.codec, self.scale

        def sig(lib, name, res, *args):
            fn = getattr(lib, name)
            fn.restype, fn.argtypes = res, list(args)

        sig(u, "av_malloc", c_void_p, c_size_t)
        sig(u, "av_free", None, c_void_p)
        sig(u, "av_frame_alloc", c_void_p)
        sig(u, "av_frame_free", None, POINTER(c_void_p))
        sig(u, "av_frame_unref", None, c_void_p)
        sig(u, "av_frame_clone", c_void_p, c_void_p)
        sig(u, "av_opt_set", c_int, c_void_p, c_char_p, c_char_p, c_int)
        sig(c, "avcodec_find_decoder_by_name", c_void_p, c_char_p)
        sig(c, "avcodec_alloc_context3", c_void_p, c_void_p)
        sig(c, "avcodec_open2", c_int, c_void_p, c_void_p, c_void_p)
        sig(c, "avcodec_free_context", None, POINTER(c_void_p))
        sig(c, "avcodec_send_packet", c_int, c_void_p, c_void_p)
        sig(c, "avcodec_receive_frame", c_int, c_void_p, c_void_p)
        sig(c, "av_packet_alloc", c_void_p)
        sig(c, "av_packet_free", None, POINTER(c_void_p))
        sig(c, "av_packet_from_data", c_int, c_void_p, c_void_p, c_int)
        sig(c, "avcodec_license", c_char_p)
        sig(s, "sws_getCachedContext", c_void_p, c_void_p, c_int, c_int, c_int, c_int, c_int, c_int, c_int,
            c_void_p, c_void_p, c_void_p)
        sig(s, "sws_scale", c_int, c_void_p, c_void_p, c_void_p, c_int, c_int, c_void_p, c_void_p)
        sig(s, "sws_freeContext", None, c_void_p)
        sig(s, "sws_alloc_context", c_void_p)
        sig(s, "sws_init_context", c_int, c_void_p, c_void_p, c_void_p)
        sig(s, "sws_scale_frame", c_int, c_void_p, c_void_p, c_void_p)
        sig(u, "av_opt_set_int", c_int, c_void_p, c_char_p, ctypes.c_int64, c_int)
        sig(u, "av_frame_get_buffer", c_int, c_void_p, c_int)
        sig(s, "sws_getCoefficients", c_void_p, c_int)
        sig(s, "sws_setColorspaceDetails", c_int, c_void_p, c_void_p, c_int, c_void_p, c_int, c_int, c_int, c_int)

    def license(self) -> str:
        return self.codec.avcodec_license().decode()


YUV420_FORMATS = (0, 12)                    # AV_PIX_FMT_YUV420P, AV_PIX_FMT_YUVJ420P: three planes
NV12 = hwdecode.AV_PIX_FMT_NV12             # two planes (luma, interleaved chroma): what the hardware decoder gives
GPU_FORMATS = YUV420_FORMATS + (NV12,)       # what the graphics-card path takes
_SAME_FORMATS = GPU_FORMATS                     # AV_PIX_FMT_YUV420P, AV_PIX_FMT_YUVJ420P
_memcmp = ctypes.cdll.msvcrt.memcmp
_memcmp.argtypes = [c_void_p, c_void_p, c_size_t]
_memcmp.restype = c_int


class Frame:
    """One decoded picture (YUV, as the decoder made it). Call close() when done."""

    def __init__(self, ptr: int):
        self._ptr = ptr
        self.width = ctypes.c_int.from_address(ptr + _OFF_WIDTH).value
        self.height = ctypes.c_int.from_address(ptr + _OFF_HEIGHT).value
        self.format = ctypes.c_int.from_address(ptr + _OFF_FORMAT).value
        if not (16 <= self.width <= 16384 and 16 <= self.height <= 16384 and 0 <= self.format < 400):
            self.close()
            raise DecodeError(tr("err.ffmpeg_layout"))

    @property
    def ptr(self) -> int:
        return self._ptr

    def planes(self):
        data = (c_void_p * 8).from_address(self._ptr + _OFF_DATA)
        lines = (c_int * 8).from_address(self._ptr + _OFF_LINESIZE)
        return data, lines

    def same_picture(self, other: "Frame") -> bool:
        """True when both pictures are the same pixel for pixel (a phone whose screen did not change keeps sending the same picture).
        Only plain 4:2:0 frames are compared; anything else counts as different, which is always safe."""
        if (self.format, self.width, self.height) != (other.format, other.width, other.height) or self.format not in _SAME_FORMATS:
            return False
        a, la = self.planes()
        b, lb = other.planes()
        h = self.height
        rows = (h, (h + 1) // 2) if self.format == NV12 else (h, (h + 1) // 2, (h + 1) // 2)
        for i, n in enumerate(rows):
            if la[i] != lb[i] or la[i] <= 0 or _memcmp(a[i], b[i], la[i] * n) != 0:
                return False
        return True

    def clone(self) -> "Frame":
        """Another reference to the same pixels (nothing is copied); close() each one."""
        ptr = _Libs.get().util.av_frame_clone(c_void_p(self._ptr))
        if not ptr:
            raise DecodeError(tr("err.decoder", detail="frame"))
        return Frame(ptr)

    def close(self):
        if self._ptr:
            p = c_void_p(self._ptr)
            _Libs.get().util.av_frame_free(byref(p))
            self._ptr = 0

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


class H264Decoder:
    def __init__(self, hardware: bool = False):
        libs = self._libs = _Libs.get()
        codec = libs.codec.avcodec_find_decoder_by_name(b"h264")
        if not codec:
            raise DecodeError(tr("err.no_h264"))
        self._ctx = c_void_p(libs.codec.avcodec_alloc_context3(codec))
        self.hardware = False
        self._hw_callback = None
        self._hw_format = -1
        info = hwdecode.probe(libs) if (hardware and hwdecode.wanted()) else None
        if info is not None:
            self._hw_callback = hwdecode.attach(libs, info, self._ctx.value)
            self.hardware = self._hw_callback is not None
            self._hw_format = info.pix_fmt
        if not self.hardware:
            # low latency: no reordering delay, slices decoded in parallel
            libs.util.av_opt_set(self._ctx, b"thread_type", b"slice", AV_OPT_SEARCH_CHILDREN)
            libs.util.av_opt_set(self._ctx, b"threads", b"auto", AV_OPT_SEARCH_CHILDREN)
        libs.util.av_opt_set(self._ctx, b"flags", b"+low_delay", AV_OPT_SEARCH_CHILDREN)
        if libs.codec.avcodec_open2(self._ctx, codec, None) < 0:
            if self.hardware:
                self.close()
                raise HardwareFailure("avcodec_open2 (hardware)")
            raise DecodeError(tr("err.h264_open"))
        self._work = c_void_p(libs.util.av_frame_alloc())

    def decode(self, data: bytes) -> list[Frame]:
        libs, n = self._libs, len(data)
        buf = libs.util.av_malloc(n + AV_INPUT_BUFFER_PADDING_SIZE)
        ctypes.memmove(buf, data, n)
        ctypes.memset(buf + n, 0, AV_INPUT_BUFFER_PADDING_SIZE)
        pkt = c_void_p(libs.codec.av_packet_alloc())
        if libs.codec.av_packet_from_data(pkt, buf, n) < 0:      # on failure we still own buf
            libs.util.av_free(c_void_p(buf))
            libs.codec.av_packet_free(byref(pkt))
            raise DecodeError(tr("err.decoder", detail="packet"))
        sent = libs.codec.avcodec_send_packet(self._ctx, pkt)
        libs.codec.av_packet_free(byref(pkt))
        if sent < 0 and self.hardware and sent not in (EAGAIN, AVERROR_INVALIDDATA):
            raise HardwareFailure(f"avcodec_send_packet {sent}")
        if sent < 0 and sent not in (EAGAIN, AVERROR_INVALIDDATA):
            # INVALIDDATA is what a packet that only carries SPS/PPS (no picture) produces: not an error
            raise DecodeError(f"avcodec_send_packet {sent}")
        frames = []
        while libs.codec.avcodec_receive_frame(self._ctx, self._work) == 0:
            if self.hardware and ctypes.c_int.from_address(self._work.value + _OFF_FORMAT).value == self._hw_format:
                clone = libs.util.av_frame_alloc()                # the picture is on the graphics card: copy it back (NV12)
                if not clone or libs.util.av_hwframe_transfer_data(clone, self._work, 0) < 0:
                    if clone:
                        libs.util.av_frame_free(byref(c_void_p(clone)))
                    libs.util.av_frame_unref(self._work)
                    raise HardwareFailure("av_hwframe_transfer_data")
            else:
                clone = libs.util.av_frame_clone(self._work)     # reference counted: no pixel copy
            libs.util.av_frame_unref(self._work)
            if clone:
                frames.append(Frame(clone))
        return frames

    def close(self):
        libs = self._libs
        if self._work:
            libs.util.av_frame_free(byref(self._work))
        if self._ctx:
            libs.codec.avcodec_free_context(byref(self._ctx))


class Scaler:
    """Converts a decoded Frame to RGB at a given size. One per thread.

    Uses sws_scale_frame with swscale's own slice threading. Qt's FFmpeg is built with MSVC, which
    leaves out swscale's fast inline assembly, so a single thread is about 2.4 times slower than a
    MinGW build; spreading the work over several threads more than makes that up (and gives the
    same pixels as a single thread: checked bit for bit).
    """

    THREADS = max(1, min(4, os.cpu_count() or 1))

    def __init__(self):
        self._libs = _Libs.get()
        self._ctx = None
        self._dst = None
        self._key = None

    def _free(self):
        libs = self._libs
        if self._ctx:
            libs.scale.sws_freeContext(self._ctx)
            self._ctx = None
        if self._dst:
            p = c_void_p(self._dst)
            libs.util.av_frame_free(byref(p))
            self._dst = None

    def _rebuild(self, frame: Frame, width: int, height: int, method: str):
        libs = self._libs
        self._free()
        ctx = libs.scale.sws_alloc_context()
        for name, value in ((b"srcw", frame.width), (b"srch", frame.height), (b"src_format", frame.format),
                            (b"dstw", width), (b"dsth", height), (b"dst_format", AV_PIX_FMT_RGB24),
                            (b"sws_flags", SWS[method]), (b"threads", self.THREADS)):
            libs.util.av_opt_set_int(ctx, name, value, AV_OPT_SEARCH_CHILDREN)
        if libs.scale.sws_init_context(ctx, None, None) < 0:
            libs.scale.sws_freeContext(ctx)
            raise DecodeError(tr("err.decoder", detail="scaler"))
        # The server asks the encoder for BT.709 limited range, and the stream says so too: convert accordingly.
        matrix = libs.scale.sws_getCoefficients(SWS_CS_ITU709)
        libs.scale.sws_setColorspaceDetails(ctx, matrix, 0, matrix, 1, 0, 1 << 16, 1 << 16)
        dst = libs.util.av_frame_alloc()
        c_int.from_address(dst + _OFF_WIDTH).value = width
        c_int.from_address(dst + _OFF_HEIGHT).value = height
        c_int.from_address(dst + _OFF_FORMAT).value = AV_PIX_FMT_RGB24
        if libs.util.av_frame_get_buffer(dst, 0) < 0:
            libs.scale.sws_freeContext(ctx)
            raise DecodeError(tr("err.decoder", detail="frame"))
        self._ctx, self._dst = ctx, dst

    def rgb(self, frame: Frame, width: int, height: int, method: str = "BICUBIC") -> tuple[bytes, int]:
        """The picture at `width` x `height` as RGB24: (the bytes of all rows, the length of one row in bytes)."""
        key = (frame.width, frame.height, frame.format, width, height, method)
        if key != self._key:
            self._rebuild(frame, width, height, method)
            self._key = key
        if self._libs.scale.sws_scale_frame(self._ctx, self._dst, frame.ptr) < 0:
            raise DecodeError(tr("err.decoder", detail="sws_scale_frame"))
        data = c_void_p.from_address(self._dst + _OFF_DATA).value
        stride = c_int.from_address(self._dst + _OFF_LINESIZE).value
        # Always a real copy: the FFmpeg buffer is overwritten by the next frame and freed when the size changes.
        return ctypes.string_at(data, stride * height), stride

    def close(self):
        self._free()
        self._key = None


def library_license() -> str:
    """What the FFmpeg library in use says about its own licence (shown in diagnostics)."""
    return _Libs.get().license()
