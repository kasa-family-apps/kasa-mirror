# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Hardware H.264 decoding (Direct3D 11 video decoding, "D3D11VA") through the FFmpeg libraries that already ship with the program.

FFmpeg wants two fields of its decoder context filled in by the caller (the device to decode on, and the function that picks the picture format), and
this program has no C header to say where they are. So nothing here guesses:
  * it only runs against the exact FFmpeg build it was checked with (version 63.1.101); any other build -> software decoding;
  * the place of each field is found by asking FFmpeg itself (its option table for the field next to the device; the address of its own default
    "pick a format" function inside the freshly made context), and the slots must still be empty (zero) before anything is written;
  * the first picture is decoded a second time by the software decoder and compared pixel for pixel (the pipeline does that); any difference, any error
    on the way, a computer without a usable video decoder, or KASA_MIRROR_NO_HWDECODE=1 -> software decoding, and hardware is not tried again.
The decoded picture is copied back into ordinary memory (NV12), where the graphics card or the processor path takes it from."""
from __future__ import annotations

import ctypes
import os
import sys
from ctypes import CFUNCTYPE, POINTER, byref, c_char_p, c_int, c_uint, c_void_p

KNOWN_AVCODEC = (63, 1, 101)         # FFmpeg n9.0.1 as shipped with PySide6 6.12.0
AV_PIX_FMT_NV12 = 23

_broken: str = ""                    # why hardware decoding is off for the rest of this run ("" = not broken)
_info = None                         # the checked description of this FFmpeg build, or False when it cannot be used


def broken() -> str:
    return _broken


def note(text: str):
    """Tests only (KASA_MIRROR_HWDECODE_LOG=1): says on the error output what the hardware decoder is doing."""
    if os.environ.get("KASA_MIRROR_HWDECODE_LOG"):
        print("[hwdecode] " + text, file=sys.stderr, flush=True)


def mark_broken(why: str):
    global _broken
    _broken = why or "failed"
    note("OFF: " + _broken)


def wanted() -> bool:
    """OFF unless KASA_MIRROR_HWDECODE=1. The crash that kept it off (an access violation inside FFmpeg, in most live runs) came from two phones' decoders sharing one
    Direct3D device: every decoder now has its own, and nine live runs of 40-90 s were clean; a memory access error would in any case send the stream back
    to the software decoder. It stays opt-in because, measured on the test computer (Intel UHD, 1440x3088 phone, full resolution), the hardware decoder saves
    about 0.2 processor core but costs about 20 points more graphics-card load, about 50 MB more memory and a slower mouse/keyboard answer (median 286 against
    216 ms, worst 377 against 219 ms): a bad trade where the graphics card is the busier part. A computer with a strong card may choose it."""
    return not _broken and os.environ.get("KASA_MIRROR_HWDECODE") == "1" and not os.environ.get("KASA_MIRROR_NO_HWDECODE")


class Info:
    def __init__(self, device_offset: int, get_format_offset: int, pix_fmt: int, device_type: int):
        self.device_offset = device_offset
        self.get_format_offset = get_format_offset
        self.pix_fmt = pix_fmt
        self.device_type = device_type


def _declare(libs):
    u, c = libs.util, libs.codec
    for lib, name, res, args in (
            (c, "avcodec_version", c_uint, []),
            (c, "avcodec_get_class", c_void_p, []),
            (c, "avcodec_default_get_format", c_void_p, []),
            (c, "avcodec_get_hw_config", c_void_p, [c_void_p, c_int]),
            (u, "av_hwdevice_find_type_by_name", c_int, [c_char_p]),
            (u, "av_hwdevice_ctx_create", c_int, [POINTER(c_void_p), c_int, c_char_p, c_void_p, c_int]),
            (u, "av_buffer_ref", c_void_p, [c_void_p]),
            (u, "av_buffer_unref", None, [POINTER(c_void_p)]),
            (u, "av_hwframe_transfer_data", c_int, [c_void_p, c_void_p, c_int])):
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = res, args


def probe(libs) -> "Info | None":
    """Checks this FFmpeg build and finds the two fields. None = hardware decoding is not possible here (never an error)."""
    global _info
    if _info is not None:
        return _info or None
    _info = False
    if not wanted():
        return None
    try:
        _declare(libs)
        c, u = libs.codec, libs.util
        v = c.avcodec_version()
        if (v >> 16, (v >> 8) & 255, v & 255) != KNOWN_AVCODEC:
            mark_broken("unknown FFmpeg build")
            return None
        codec = c.avcodec_find_decoder_by_name(b"h264")
        device_type = u.av_hwdevice_find_type_by_name(b"d3d11va")
        pix_fmt = -1
        i = 0
        while codec and device_type > 0:
            cfg = c.avcodec_get_hw_config(codec, i)
            if not cfg:
                break
            if ctypes.c_int.from_address(cfg + 8).value == device_type and ctypes.c_int.from_address(cfg + 4).value & 1:     # via a device context
                pix_fmt = ctypes.c_int.from_address(cfg).value
                break
            i += 1
        if pix_fmt < 0:
            mark_broken("no video decoder in this FFmpeg build")
            return None
        ctx = c.avcodec_alloc_context3(codec)
        if not ctx:
            return None
        try:
            # the option table of the decoder context: "hwaccel_flags" sits right after the two buffer references we need
            table = c_void_p.from_address(c.avcodec_get_class() + 16).value
            offsets = {}
            p = table
            while c_void_p.from_address(p).value:
                offsets.setdefault(ctypes.string_at(c_void_p.from_address(p).value).decode(), ctypes.c_int.from_address(p + 16).value)
                p += 64
            flags = offsets.get("hwaccel_flags")
            default = ctypes.cast(c.avcodec_default_get_format, c_void_p).value
            get_format = next((o for o in range(0, 4096, 8) if c_void_p.from_address(ctx + o).value == default), None)
            if flags is None or flags < 24 or get_format is None:
                mark_broken("fields not found")
                return None
            device_offset = flags - 8
            if c_void_p.from_address(ctx + device_offset).value or c_void_p.from_address(ctx + device_offset - 8).value:
                mark_broken("fields not empty")                   # the layout is not what was checked
                return None
            _info = Info(device_offset, get_format, pix_fmt, device_type)
        finally:
            c.avcodec_free_context(byref(c_void_p(ctx)))
        return _info
    except Exception as e:
        mark_broken(f"probe: {e}")
        _info = False
        return None


def device(libs, info: Info) -> c_void_p:
    """A decoding device of its own for every decoder (two phones decode on two threads: they must not share one); an empty pointer when the computer cannot
    make one."""
    ref = c_void_p()
    if libs.util.av_hwdevice_ctx_create(byref(ref), info.device_type, None, None, 0) < 0 or not ref:
        mark_broken("no usable video decoder on this computer")
        return c_void_p(0)
    return ref


def attach(libs, info: Info, ctx: int):
    """Fills the two fields of a freshly allocated (not yet opened) decoder context. Returns the callback object, which must stay alive as long as the context."""
    dev = device(libs, info)
    if not dev:
        return None
    c_void_p.from_address(ctx + info.device_offset).value = dev.value          # the context owns this reference and frees it with itself
    pix = info.pix_fmt

    @CFUNCTYPE(c_int, c_void_p, POINTER(c_int))
    def get_format(_ctx, formats):
        i = 0
        while formats[i] != -1:
            if formats[i] == pix:
                return pix
            i += 1
        return -1                                                   # the decoder does not offer it: an error, which switches to software

    c_void_p.from_address(ctx + info.get_format_offset).value = ctypes.cast(get_format, c_void_p).value
    return get_format
