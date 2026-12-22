# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""python tools/nophone.py livequeuetest — bounded preview, real Annex B recovery, unchanged raw taps."""
import sys
import threading
import time
from pathlib import Path
from unittest.mock import Mock, patch

import av
from PySide6.QtGui import QGuiApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms.link import livequeue as live
from kasamirror.arms.link.phone_link import PhoneLink
from kasamirror.arms.link.pulse import LOST_AFTER, Pulse
from kasamirror.arms.link.pipeline import FramePipeline, _nal_units
from kasamirror.arms.agent.phone import phone_view, phone_screenshot, phone_region
from kasamirror.arms.agent.pictures import window_picture

app = QGuiApplication.instance() or QGuiApplication([])
clock = time.perf_counter
delta = b"\0\0\0\1\x41" + b"a" * 33328
q = live.LiveQueue()
with patch.object(live, "perf_counter", return_value=100.0) as now:
    for i in range(300):
        now.return_value = 100 + i / 60
        q.put(now.return_value, delta)
    m = q.snapshot()
    assert m["waiting"] and m["skipped"] == 300 and m["queued_bytes"] == 0
    assert m["peak_depth"] <= 16 and m["peak_bytes"] <= 16 * len(delta)
    print("5 s stalled consumer at 60 fps:", m)
    b = live.LiveQueue()
    large = delta * 100
    for _ in range(3):
        b.put(now.return_value, large)
    assert b.snapshot()["waiting"] and b.peak_bytes <= live.MAX_BYTES
    c = live.LiveQueue()
    c.put(now.return_value, delta, 0)
    c.put(now.return_value, delta, 300000)
    assert c.snapshot()["waiting"]
    d = live.LiveQueue()
    d.put(now.return_value, delta)
    now.return_value += live.MAX_AGE + 0.001
    assert d.get()[1] == delta and not d.snapshot()["waiting"]

# Real FFmpeg pictures: the first IDR carries SPS/PPS, the recovery IDR deliberately lacks them.
enc = av.CodecContext.create("libx264", "w")
enc.width, enc.height, enc.pix_fmt = 320, 192, "yuv420p"
enc.options = {"preset": "ultrafast", "tune": "zerolatency", "x264-params": "keyint=2:scenecut=0:repeat-headers=1"}
packets = []
for i, luma in enumerate((32, 48, 216, 180)):
    f = av.VideoFrame(320, 192, "yuv420p")
    f.pts = i
    for j, plane in enumerate(f.planes):
        plane.update(bytes([128 if j else luma]) * plane.buffer_size)
    packets.extend(bytes(p) for p in enc.encode(f))
assert len(packets) == 4
idr = b"".join(live.START + packets[2][s:e] for s, e in _nal_units(packets[2]) if packets[2][s] & 31 == 5)
assert idr
with patch.object(live, "perf_counter", return_value=100.0) as now:
    recovering = live.LiveQueue()
    recovering.put(100, packets[0])
    recovering.put(100.3, delta)
    now.return_value = 100.4
    recovering.put(100.4, idr)
    assert recovering.get()[3]
    # The decoder can need another input before it yields its first frame.
    recovering.put(100.5, delta)
    now.return_value = 100.82
    recovering.put(100.82, delta)
    assert recovering.get()[1] == delta and recovering.epoch == 1
    recovering.decoded(1)
    assert recovering.get()[1] == delta
    now.return_value = 102
    recovering.put(102, delta)
    assert recovering.get()[1] == delta and recovering.epoch == 1
q.put(clock(), idr)
assert q.snapshot()["waiting"]                    # no cached SPS/PPS on this connection
ready, request = threading.Event(), threading.Event()
pipe = FramePipeline(ready.set, lambda *_: None)
pipe.set_key_frame_request(request.set)
pipe.start()
try:
    pipe.feed(clock(), packets[0])
    assert ready.wait(3)
    first = pipe.take_frame()
    assert first.image.pixelColor(10, 10).red() < 60
    time.sleep(live.MAX_AGE + 0.03)
    assert pipe.take_frame() is first and pipe.metrics()["live"]  # a confirmed, still picture
    ready.clear()
    with pipe._raw_ready:
        for i in range(24):
            pipe.feed(clock(), packets[1], 1000000 + i * 16667)
    assert request.wait(2)
    assert pipe.take_frame() is None and not pipe.metrics()["live"]
    pipe.feed(clock(), packets[1])
    assert not ready.is_set() and pipe.metrics()["waiting"]
    start = clock()
    pipe.feed(start, idr)
    assert ready.wait(3)
    bright = pipe.take_frame()
    assert bright is not None and bright.image.pixelColor(10, 10).red() > 200
    assert pipe.metrics()["live"] and pipe.metrics()["resets"] == 1
    print("IDR to fresh RGB (ms):", round(1000 * (clock() - start), 2))
    ready.clear()
    pipe.set_gpu(True)
    pipe.feed(clock(), packets[3])
    assert ready.wait(3) and pipe.take_frame().yuv is not None
    ready.clear()
    pipe.feed(clock(), packets[0])
    assert ready.wait(3)
    time.sleep(live.MAX_AGE + 0.02)
    request.clear()
    late = pipe.take_frame()
    assert late is not None and late.yuv is not None and not pipe.metrics()["live"]
    assert request.is_set()                       # a still phone is asked for a fresh picture, which alone can confirm it
    pipe.feed(clock(), packets[0])                # the same picture again: confirmed without a repaint
    end = clock() + 3
    while not pipe.metrics()["live"] and clock() < end:
        time.sleep(0.005)
    assert pipe.metrics()["live"]
    ready.clear()
    pipe.feed(clock() - 0.4, packets[1])
    assert ready.wait(3) and pipe.take_frame() is not None and not pipe.metrics()["live"]
finally:
    pipe.stop()
    for worker in pipe._threads:
        worker.join(2)
        assert not worker.is_alive()

# A stalled preview must not shed recorder packets, block audio or affect a second link.
link, other = PhoneLink("synthetic"), PhoneLink("independent")
seen, audio = [], []
link.subscribe("video_packet", seen.append)
link.subscribe("audio_pcm", audio.append)
video = [(i * 16667, packets[1]) for i in range(80)]
messages = [("packet", p) for p in video] + [("audio_pcm", (123, b"pcm")), EOFError()]
with patch("kasamirror.arms.link.phone_link.wire.read_message", side_effect=messages):
    try:
        link._read_loop(None)
    except EOFError:
        pass
assert seen == video and audio == [(123, b"pcm")]
assert link.video_metrics()["waiting"] and other.video_metrics()["resets"] == 0
call = Mock()
call.phone.return_value = link
call.s.bridge.call.side_effect = lambda fn, timeout: fn()
call.host.phones.return_value = {link.serial: link}
surface = call.host.phone_surface.return_value
surface.window.return_value = call.window.return_value
def rejected(command):
    try:
        command(call, {"serial": link.serial, "window": "w1"})
    except KeyError as e:
        assert e.args == ("no_picture_yet",)
    else:
        raise AssertionError("an invalid session was accepted")

for command in (phone_view, phone_screenshot, phone_region, window_picture):
    rejected(command)
call.host.capture_area.assert_not_called()
link._session = object()
rejected(window_picture)
call.window.return_value.grab.assert_not_called()
with patch.object(link, "screenshot", return_value=None) as screenshot:
    try:
        phone_view(call, {"serial": link.serial})
        raise AssertionError("an old preview was returned")
    except KeyError as e:
        assert e.args == ("no_picture_yet",)
    screenshot.assert_called_once()
    call.host.phone_surface.return_value.thumbnail.assert_not_called()
def replace_session():
    link._session = object()
    return None

with patch.object(link, "screenshot", side_effect=replace_session):
    rejected(phone_screenshot)
    rejected(phone_view)
link._restart.set()
assert not link.video_metrics()["live"] and link.video_session is None
rejected(phone_region)
link.stop()
other.stop()

# A still phone that answers stays current; one that has silently gone does not.
still = PhoneLink("still")
still._session = object()
answers = [True]
still._pulse = Pulse(lambda: answers[0] and still._pulse.heard())
still._pulse.heard()
with patch.object(still._pipeline, "metrics", side_effect=lambda: {"live": True}):
    time.sleep(LOST_AFTER + 1)
    assert still.video_metrics()["live"]
    answers[0] = False
    time.sleep(LOST_AFTER + 0.5)
    assert not still.video_metrics()["live"]
    answers[0] = True
    time.sleep(1.5)
    assert still.video_metrics()["live"]
still._pulse.stop()
assert not still.video_metrics()["live"]
still.stop()
print("ALL OK")
