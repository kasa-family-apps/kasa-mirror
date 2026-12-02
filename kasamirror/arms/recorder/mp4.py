# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A small fragmented-MP4 writer for H.264 video and (optionally) AAC audio. It re-muxes the streams the phone already encodes; nothing is
decoded or encoded on the PC. The file is written as an initialisation part followed by a fragment about every second, so it can be played
up to the last completed fragment whatever happens to the program or to the phone's connection: closing it only writes the last fragment.
Times are microseconds on the phone's own clock (video and audio share it); the first video frame is time zero."""
from __future__ import annotations

import struct
from pathlib import Path

VIDEO_TIMESCALE = 90000
FRAGMENT_US = 1_000_000
AAC_FRAME = 1024                                   # samples per AAC frame
AUDIO_RATE = 48000
SYNC = 0x02000000                                  # sample flags: depends on nothing (key frame, every audio frame)
NON_SYNC = 0x01010000                              # depends on others, not a sync sample


def box(kind: bytes, *parts: bytes) -> bytes:
    body = b"".join(parts)
    return struct.pack(">I", 8 + len(body)) + kind + body


def full(kind: bytes, version: int, flags: int, *parts: bytes) -> bytes:
    return box(kind, struct.pack(">I", (version << 24) | flags), *parts)


def split_annex_b(data: bytes) -> list[bytes]:
    """The NAL units of an Annex B access unit (start codes removed)."""
    out, i, n = [], 0, len(data)
    starts = []
    while i + 3 <= n:
        if data[i] == 0 and data[i + 1] == 0 and data[i + 2] == 1:
            starts.append(i + 3)
            i += 3
        else:
            i += 1
    for k, s in enumerate(starts):
        end = starts[k + 1] - 3 if k + 1 < len(starts) else n
        while end > s and data[end - 1] == 0:                    # the zero before the next 4-byte start code
            end -= 1
        out.append(data[s:end])
    return out


def to_avcc(nals: list[bytes]) -> bytes:
    return b"".join(struct.pack(">I", len(x)) + x for x in nals)


class Mp4Writer:
    """`sps` and `pps` are NAL units without start codes; `aac_config` is the AudioSpecificConfig (None = a file without sound)."""

    def __init__(self, path: Path, width: int, height: int, sps: bytes, pps: bytes, aac_config: bytes | None):
        self.path = Path(path)
        self._file = self.path.open("wb")
        self._width, self._height = width, height
        self._has_audio = aac_config is not None
        self._seq = 0
        self._t0: int | None = None
        self._video: list[tuple[int, bytes, bool]] = []         # (pts_us, avcc bytes, key) not written yet
        self._audio: list[tuple[int, bytes]] = []
        self._video_dts = 0                                    # decode time of the next video fragment, in video timescale
        self._audio_next: int | None = None                    # decode time of the next audio fragment, in audio timescale
        self._last_video_duration = VIDEO_TIMESCALE // 30
        self._closed = False
        self.video_frames = 0
        self.audio_frames = 0
        header = self._ftyp() + self._moov(sps, pps, aac_config)
        self._header = header
        self._file.write(header)
        self._file.flush()

    # ---- boxes -------------------------------------------------------------------------------------------

    @staticmethod
    def _ftyp() -> bytes:
        return box(b"ftyp", b"isom", struct.pack(">I", 0), b"isom", b"iso6", b"avc1", b"mp41")

    def _moov(self, sps: bytes, pps: bytes, aac_config: bytes | None) -> bytes:
        tracks = [self._video_trak(sps, pps)]
        trex = [full(b"trex", 0, 0, struct.pack(">IIIII", 1, 1, 0, 0, 0))]
        if aac_config is not None:
            tracks.append(self._audio_trak(aac_config))
            trex.append(full(b"trex", 0, 0, struct.pack(">IIIII", 2, 1, 0, 0, 0)))
        matrix = struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
        mvhd = full(b"mvhd", 0, 0, struct.pack(">IIII", 0, 0, 1000, 0), struct.pack(">IH", 0x10000, 0x100), b"\0" * 10, matrix,
                    b"\0" * 24, struct.pack(">I", 3 if aac_config is not None else 2))
        mehd = full(b"mehd", 1, 0, struct.pack(">Q", 0))                        # the total length: filled in when the file is completed
        return box(b"moov", mvhd, *tracks, box(b"mvex", mehd, *trex))

    @staticmethod
    def _stbl(entry: bytes) -> bytes:
        empty = struct.pack(">I", 0)
        return box(b"stbl", full(b"stsd", 0, 0, struct.pack(">I", 1), entry), full(b"stts", 0, 0, empty), full(b"stsc", 0, 0, empty),
                   full(b"stsz", 0, 0, struct.pack(">II", 0, 0)), full(b"stco", 0, 0, empty))

    def _trak(self, track_id: int, handler: bytes, name: bytes, media_header: bytes, entry: bytes, timescale: int, w: int, h: int, volume: int) -> bytes:
        matrix = struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
        tkhd = full(b"tkhd", 0, 3, struct.pack(">IIIII", 0, 0, track_id, 0, 0), b"\0" * 8, struct.pack(">hhhH", 0, 0, volume, 0), matrix,
                    struct.pack(">II", w << 16, h << 16))
        mdhd = full(b"mdhd", 0, 0, struct.pack(">IIIIHH", 0, 0, timescale, 0, 0x55C4, 0))
        hdlr = full(b"hdlr", 0, 0, struct.pack(">I", 0), handler, b"\0" * 12, name + b"\0")
        dinf = box(b"dinf", full(b"dref", 0, 0, struct.pack(">I", 1), full(b"url ", 0, 1)))
        minf = box(b"minf", media_header, dinf, self._stbl(entry))
        return box(b"trak", tkhd, box(b"mdia", mdhd, hdlr, minf))

    def _video_trak(self, sps: bytes, pps: bytes) -> bytes:
        avcc = box(b"avcC", bytes([1, sps[1], sps[2], sps[3], 0xFF, 0xE1]), struct.pack(">H", len(sps)), sps, bytes([1]),
                   struct.pack(">H", len(pps)), pps)
        avc1 = box(b"avc1", b"\0" * 6, struct.pack(">H", 1), b"\0" * 16, struct.pack(">HH", self._width, self._height),
                   struct.pack(">II", 0x480000, 0x480000), struct.pack(">I", 0), struct.pack(">H", 1), b"\0" * 32,
                   struct.pack(">Hh", 0x18, -1), avcc)
        vmhd = full(b"vmhd", 0, 1, b"\0" * 8)
        return self._trak(1, b"vide", b"VideoHandler", vmhd, avc1, VIDEO_TIMESCALE, self._width, self._height, 0)

    def _audio_trak(self, config: bytes) -> bytes:
        def descr(tag: int, payload: bytes) -> bytes:
            return bytes([tag, len(payload)]) + payload                 # all our payloads are shorter than 128 bytes
        decoder = descr(4, bytes([0x40, 0x15, 0, 0, 0]) + struct.pack(">II", 128000, 128000) + descr(5, config))
        esds = full(b"esds", 0, 0, descr(3, struct.pack(">HB", 2, 0) + decoder + descr(6, b"\x02")))
        mp4a = box(b"mp4a", b"\0" * 6, struct.pack(">H", 1), b"\0" * 8, struct.pack(">HHHH", 2, 16, 0, 0), struct.pack(">I", AUDIO_RATE << 16), esds)
        smhd = full(b"smhd", 0, 0, b"\0" * 4)
        return self._trak(2, b"soun", b"SoundHandler", smhd, mp4a, AUDIO_RATE, 0, 0, 0x100)

    # ---- samples -----------------------------------------------------------------------------------------

    def add_video(self, pts_us: int, avcc: bytes, key: bool) -> None:
        if self._closed:
            return
        if self._t0 is None:
            if not key:
                return                                          # a file starts with a key frame
            self._t0 = pts_us
        self._video.append((pts_us - self._t0, avcc, key))
        self.video_frames += 1
        if self._video[-1][0] - self._video[0][0] >= FRAGMENT_US:
            self._write_fragment()

    def add_audio(self, pts_us: int, frame: bytes) -> None:
        if self._closed or not self._has_audio or self._t0 is None:
            return
        rel = pts_us - self._t0
        if rel < 0:
            return                                              # sound from before the first picture
        self._audio.append((rel, frame))
        self.audio_frames += 1

    def _write_fragment(self, last: bool = False, end_rel_us: int | None = None) -> None:
        """Write what is complete. The newest video frame waits for its successor (its duration is the gap to it) unless this is the end; at the end it lasts until `end_rel_us`
        (the moment the recording stopped, from the first picture) when that is later: a screen that did not change sends no picture, and the file must still be as long as the recording."""
        videos = self._video if last else self._video[:-1]
        if not videos:
            return
        keep = [] if last else self._video[-1:]
        if last and end_rel_us is not None and end_rel_us > videos[-1][0]:
            self._last_video_duration = max(self._last_video_duration, round((end_rel_us - videos[-1][0]) * VIDEO_TIMESCALE / 1_000_000))
        end_us = videos[-1][0] + (self._last_video_duration * 1_000_000 // VIDEO_TIMESCALE)
        # video durations from the real timestamps
        durations = []
        for i, (pts, _data, _key) in enumerate(videos):
            nxt = videos[i + 1][0] if i + 1 < len(videos) else (keep[0][0] if keep else None)
            d = round(nxt * VIDEO_TIMESCALE / 1_000_000) - round(pts * VIDEO_TIMESCALE / 1_000_000) if nxt is not None else self._last_video_duration
            durations.append(max(d, 1))
        self._last_video_duration = durations[-1]
        v_payload = b"".join(s[1] for s in videos)
        v_flags = [SYNC if s[2] else NON_SYNC for s in videos]
        # audio frames that belong to this stretch of time
        audio_now = [a for a in self._audio if last or a[0] < end_us]
        self._audio = [a for a in self._audio if not (last or a[0] < end_us)]
        a_payload = b"".join(a[1] for a in audio_now)

        def trun(count: int, offset_slot: int, durs: list[int], sizes: list[int], flags: list[int]) -> bytes:
            rows = b"".join(struct.pack(">III", d, s, f) for d, s, f in zip(durs, sizes, flags))
            return full(b"trun", 0, 0x701, struct.pack(">Ii", count, offset_slot), rows)

        self._seq += 1
        mfhd = full(b"mfhd", 0, 0, struct.pack(">I", self._seq))
        tfhd1 = full(b"tfhd", 0, 0x20000, struct.pack(">I", 1))
        tfdt1 = full(b"tfdt", 1, 0, struct.pack(">Q", self._video_dts))
        # build twice: the first pass only measures the moof so the data offsets can be written
        def build(v_off: int, a_off: int) -> bytes:
            parts = [mfhd, box(b"traf", tfhd1, tfdt1, trun(len(videos), v_off, durations, [len(s[1]) for s in videos], v_flags))]
            if audio_now:
                if self._audio_next is None:
                    self._audio_next = round(audio_now[0][0] * AUDIO_RATE / 1_000_000)
                tfhd2 = full(b"tfhd", 0, 0x20000, struct.pack(">I", 2))
                tfdt2 = full(b"tfdt", 1, 0, struct.pack(">Q", self._audio_next))
                parts.append(box(b"traf", tfhd2, tfdt2, trun(len(audio_now), a_off, [AAC_FRAME] * len(audio_now),
                                                            [len(a[1]) for a in audio_now], [SYNC] * len(audio_now))))
            return box(b"moof", *parts)

        size = len(build(0, 0))
        moof = build(size + 8, size + 8 + len(v_payload))
        self._file.write(moof + struct.pack(">I", 8 + len(v_payload) + len(a_payload)) + b"mdat" + v_payload + a_payload)
        self._file.flush()
        self._video_dts += sum(durations)
        if audio_now:
            self._audio_next = (self._audio_next or 0) + AAC_FRAME * len(audio_now)
        self._video = keep

    def close(self, end_pts_us: int | None = None) -> None:
        """`end_pts_us`: the moment the recording stopped on the phone's clock (None: the end of the last picture)."""
        if self._closed:
            return
        try:
            self._write_fragment(last=True, end_rel_us=None if end_pts_us is None or self._t0 is None else end_pts_us - self._t0)
            self._write_lengths()
        finally:
            self._closed = True
            self._file.close()

    def _write_lengths(self) -> None:
        """A cleanly completed file also says how long it is (players show the length and a seek bar). A file that was cut short keeps
        zeros there and still plays."""
        h = self._header
        movie_ms = round(self._video_dts * 1000 / VIDEO_TIMESCALE)
        audio_units = self.audio_frames * AAC_FRAME if self._has_audio else 0
        audio_ms = round(audio_units * 1000 / AUDIO_RATE)

        def put(kind: bytes, nth: int, rel: int, fmt: str, value: int) -> None:
            pos = -1
            for _ in range(nth + 1):
                pos = h.find(kind, pos + 1)
            if pos >= 0:
                self._file.seek(pos + rel)
                self._file.write(struct.pack(fmt, value))

        put(b"mvhd", 0, 20, ">I", max(movie_ms, audio_ms))
        put(b"mehd", 0, 8, ">Q", max(movie_ms, audio_ms))
        put(b"tkhd", 0, 24, ">I", movie_ms)
        put(b"mdhd", 0, 20, ">I", self._video_dts)
        if self._has_audio:
            put(b"tkhd", 1, 24, ">I", audio_ms)
            put(b"mdhd", 1, 20, ">I", audio_units)
        self._file.seek(0, 2)

    @property
    def seconds(self) -> float:
        return self._video_dts / VIDEO_TIMESCALE
