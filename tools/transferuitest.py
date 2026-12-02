# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The file window with two real phones that are being mirrored:  python tools/transferuitest.py <serialA> <serialB>
The menu entry opens the window, both phones are listed, a copy PC -> phone, phone -> PC and phone -> phone runs from the window (button, and a drop), the question
about a name that already exists is asked, Cancel works, and the mirrored pictures keep moving (frames per second during a copy against before). Made-up files only."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QDropEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from kasamirror.arms.transfer.panel import MIME  # noqa: E402
from kasamirror.arms.transfer.window import ConflictDialog  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

serials = sys.argv[1:3]
rig = Rig()
app, win, brain = rig.app, rig.window, rig.brain
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def wait(cond, timeout=120):
    t = time.time() + timeout
    while time.time() < t and not cond():
        pause(0.05)
    return cond()


def device(serial):
    from kasamirror.arms.devices import capability
    facts = capability.probe(serial)
    model = adb.run(["shell", "getprop", "ro.product.model"], serial, timeout=6).stdout.strip() or serial
    return Device(serial, "device", model, model, facts.get("api_level", 0), facts.get("kind", "phone"), facts.get("unsupported", ""), "", facts.get("panels", ()))


devices = [device(s) for s in dict.fromkeys(serials)]      # (the same phone twice is allowed: a copy between two folders of one phone)
for d in devices:
    rig.open(d)
links = [brain._phones[d.serial][0] for d in devices]
frames = {d.serial: 0 for d in devices}
for d, link in zip(devices, links):
    link.frame_ready.connect(lambda s=d.serial: frames.__setitem__(s, frames[s] + 1))
wait(lambda: all(l.native_size[0] for l in links), 30)
pause(2)

# ---- the menu entry
menu_titles = [a.text().replace("&", "") for a in win.menuBar().actions()]
files_menu = next((a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") in ("Dosyalar", "Files")), None)
check("the menu bar has a Dosyalar menu with the file transfer entry", files_menu is not None and len([a for a in files_menu.actions() if not a.isSeparator()]) == 3, str(menu_titles))
[a for a in files_menu.actions() if not a.isSeparator()][0].trigger()
pause(0.5)
tw = brain.transfer._window
check("the entry opens the file window", tw is not None and tw.isVisible())
brain.transfer.set_devices(devices)
pause(0.3)
offered = {tw.left.combo.itemText(i) for i in range(tw.left.combo.count())} | {tw.right.combo.itemText(i) for i in range(tw.right.combo.count())}
check("both phones are listed beside this computer (each side leaves out what the other shows, so together they offer all)", offered == {"Bu bilgisayar"} | {d.title for d in devices}, str(offered))

work = Path(tempfile.mkdtemp(prefix="kasa_ui_"))
(work / "a").mkdir()
(work / "a" / "one.txt").write_bytes(b"one\n" * 1000)
(work / "a" / "two.bin").write_bytes(os.urandom(2_000_000))
big = work / "big.bin"
with open(big, "wb") as f:
    for _ in range(200):
        f.write(os.urandom(1 << 20))
rd = f"/sdcard/Download/kasa_ui_test_{os.getpid()}"
adb.run(["shell", f"mkdir -p '{rd}'"], serials[0])
left, right = tw.left, tw.right
left.choose("pc", str(work))
right.choose(serials[0], rd)
pause(1.5)
check("the left side shows this computer's folder, the right side phone A's", left.list.topLevelItemCount() == 2 and right.key == serials[0])
check("each arrow names where it sends (phone, computer)", tw.to_right.text() != "" and "Telefon" in tw.to_right.text() or "phone" in tw.to_right.text().lower(), tw.to_right.text())


_moving = {"on": False}


def keep_the_picture_moving():
    """The pictures must really change while they are counted: the program sends each phone the touches of a slow horizontal drag on its home screen, over and over, as a mouse would.
    (The first version of this test sent `adb shell input swipe` from a thread: every swipe went through the very adb server the copy was using, so a busy server meant fewer swipes, less
    movement and fewer pictures, which looked like a slower mirror and was a slower test.)"""
    from PySide6.QtCore import QTimer
    state = {d.serial: -1 for d in devices}
    timers = []

    def tick(serial):
        link = brain._phones[serial][0]
        w, h = link.native_size
        if not w or not _moving["on"]:
            return
        n = state[serial]
        if n == -1:
            link.send_touch(0, int(w * 0.25), int(h * 0.5), w, h)
        elif n < 40:
            link.send_touch(2, int(w * (0.25 + 0.5 * n / 40)), int(h * 0.5), w, h)
        else:
            link.send_touch(1, int(w * 0.75), int(h * 0.5), w, h)
            n = -2
        state[serial] = n + 1

    for d in devices:
        brain._phones[d.serial][0].tap_key(3)                        # HOME
        t = QTimer()
        t.setInterval(16)
        t.timeout.connect(lambda s=d.serial: tick(s))
        t.start()
        timers.append(t)
    _moving["timers"] = timers


def fps_during(action, seconds_min=4):
    """Pictures per second of both phones before and during the action (the action must take a while)."""
    _moving["on"] = True
    keep_the_picture_moving()
    pause(1)
    base0 = dict(frames)
    pause(4)
    base = {s: (frames[s] - base0[s]) / 4 for s in frames}
    start = dict(frames)
    t0 = time.time()
    action()
    wait(lambda: tw._job is None, 180)
    _moving["on"] = False
    for t_ in _moving.get("timers", []):
        t_.stop()
    dt = time.time() - t0
    return base, {s: (frames[s] - start[s]) / dt for s in frames}, dt


# ---- PC -> phone A with the button, while both phones are mirrored
def copy_all_left():
    left.list.selectAll()
    tw.to_right.click()


base, during, dt = fps_during(copy_all_left)
print(f"      pictures per second  before {base}  during {during}  ({dt:.1f} s)")
check("PC -> phone copy from the window finished", "xfer.err" not in tw.result.text() and tw.result.text() != "", tw.result.text())
check("mirroring went on during the copy (both phones kept moving)", all(during[s] > 0.5 * max(base[s], 1) for s in during), f"{base} {during}")
check("the files are on the phone", adb.run(["shell", f"ls '{rd}/a'"], serials[0]).stdout.splitlines() == ["one.txt", "two.bin"])

# ---- the same names again: the user is asked, 'keep both' is the answer
asked = []


def answer_conflict():
    for w in QApplication.topLevelWidgets():
        if isinstance(w, ConflictDialog) and w.isVisible():
            asked.append(w)
            w.all.setChecked(True)
            w.findChildren(QPushButton)[1].click()                  # (Replace, Keep both, Skip: the second)
            return
    QTimer.singleShot(100, answer_conflict)


QTimer.singleShot(200, answer_conflict)
left.show_folder(str(work))
pause(1)
left.list.selectAll()
tw.to_right.click()
wait(lambda: tw._job is None, 60)
names = sorted(adb.run(["shell", f"ls '{rd}'"], serials[0]).stdout.splitlines())
names_a = sorted(adb.run(["shell", f"ls '{rd}/a'"], serials[0]).stdout.splitlines())
check("the same names: the dialog was shown (once: for all that follow)", len(asked) == 1)
check("'keep both' made the second names and nothing was replaced", "big (2).bin" in names and "big.bin" in names and "one (2).txt" in names_a and "one.txt" in names_a, str(names) + str(names_a))

# ---- a drop on the right side (what dragging does): files of the left side
right.show_folder(rd)
pause(1)
md = QMimeData()
import json
import shutil
big2 = work / "big2.bin"
shutil.copy(big, big2)
md.setData(MIME, json.dumps({"key": "pc", "paths": [str(big2)]}).encode("utf-8"))
ev = QDropEvent(QPointF(30, 60), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
right.list.dropEvent(ev)
pause(0.5)
check("a drop on a side starts the copy there", tw._job is not None)
tw._cancel()
wait(lambda: tw._job is None, 60)
check("Cancel stops it and says nothing half-copied was kept", "Yarım" in tw.result.text() or "half" in tw.result.text(), tw.result.text())
left_over = [n for n in adb.run(["shell", f"ls -a '{rd}'"], serials[0]).stdout.splitlines() if n.endswith(".kasa-part") or n == "big2.bin"]
check("nothing of the cancelled copy is left on the phone", not left_over, str(left_over))

# ---- files dropped from Windows (urls)
md2 = QMimeData()
md2.setUrls([QUrl.fromLocalFile(str(work / "a" / "one.txt"))])
tw.result.setText("")
ev2 = QDropEvent(QPointF(30, 60), Qt.DropAction.CopyAction, md2, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
right.list.dropEvent(ev2)
wait(lambda: tw._job is None or tw.result.text() != "", 60)
pause(0.5)

# ---- phone A -> phone B and phone -> PC through the same window
rb = f"/sdcard/Download/kasa_ui_test_b_{os.getpid()}"
adb.run(["shell", f"mkdir -p '{rb}'"], serials[1])
left.choose(serials[1], rb)
right.choose(serials[0], rd)
pause(1)
right.list.selectAll()
tw.to_left.click()
wait(lambda: tw._job is None, 180)
left_names = sorted(adb.run(["shell", f"ls '{rb}'"], serials[1]).stdout.splitlines())
check("phone A -> phone B from the window (a folder with its files, and single files)", "a" in left_names and "one.txt" in left_names and "big.bin" in left_names, str(left_names)[:100])
back = work / "back"
back.mkdir()
left.choose("pc", str(back))
right.choose(serials[1], rb)
pause(1)
right.list.selectAll()
tw.to_left.click()
wait(lambda: tw._job is None, 120)
check("phone B -> PC from the window", (back / "a" / "two.bin").exists() and (back / "one.txt").exists(), str(list(back.glob("*"))))
check("the files that were copied are byte for byte the same", (back / "a" / "two.bin").read_bytes() == (work / "a" / "two.bin").read_bytes() and (back / "big.bin").stat().st_size == big.stat().st_size)

tw.grab().save(str(Path(os.environ.get("TEMP", ".")) / "kasa_transfer_window.png"))
for ph, path in ((serials[0], rd), (serials[1], rb)):
    adb.run(["shell", f"rm -rf '{path}'"], ph, timeout=30)
brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
