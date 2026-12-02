# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A screenshot taken WHILE a video is recorded: the notice with the clickable file location must appear, sit on the picture, take the click and show THAT screenshot's file, and the
recording must go on and end as a playable file.   Owner-approved REAL phone test (never part of nophone.py):
    python tools/shotnoticetest.py <serial> [<second serial>]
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
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-shotnotice-")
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


def one(serial, where, region=False):
    capture = rig.capture(serial)
    recorder = rig.brain._media[serial][1]
    done = []
    recorder.finished.connect(lambda paths: done.append(paths))
    before = set(shots.iterdir())
    if not NOREC:
        recorder.start(videos)
    pause(3)
    check(f"{where}: recording is running", recorder.recording or NOREC)
    old = tuple(capture._feedback)
    if not region:
        capture.take(False)
    else:                                                          # a part cut out with the mouse (Alt+S): the drag is delivered inside the program
        capture.take(True)
        wait(lambda: capture._overlay is not None, 15)
        overlay = capture._overlay
        pause(0.5)
        t = overlay._target
        x0, y0, x1, y1 = t.x() + t.width() * 0.15, t.y() + t.height() * 0.30, t.x() + t.width() * 0.85, t.y() + t.height() * 0.42
        QTest.mousePress(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x0), round(y0)))
        for i in range(1, 9):
            QTest.mouseMove(overlay, QPoint(round(x0 + (x1 - x0) * i / 8), round(y0 + (y1 - y0) * i / 8)))
            pause(0.02)
        QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(round(x1), round(y1)))
    wait(lambda: notice_of(capture, old) is not None, 15)
    notice = notice_of(capture, old)
    check(f"{where}: the notice appears while the video is recorded", notice is not None)
    if notice is not None:
        anchor = capture._anchor
        inside = anchor.rect().contains(notice.geometry())
        check(f"{where}: the notice lies on the picture (inside the widget it is drawn on) and is a button", inside and notice._on_click is not None, f"{notice.geometry()} in {anchor.rect()}")
        top = anchor.childAt(notice.geometry().center())
        check(f"{where}: nothing else sits over the notice (the click reaches it)", top is notice or top is None or notice.isAncestorOf(top) or top.parent() is notice, str(top))
        asked.clear()
        w = notice.window(); pt = notice.mapTo(w, QPoint(notice.width() // 2, notice.height() // 2))
        top = w.childAt(pt)
        chain = []
        x = top
        while x is not None:
            chain.append(type(x).__name__ + (':' + x.objectName() if x.objectName() else ''))
            x = x.parentWidget()
        print('      widget at the notice centre (window.childAt):', ' < '.join(chain))
        native_click(notice)
        pause(0.5)
    new = sorted(set(shots.iterdir()) - before)
    check(f"{where}: one new screenshot file is in the screenshots folder", len(new) == 1 and new[0].suffix == ".png", str(new))
    check(f"{where}: the click shows exactly that screenshot's file", len(asked) == 1 and new and asked[0] == new[0], str(asked))
    check(f"{where}: the recording was not disturbed by the screenshot", recorder.recording)
    pause(2)
    if NOREC:
        return
    recorder.stop()
    wait(lambda: bool(done), 15)
    files = done[0] if done else []
    ok = False
    if files:
        c = av.open(str(files[0]))
        ok = sum(1 for _ in c.decode(c.streams.video[0])) > 20
        c.close()
    check(f"{where}: the recording ends as a playable file", ok, str(files))


try:
    devices = {d.serial: d for d in adb.list_devices()}
    tabs = {s: rig.open(devices[s]) for s in serials}
    pause(5)
    one(serials[0], "single view")
    one(serials[0], "single view, a cut-out part", region=True)
    if len(serials) == 2:
        rig.window._multi_from_user(True)
        pause(4)
        for s in serials:
            one(s, f"multi view ({s[:6]})")
finally:
    rig.brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
os._exit(1 if fails else 0)
