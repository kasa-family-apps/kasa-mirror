# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The MP4 writer and the recording session without any phone (EKRAN-VIDEO-KAYDI-01): streams made with PyAV (a development tool, not shipped)
are fed through the real session code, and the files are opened again with PyAV.  Run: python tools/recordertest.py"""
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

import av
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms.recorder.mp4 import split_annex_b  # noqa: E402
from kasamirror.arms.recorder.session import RecordingSession  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def make_video(width, height, seconds, fps=30, t0=5_000_000):
    """(pts_us, Annex B bytes) for each frame: moving bars, key frame first and every second, SPS/PPS in every key frame, no B frames."""
    ctx = av.CodecContext.create("libx264", "w")
    ctx.width, ctx.height, ctx.pix_fmt = width, height, "yuv420p"
    ctx.time_base = Fraction(1, fps)
    ctx.framerate = Fraction(fps, 1)
    ctx.options = {"preset": "ultrafast", "tune": "zerolatency", "x264-params": f"bframes=0:keyint={fps}:repeat-headers=1:annexb=1"}
    out = []
    for i in range(int(seconds * fps)):
        img = np.zeros((height, width, 3), np.uint8)
        img[:, (i * 7) % width:(i * 7) % width + 40] = 255
        frame = av.VideoFrame.from_ndarray(img, format="rgb24").reformat(format="yuv420p")
        frame.pts = i
        for pkt in ctx.encode(frame):
            out.append((t0 + int(pkt.pts * 1_000_000 / fps), bytes(pkt)))
    for pkt in ctx.encode(None):
        out.append((t0 + int(pkt.pts * 1_000_000 / fps), bytes(pkt)))
    return out


def make_audio(seconds, t0=5_000_000):
    """(config, [(pts_us, aac frame)]) for a 440 Hz tone, 48 kHz stereo AAC-LC."""
    enc = av.CodecContext.create("aac", "w")
    enc.sample_rate, enc.layout, enc.format, enc.bit_rate = 48000, "stereo", "fltp", 128000
    enc.open()
    cfg = bytes(enc.extradata)
    frames = []
    n = 0
    total = int(seconds * 48000)
    while n < total:
        t = (np.arange(1024) + n) / 48000
        s = (np.sin(2 * np.pi * 440 * t) * 0.3).astype(np.float32)
        f = av.AudioFrame.from_ndarray(np.stack([s, s]), format="fltp", layout="stereo")
        f.sample_rate, f.pts = 48000, n
        for pkt in enc.encode(f):
            frames.append((t0 + int(pkt.pts * 1_000_000 / 48000), bytes(pkt)))
        n += 1024
    for pkt in enc.encode(None):
        frames.append((t0 + int(pkt.pts * 1_000_000 / 48000), bytes(pkt)))
    return cfg, frames


def run(video, audio=None, size=(320, 240), cut=None):
    folder = Path(tempfile.mkdtemp())
    events = []
    s = RecordingSession(lambda n: folder / f"r_p{n}.mp4", audio is not None, lambda k, i: events.append(k))
    s.feed_size(*size)
    if audio is not None:
        s.feed_audio_config(audio[0])
    ai = 0
    for pts, data in video:
        if audio is not None:
            while ai < len(audio[1]) and audio[1][ai][0] <= pts:
                s.feed_audio(*audio[1][ai])
                ai += 1
        s.feed_video(pts, data)
    s.stop()
    return s.paths, events


video = make_video(320, 240, 4)
check("test stream: first packet carries SPS+PPS+IDR", {n[0] & 0x1F for n in split_annex_b(video[0][1])} >= {7, 8, 5})
cfg, aframes = make_audio(4)
check("test sound: an AudioSpecificConfig exists", len(cfg) >= 2, cfg.hex())

# ---- with sound
paths, events = run(video, (cfg, aframes))
check("with sound: one file", len(paths) == 1 and "part" in events and events[-1] == "stopped", str(events))
c = av.open(str(paths[0]))
v, a = c.streams.video[0], c.streams.audio[0]
nv = sum(1 for _ in c.decode(v))
c.close()
check("every picture is in the file", nv == len(video), f"{nv} of {len(video)}")
c = av.open(str(paths[0]))
a = c.streams.audio[0]
samples = np.concatenate([fr.to_ndarray()[0] for fr in c.decode(a)])
c.close()
loud = np.abs(samples) > 0.05
spec = np.abs(np.fft.rfft(samples[48000:96000] * np.hanning(48000)))
check("the AAC track decodes and is the 440 Hz tone", loud.sum() > 100000 and abs(np.argmax(spec) - 440) < 3, f"peak {np.argmax(spec)} Hz")
c = av.open(str(paths[0]))
check("durations: video 4 s, audio about 4 s", abs(float(c.streams.video[0].duration * c.streams.video[0].time_base) - 4) < 0.2 and abs(c.duration / 1e6 - 4) < 0.3, f"{c.duration / 1e6:.2f} s")
c.close()

# ---- without sound
paths, events = run(video, None)
c = av.open(str(paths[0]))
check("without sound: plays, no audio track", len(c.streams.audio) == 0 and sum(1 for _ in c.decode(c.streams.video[0])) == len(video))
c.close()

# ---- a file stays playable if the program dies: cut the finished file anywhere after the first fragments
data = Path(paths[0]).read_bytes()
for frac in (0.4, 0.7, 0.93):
    cutfile = Path(tempfile.mkdtemp()) / "cut.mp4"
    cutfile.write_bytes(data[: int(len(data) * frac)])
    c = av.open(str(cutfile))
    got = 0
    try:
        for _ in c.decode(c.streams.video[0]):
            got += 1
    except Exception:
        pass                                       # the last, cut-off picture cannot be decoded; everything before it can
    c.close()
    check(f"cut at {int(frac * 100)} % of the file (as if the program was killed): still plays what was written", got > 10, f"{got} frames")

# ---- the picture size changes: a second part, both play; also a start in the middle of the stream waits for a key frame
v2 = make_video(160, 120, 2, t0=video[-1][0] + 40_000)
folder = Path(tempfile.mkdtemp())
s = RecordingSession(lambda n: folder / f"r_p{n}.mp4", False, lambda k, i: None)
s.feed_size(320, 240)
mid = next(i for i, (p, d) in enumerate(video) if i > 40 and any(n[0] & 0x1F == 5 for n in split_annex_b(d)))
first_key = next(i for i, (p, d) in enumerate(video) if i >= 10 and any(n[0] & 0x1F == 5 for n in split_annex_b(d)))
for pts, d in video[10:mid]:                         # starts on non-key frames: ignored until the first key frame
    s.feed_video(pts, d)
for pts, d in video[mid:]:
    s.feed_video(pts, d)
s.feed_size(160, 120)
for pts, d in v2:
    s.feed_video(pts, d)
s.stop()
check("size change: two parts", len(s.paths) == 2, str([p.name for p in s.paths]))
sizes = []
for p in s.paths:
    c = av.open(str(p))
    st = c.streams.video[0]
    sizes.append(((st.codec_context.width, st.codec_context.height), sum(1 for _ in c.decode(st))))
    c.close()
check("part 1 is 320x240 and starts on the key frame (no broken pictures), part 2 is 160x120", sizes[0][0] == (320, 240) and sizes[1][0] == (160, 120) and sizes[0][1] == len(video) - first_key and sizes[1][1] == len(v2), str(sizes))

# ---- sound announced but never sent: silent after the wait (shortened here)
import kasamirror.arms.recorder.session as sess_mod  # noqa: E402
sess_mod.AUDIO_WAIT = 0.4
folder = Path(tempfile.mkdtemp())
s = RecordingSession(lambda n: folder / f"w_p{n}.mp4", True, lambda k, i: None)
s.feed_size(320, 240)
for pts, d in video[:30]:
    s.feed_video(pts, d)
time.sleep(0.9)
for pts, d in video[30:60]:
    s.feed_video(pts, d)
s.stop()
c = av.open(str(s.paths[0])) if s.paths else None
check("sound wanted but none came: recorded silent, all pictures kept", c is not None and len(c.streams.audio) == 0 and sum(1 for _ in c.decode(c.streams.video[0])) == 60)
# ---- a screen that stops changing sends no pictures: the file is still as long as the recording (REC-DURATION-01)
def still_run(extend, audio_cfg=None, audio_frames=None):
    folder = Path(tempfile.mkdtemp())
    sess = RecordingSession(lambda n: folder / f"still_p{n}.mp4", audio_cfg is not None, lambda k, i: None)
    sess.feed_size(320, 240)
    if audio_cfg is not None:
        sess.feed_audio_config(audio_cfg)
    started = time.monotonic()
    for pts, d in video[:30]:                                     # one second of changing screen, in real time
        sess.feed_video(pts, d)
        if audio_frames is not None:
            while audio_frames and audio_frames[0][0] <= pts:
                sess.feed_audio(*audio_frames.pop(0))
        time.sleep(1 / 30)
    time.sleep(3.0)                                               # then the screen does not change: no picture arrives for three seconds
    sess.stop(extend=extend)
    lasted = time.monotonic() - started
    c = av.open(str(sess.paths[0]))
    dur_video = float(c.streams.video[0].duration * c.streams.video[0].time_base)
    dur_file = c.duration / 1e6
    c.close()
    return dur_video, dur_file, lasted


dv, df, lasted = still_run(True)
check("still screen, silent: the video lasts as long as the recording (not just until the last picture)", abs(dv - lasted) < 0.35 and abs(df - lasted) < 0.35, f"video {dv:.2f} s, file {df:.2f} s, recording {lasted:.2f} s")
dv, df, lasted = still_run(False)
check("connection lost (no stretching): the file ends at the last picture, nothing is invented about the time after it", dv < 1.3, f"video {dv:.2f} s of a {lasted:.2f} s wait")
cfg2, af2 = make_audio(4)
dv, df, lasted = still_run(True, cfg2, [list(x) for x in af2])
check("still screen with sound: video and file last as long as the recording", abs(dv - lasted) < 0.4 and abs(df - lasted) < 0.5, f"video {dv:.2f} s, file {df:.2f} s, recording {lasted:.2f} s")
paths, _ev = run(video)
c = av.open(str(paths[0]))
check("a moving screen is not stretched (4 s of pictures fed at once stay 4 s)", abs(c.duration / 1e6 - 4) < 0.2, f"{c.duration / 1e6:.2f} s")
c.close()

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
