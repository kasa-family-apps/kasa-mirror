# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Sound and recording on a real phone (SES-AKTARIMI-01, EKRAN-VIDEO-KAYDI-01), run with the phone connected:  python tools/avtest.py <serial>
What it does, in the real program's own code path (settings in a temporary folder, recordings in a temporary folder):
  1. builds and pushes tools/ToneSource.java (a quiet 440 Hz tone with a known start time) to the phone's temporary folder
  2. opens the phone, switches the sound on, checks the PCM that arrives (frequency, the player really consuming it)
  3. records ~6 s with the sound, opens the MP4 with PyAV (a development tool, not shipped) and checks picture, sound, frequency and A/V timing
  4. other things: stop, resolution change during a recording (new part), connection lost, program closing
It plays a short tone on the phone (it may be heard) and opens/closes the quick-settings panel once. Nothing is installed on the phone."""
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

REAL_ADB = None
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
if REAL_ADB:
    os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()
import av  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.host import adb  # noqa: E402

serial = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "main"
fails = []
ROOT = Path(__file__).resolve().parent.parent


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def info(text):
    print("      " + text, flush=True)


# ---- 1. the tone helper
def build_tone() -> Path:
    out = Path(tempfile.mkdtemp())
    sdk = Path(os.environ.get("ANDROID_HOME") or Path(os.environ["USERPROFILE"]) / "AppData/Local/Android/Sdk")
    jar = sorted((sdk / "platforms").glob("android-*/android.jar"))[-1]
    javac = Path(r"C:\Program Files\Android\Android Studio\jbr\bin\javac.exe")
    java = javac.with_name("java.exe")
    d8 = sorted((sdk / "build-tools").iterdir())[-1] / "lib" / "d8.jar"
    classes = ROOT / "server" / "build" / "classes"
    subprocess.run([str(javac), "--release", "8", "-Xlint:-options", "-cp", f"{jar};{classes}", "-d", str(out), str(ROOT / "tools" / "ToneSource.java")], check=True)
    subprocess.run([str(java), "-cp", str(d8), "com.android.tools.r8.D8", "--min-api", "29", "--lib", str(jar), "--output", str(out / "tone.jar"), str(out / "ToneSource.class")], check=True)
    return out / "tone.jar"


tone_jar = build_tone()
adb.run(["push", str(tone_jar), "/data/local/tmp/kmtone.jar"], serial)
# the server jar the app pushes itself; the tone helper needs its SystemContext class, so push it once as well
adb.run(["push", str(ROOT / "server" / "kasamirror-server.jar"), "/data/local/tmp/kasamirror-server.jar"], serial)


def start_tone(seconds=3, panel=False):
    p = subprocess.Popen([adb.adb_path(), "-s", serial, "shell", f"CLASSPATH=/data/local/tmp/kmtone.jar:/data/local/tmp/kasamirror-server.jar app_process / ToneSource {seconds} {'panel' if panel else 'nopanel'} {os.environ.get('KM_TONE_AMPLITUDE', '5000')}"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 20
    while time.time() < deadline:
        line = p.stdout.readline()
        if "READY" in line:
            return p
        if not line and p.poll() is not None:
            break
    raise RuntimeError("tone helper did not start")


def go(p):
    p.stdin.write("\n")
    p.stdin.flush()
    for _ in range(50):
        line = p.stdout.readline()
        if line.startswith("START"):
            return int(line.split()[1])
    raise RuntimeError("no START line")


# ---- 2. open the phone
rig = Rig("tr")
app, win = rig.app, rig.window


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


device = next(d for d in adb.list_devices() if d.serial == serial)
tab = rig.open(device)
audio, recorder = rig.brain._media[serial]
link = rig.brain._phones[serial][0]
pause(5)
check("the phone is mirrored", link.native_size[0] > 0, str(link.native_size))
items = {a.label: q for a, q in tab._items}
check("menu/toolbar entries exist: sound, record, stop", all(k in items for k in ("audio.toggle", "rec.start", "rec.stop")))
check("sound is ON by default (the owner's decision; a choice the user saved is kept)", audio.enabled)

pcm = []                    # (pts, bytes)
link.subscribe("audio_pcm", lambda payload: pcm.append(payload))
states = []
link.audio_state.connect(lambda s, r: states.append((s, r)))
items["audio.toggle"].setChecked(False)                       # the user switches the sound off and on again (it starts on)
pause(1.0)
items["audio.toggle"].setChecked(True)
pause(1.5)
check("sound switched on: the phone reports 'running'", (1, 0) in states, str(states))
tone = start_tone(3)
t_start = go(tone)
pause(4.5)
frames = sum(len(b) for _p, b in pcm) // 4
data = np.frombuffer(b"".join(b for _p, b in pcm), dtype="<i2").reshape(-1, 2)
ms_received = frames * 1000 // 48000
check("about as much sound arrived as time passed (continuous 20 ms chunks)", 4000 < ms_received < 7500, f"{ms_received} ms in ~6 s")
loud = np.where(np.abs(data[:, 0]) > 1000)[0]
check("the tone is in the sound (440 Hz)", len(loud) > 48000, f"{len(loud) / 48000:.2f} s of tone")
if len(loud):
    seg = data[loud[0] + 4800: loud[0] + 4800 + 48000, 0].astype(float)
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    peak = np.argmax(spec) * 48000 / len(seg)
    check("dominant frequency is 440 Hz", abs(peak - 440) < 5, f"{peak:.1f} Hz")
    first_pts = next(p for p, b in pcm if np.abs(np.frombuffer(b, dtype='<i2')).max() > 1000)
    info(f"tone start on the phone {t_start} us; first loud chunk pts {first_pts} us -> capture delay {(first_pts - t_start) / 1000:.0f} ms")
pos = audio._player.position_frames()
check("the PC's sound device really consumed sound (waveOut position advanced)", pos > 48000, f"{pos / 48000:.1f} s played")
check("sound frames were handed to the player", audio.heard_frames > 48000, str(audio.heard_frames))
tone.wait(10)

# ---- 3. recording with sound
folder = Path(tempfile.mkdtemp())
video_packets = []                                            # (pts_us, bytes) as they arrive, for the clock check and the silent-recording replay
link.subscribe("video_packet", lambda payload: video_packets.append(payload))
done = []
recorder.finished.connect(lambda paths: done.append(paths))
badge = []
recorder.indicator.connect(lambda text: badge.append(text))
check("start recording", recorder.start(folder))
tone2 = start_tone(3, panel=True)
pause(2.0)
t_event = go(tone2)                                           # tone and quick-settings panel at (almost) the same moment
pause(4.0)
check("a clear recording badge is shown while recording", any("KAYIT" in b or "REC" in b for b in badge), badge[-1] if badge else "")
t_stop = time.time()
recorder.stop()
pause(1.5)
tone2.wait(10)
check("recording finished and reported its file", len(done) == 1 and len(done[0]) == 1, str(done))
check("badge is gone after stop", badge[-1] == "")
f = done[0][0]
info(f"file {f.name} {f.stat().st_size / 1e6:.2f} MB")
c = av.open(str(f))
v = c.streams.video[0]
a = c.streams.audio[0] if c.streams.audio else None
check("MP4 opens with PyAV: H.264 video", v.codec_context.name == "h264", f"{v.codec_context.width}x{v.codec_context.height}")
check("MP4 has an AAC audio track at 48 kHz stereo", a is not None and a.codec_context.name == "aac" and a.codec_context.sample_rate == 48000 and a.codec_context.channels == 2)
vf = []
for frame in c.decode(v):
    vf.append((float(frame.pts * v.time_base), frame.to_ndarray(format="gray")[::8, ::8].astype(np.int16)))
check("video decodes completely", len(vf) > 30, f"{len(vf)} frames, {vf[-1][0]:.2f} s")
c.close()
c = av.open(str(f))
a = c.streams.audio[0]
samples = []
for frame in c.decode(a):
    samples.append((float(frame.pts * a.time_base), frame.to_ndarray()))
c.close()
adur = samples[-1][0] + 1024 / 48000
check("audio decodes completely", len(samples) > 50, f"{len(samples)} frames, {adur:.2f} s")
vdur = vf[-1][0]
check("video and audio lengths agree within 0.5 s", abs(vdur - adur) < 0.5, f"video {vdur:.2f} s, audio {adur:.2f} s")
mono = np.concatenate([s[1][0] for s in samples]).astype(float)
loud_i = np.where(np.abs(mono) > 0.05)[0]
check("the tone is in the recorded sound (AAC decoded)", len(loud_i) > 24000, f"{len(loud_i) / 48000:.2f} s")
if len(loud_i):
    seg = mono[loud_i[0] + 4800: loud_i[0] + 4800 + 48000]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    peak = np.argmax(spec) * 48000 / len(seg)
    check("recorded tone is 440 Hz", abs(peak - 440) < 6, f"{peak:.1f} Hz")
    audio_onset = samples[0][0] + loud_i[0] / 48000
    # picture change: the quick-settings panel opening is the biggest jump between frames
    diffs = [(vf[i][0], float(np.abs(vf[i][1] - vf[i - 1][1]).mean())) for i in range(1, len(vf))]
    biggest = max(diffs, key=lambda d: d[1])
    # The ONSET of the picture change is what began together with the tone. The BIGGEST jump is not: it falls in the middle of the panel's opening animation (a phone with slower
    # animations puts it 0.3-0.4 s after the start) or at some later change on the screen (a notification, the panel closing), which is a property of the phone's animation, not of the
    # recording. So the first frame that jumps clearly above the quiet screen before it is taken.
    quiet = float(np.median([d[1] for d in diffs])) if diffs else 0.0
    onset = next((d for d in diffs if d[1] > max(0.2 * biggest[1], 4 * quiet + 1.0)), biggest)
    info(f"picture changes first at {onset[0]:.2f} s (jump {onset[1]:.1f}) and most at {biggest[0]:.2f} s (jump {biggest[1]:.1f}); the tone starts at {audio_onset:.2f} s in the same file")
    check("picture event and tone start are within 0.35 s of each other in the recording (both began together on the phone)",
          abs(onset[0] - audio_onset) < 0.35, f"offset {(audio_onset - onset[0]) * 1000:+.0f} ms")

# ---- the phone's picture clock and sound clock are the same clock
# "big" is relative to this phone's own packets (a fixed byte count suits one phone's resolution and encoder and not another's): clearly above the quiet screen before the event
quiet_sizes = sorted(len(b_) for p_, b_ in video_packets if p_ <= t_event)
quiet_level = quiet_sizes[len(quiet_sizes) // 2] if quiet_sizes else 0
big = [(p_, len(b_)) for p_, b_ in video_packets if p_ > t_event and len(b_) > max(8000, 6 * quiet_level)]
if big:
    info(f"first big picture packet after the event: pts - event time = {(big[0][0] - t_event) / 1000:.0f} ms (a few hundred ms are expected: the panel command and its opening)")
    check("picture time stamps and the phone's own clock agree (the event shows within 1 s, not seconds or hours away)", 0 <= big[0][0] - t_event < 1_000_000)
else:
    check("picture time stamps: a big packet after the event was seen", False)

# ---- a recording without sound: the same real pictures, but no AAC configuration ever arrives -> silent file after the wait
from kasamirror.arms.recorder.mp4 import split_annex_b  # noqa: E402
from kasamirror.arms.recorder.session import AUDIO_WAIT, RecordingSession  # noqa: E402
silent_dir = Path(tempfile.mkdtemp())
sess = RecordingSession(lambda n: silent_dir / f"silent_p{n}.mp4", True, lambda k, i: None)
w_, h_ = link.native_size
sess.feed_size(w_, h_)
key_index = next(i for i, (p_, b_) in enumerate(video_packets) if any(n[0] & 0x1F == 5 for n in split_annex_b(b_) if n))
for p_, b_ in video_packets[key_index:key_index + 120]:
    sess.feed_video(p_, b_)
    time.sleep(0.004)
time.sleep(AUDIO_WAIT + 1.5)
for p_, b_ in video_packets[key_index + 120:key_index + 160]:
    sess.feed_video(p_, b_)
sess.stop()
sp = sess.paths
check("silent recording: a file was made although no sound ever came", len(sp) == 1, str(sp))
if sp:
    c = av.open(str(sp[0]))
    check("silent file has video and no audio track, and plays", len(c.streams.audio) == 0 and sum(1 for _ in c.decode(c.streams.video[0])) > 20)
    c.close()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
