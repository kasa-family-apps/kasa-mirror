# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The notice after a SAVED VIDEO (VIDEO-KAYIT-BILDIRIMI-01): stop a real recording and the screenshot's clickable notice must appear on the picture, take the click and show THAT mp4 selected;
a failed recording shows none.   Owner-approved REAL phone test (never part of nophone.py):
    python tools/realrecnoticetest.py <serial> [<second serial>]
The first phone is tested in the single view; with a second phone the same is done in the multi view (every cell). Settings, screenshots and recordings are in temporary folders; the
click is posted to the window as the mouse messages Windows itself sends (the mouse pointer of the user is not moved); "show in Explorer" is replaced by a recorder of the path it was asked for."""
import ctypes
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

_real = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-recnotice-real-")
if _real:
    os.environ["KASA_MIRROR_ADB"] = _real
_adb.reset_adb_cache()
import av  # noqa: E402
import shiboken6  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.capture.feedback import Notice  # noqa: E402
from kasamirror.host import adb, save_places  # noqa: E402

NOREC = "--norec" in sys.argv
serials = [a for a in sys.argv[1:] if not a.startswith("--")][:2]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app = rig.app
shots, videos = Path(tempfile.mkdtemp(prefix="kasa-shots-")), Path(tempfile.mkdtemp(prefix="kasa-videos-"))
save_places.choose(save_places.SHOTS, shots)
save_places.choose(save_places.VIDEOS, videos)
asked = []
save_places.reveal_file = lambda path: asked.append(Path(path)) or True


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def wait(cond, timeout=10):
    t = time.time() + timeout
    while time.time() < t:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return cond()


def notice_of(feature, old=()):
    """The notice of the capture that was just taken (not one left from an earlier capture: those were deleted when they faded out)."""
    return next((w for w in feature._feedback if isinstance(w, Notice) and w not in old and shiboken6.isValid(w)), None)


def native_click(widget):
    """A click through Windows' own message path (WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP posted to the window the widget is in), the way a real mouse reaches Qt, without moving
    the user's mouse pointer."""
    window = widget.window()
    dpr = window.devicePixelRatioF()
    point = widget.mapTo(window, QPoint(widget.width() // 2, widget.height() // 2))
    lparam = (round(point.y() * dpr) << 16) | (round(point.x() * dpr) & 0xFFFF)
    hwnd = int(window.winId())
    for message, wparam in ((0x0200, 0), (0x0201, 1), (0x0202, 0)):
        ctypes.windll.user32.PostMessageW(hwnd, message, wparam, lparam)
        pause(0.05)


def one(serial, where):
    capture = rig.capture(serial)
    recorder = rig.brain._media[serial][1]
    done = []
    recorder.finished.connect(lambda paths: done.append(paths))
    old = tuple(capture._feedback)
    recorder.start(videos)
    pause(3)
    check(f"{where}: recording is running, and no notice yet", recorder.recording and notice_of(capture, old) is None)
    recorder.stop()
    wait(lambda: bool(done), 15)
    files = done[0] if done else []
    check(f"{where}: the recording ended as a file", bool(files) and files[0].is_file(), str(files))
    wait(lambda: notice_of(capture, old) is not None, 10)
    notice = notice_of(capture, old)
    check(f"{where}: the notice appears after the saved video", notice is not None)
    if notice is not None:
        check(f"{where}: it says the video was saved", "Video" in notice.plan.text, notice.plan.text)
        anchor = capture._anchor
        check(f"{where}: it lies on the picture and is a button", anchor.rect().contains(notice.geometry()) and notice._on_click is not None, f"{notice.geometry()} in {anchor.rect()}")
        asked.clear()
        native_click(notice)
        pause(0.5)
        check(f"{where}: the click shows exactly that mp4", len(asked) == 1 and files and asked[0] == files[0], str(asked))
    ok = False
    if files:
        c = av.open(str(files[0]))
        ok = sum(1 for _ in c.decode(c.streams.video[0])) > 20
        c.close()
    check(f"{where}: the file is playable", ok)


try:
    devices = {d.serial: d for d in adb.list_devices()}
    tabs = {s: rig.open(devices[s]) for s in serials}
    pause(5)
    one(serials[0], "single view")
    if len(serials) == 2:
        rig.window._multi_from_user(True)
        pause(4)
        for s in serials:
            one(s, f"multi view ({s[:6]})")
finally:
    rig.brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
os._exit(1 if fails else 0)
