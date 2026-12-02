# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keyboard shortcuts against menu access keys, with REAL key presses on the real window (Alt+letter goes through
Windows, so a fake key event would hide a clash). The actions are listened to, their device effects are switched off.
python tools/shortcuttest.py <serial>"""
import ctypes
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402

os.environ["KASA_MIRROR_ADB"] = adb.find_adb() or ""
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa_shortcuts_")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402
from _rig import Rig
from kasamirror.ports import tr  # noqa: E402

serial = sys.argv[1]
user32 = ctypes.windll.user32
VK = {"ALT": 0x12, "SHIFT": 0x10, "ESC": 0x1B, "LEFT": 0x25, "RIGHT": 0x27, "F11": 0x7A}
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig()
app, win = rig.app, rig.window
win.move(700, 300)
win.resize(520, 700)
win.show()
device = next(d for d in adb.list_devices() if d.serial == serial)
tab = rig.open(device)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


pause(3)
user32.SetWindowPos(int(win.winId()), -1, 0, 0, 0, 0, 0x3)           # on top of everything
user32.keybd_event(VK["ALT"], 0, 0, 0)
user32.SetForegroundWindow(int(win.winId()))
user32.keybd_event(VK["ALT"], 0, 2, 0)
win.activateWindow()
tab.canvas.setFocus()
pause(0.8)
check("the window is the active one (needed for real key presses)", win.isActiveWindow())

# listen to every action of the tab; their real effects (rotating the device, screenshots, resizing) are switched off
hits = {}
for a, act in tab._items:
    act.triggered.disconnect()
    act.triggered.connect(lambda _c=False, name=tr(a.label): hits.__setitem__(name, hits.get(name, 0) + 1))


def key(vk, *mods):
    ext = 0x1 if vk in (VK["LEFT"], VK["RIGHT"]) else 0       # arrows are 'extended' keys
    for m in mods:
        user32.keybd_event(VK[m] if isinstance(m, str) else m, 0, 0, 0)
    user32.keybd_event(vk, 0, ext, 0)
    user32.keybd_event(vk, 0, ext | 2, 0)
    for m in reversed(mods):
        user32.keybd_event(VK[m] if isinstance(m, str) else m, 0, 2, 0)
    pause(0.5)


def popup_title():
    p = QApplication.activePopupWidget()
    return p.title().replace("&", "") if isinstance(p, QMenu) else ""


def close_popups():
    for _ in range(3):
        if QApplication.activePopupWidget() is not None:
            key(VK["ESC"])
    pause(0.3)


# ---- every action shortcut must run exactly its action and must not open a menu
shortcuts = {"Alt+F": ("Ekrana sığdır", ord("F")), "Alt+G": ("Sıfırla", ord("G")), "Alt+L": ("Pencere oranını kilitle", ord("L")),
             "Alt+P": ("Ekran görüntüsü al", ord("P")), "Alt+S": ("Bölge görüntüsü al", ord("S"))}
for name, (label, vk) in shortcuts.items():
    hits.clear()
    key(vk, "ALT")
    menu = popup_title()
    check(f"{name} runs '{label}' and opens no menu", hits.get(label) == 1 and not menu, f"hits={dict(hits)} menu='{menu}'")
    close_popups()
for name, vk, mods, label in (("Alt+Left", VK["LEFT"], ("ALT",), "Cihazı sola döndür"), ("Alt+Right", VK["RIGHT"], ("ALT",), "Cihazı sağa döndür"),
                              ("Alt+Shift+Left", VK["LEFT"], ("ALT", "SHIFT"), "Yalnız görüntüyü sola döndür"),
                              ("Alt+Shift+Right", VK["RIGHT"], ("ALT", "SHIFT"), "Yalnız görüntüyü sağa döndür")):
    hits.clear()
    key(vk, *mods)
    check(f"{name} runs '{label}'", hits.get(label) == 1, f"hits={dict(hits)}")
    close_popups()

# ---- menu access keys: the menu bar must still be reachable from the keyboard, each letter once
bar = [a.text() for a in win.menuBar().actions()]
letters = {}
for text in bar:
    i = text.find("&")
    if i >= 0:
        letters.setdefault(text[i + 1].upper(), []).append(text.replace("&", ""))
check("every menu has its own access key", len(letters) == len(bar) and all(len(v) == 1 for v in letters.values()), str(letters))
shortcut_letters = {"F", "G", "L", "P", "S"}
check("no menu access key equals the letter of an Alt+letter shortcut", not (set(letters) & shortcut_letters), str(sorted(set(letters) & shortcut_letters)))
for letter, (title,) in letters.items():
    hits.clear()
    key(ord(letter), "ALT")
    opened = popup_title()
    check(f"Alt+{letter} opens the '{title}' menu (and runs no action)", opened == title and not hits, f"opened='{opened}' hits={dict(hits)}")
    close_popups()

rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
