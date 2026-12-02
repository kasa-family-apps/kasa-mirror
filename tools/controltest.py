# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Control smoke test on one phone: key, touch (swipe) and text, each verified through adb."""
import re
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb, android_keys as keymap  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

serial = sys.argv[1]
app = QCoreApplication([])
session = PhoneLink(serial, max_fps=30)
session.start()


def sh(*args):
    return adb.run(["shell", *args], serial, timeout=20).stdout


def wait_frame(timeout=10):
    t = time.time() + timeout
    while time.time() < t:
        app.processEvents()
        f = session.take_frame()
        if f is not None:
            return f
        time.sleep(0.05)
    raise SystemExit("no frame")


def focus():
    m = re.search(r"mCurrentFocus=.*? (\S+)/(\S+?)[ }]", sh("dumpsys", "window"))
    return f"{m.group(1)}/{m.group(2)}" if m else "?"


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.02)


def diff(a, b):
    h = min(a.pixels.shape[0], b.pixels.shape[0])
    w = min(a.pixels.shape[1], b.pixels.shape[1])
    return float(np.abs(a.pixels[:h, :w].astype(int) - b.pixels[:h, :w].astype(int)).mean())


frame = wait_frame()
fw, fh = frame.native_w, frame.native_h
print(f"frame {fw}x{fh}, rotation {session.rotation}")

# 1) key: open Settings, then HOME through our control channel
sh("am", "start", "-a", "android.settings.SETTINGS")
pause(1.5)
before = focus()
session.tap_key(keymap.KEYCODE_HOME)
pause(1.2)
after = focus()
print(f"KEY  home: focus {before} -> {after}  {'OK' if before != after else 'FAILED'}")

# 2) touch: tap an item on the Settings home page, then swipe the list, both checked via the phone's own UI tree
def ui_nodes():
    sh("uiautomator", "dump", "/sdcard/km_ui.xml")
    xml = sh("cat", "/sdcard/km_ui.xml")
    nodes = []
    for m in re.finditer(r'<node[^>]*?\btext="([^"]*)"[^>]*?clickable="(true|false)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml):
        nodes.append((m.group(1), m.group(2) == "true", *map(int, m.groups()[2:])))
    return nodes


disp_w, disp_h = map(int, re.search(r"(\d+)x(\d+)", sh("wm", "size").split("Physical size:")[-1]).groups())


def tap_display(px, py):
    x, y = int(px * fw / disp_w), int(py * fh / disp_h)
    session.send_touch(0, x, y, fw, fh)
    pause(0.08)
    session.send_touch(1, x, y, fw, fh)


sh("am", "start", "-a", "android.settings.SETTINGS")
pause(1.5)
nodes = ui_nodes()
titles = [n for n in nodes if n[0] and n[3] > disp_h * 0.3 and n[5] < disp_h * 0.9]
if titles:
    name, _, l, t_, r, b = titles[0]
    f0 = focus()
    tap_display((l + r) / 2, (t_ + b) / 2)
    pause(1.5)
    f1 = focus()
    print(f"TOUCH tap '{name}': {f0.split('/')[-1]} -> {f1.split('/')[-1]}  {'OK' if f0 != f1 else 'FAILED'}")
    session.tap_key(keymap.KEYCODE_BACK)
    pause(1.0)
else:
    print("TOUCH tap: no clickable item found")

first_before = [n[0] for n in ui_nodes() if n[0]][:6]
x = fw // 2
session.send_touch(0, x, int(fh * 0.75), fw, fh)
for i in range(1, 21):
    session.send_touch(2, x, int(fh * (0.75 - 0.025 * i)), fw, fh)
    pause(0.025)
session.send_touch(1, x, int(fh * 0.25), fw, fh)
pause(1.2)
first_after = [n[0] for n in ui_nodes() if n[0]][:6]
print(f"TOUCH swipe: before {first_before[:3]} after {first_after[:3]}  {'OK' if first_before != first_after else 'FAILED'}")
sh("input", "keyevent", "KEYCODE_HOME")
# 3) text: contact editor, focus the first field by tapping it, type, read it back with uiautomator
sh("am", "start", "-a", "android.intent.action.INSERT", "-t", "vnd.android.cursor.dir/contact")
pause(2.0)


def dump():
    sh("uiautomator", "dump", "/sdcard/km_ui.xml")
    return sh("cat", "/sdcard/km_ui.xml")


xml = dump()
fields = re.findall(r'class="android.widget.EditText"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml)
print(f"TEXT editor fields found: {len(fields)}, focus {focus()}")
if fields:
    l, t, r, btm = map(int, fields[0])
    disp_w, disp_h = map(int, re.search(r"(\d+)x(\d+)", sh("wm", "size").split("Physical size:")[-1]).groups())
    # frame pixels = display pixels scaled to the encoded size
    cx, cy = (l + r) / 2 * fw / disp_w, (t + btm) / 2 * fh / disp_h
    session.send_touch(0, int(cx), int(cy), fw, fh)
    pause(0.08)
    session.send_touch(1, int(cx), int(cy), fw, fh)
    pause(1.0)
    session.send_text("Merhaba")
    pause(0.5)
    session.send_text(" şğüıöç ŞĞÜİÖÇ")
    pause(1.2)
    xml = dump()
    typed = re.findall(r'<node[^>]*?\btext="([^"]*)"[^>]*?class="android.widget.EditText"', xml)
    print("TEXT typed fields:", typed[:3])
    ok = any("Merhaba" in t and "şğüıöç" in t for t in typed)
    print("TEXT  ", "OK" if ok else "FAILED")
    wait_frame().image.save(str(Path(__file__).parent / "ui_control_text.png"))

# leave nothing behind: close the editor without saving
sh("input", "keyevent", "KEYCODE_HOME")
pause(0.5)
sh("am", "force-stop", "com.samsung.android.app.contacts")
sh("am", "force-stop", "com.android.contacts")
sh("rm", "-f", "/sdcard/km_ui.xml")
print("server log:", list(session.server_log)[-12:])
session.stop()
pause(0.5)
print("done")
