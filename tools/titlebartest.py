# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The strip the window is dragged by (native title bar) must follow the chosen theme, also when it differs from Windows.
Looks at real screen pixels of the real window; uses a temporary settings folder."""
import ctypes
import ctypes.wintypes as w
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa_titlebar_")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import ImageGrab  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402

rig = Rig()
app, win, ws = rig.app, rig.window, rig.brain.workspace
ws.apply_look(app)
look = ws.look
win.resize(520, 400)
win.move(700, 300)
win.show()
win.raise_()
win.activateWindow()
user32 = ctypes.windll.user32
fails = []


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def dwm_dark_flag() -> int:
    v = ctypes.c_int(-1)
    ctypes.windll.dwmapi.DwmGetWindowAttribute(int(win.winId()), 20, ctypes.byref(v), 4)     # DWMWA_USE_IMMERSIVE_DARK_MODE
    return v.value


def bar_lightness():
    hwnd = int(win.winId())
    r = w.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    width = r.right - r.left
    img = ImageGrab.grab((r.left + width // 3, r.top + 10, r.left + 2 * width // 3, r.top + 11)).convert("L")          # a strip across the middle third: the MEDIAN, so that a letter of the title never decides
    values = sorted(img.getdata())
    return values[len(values) // 2]


HWND_TOPMOST, SWP_NOMOVE, SWP_NOSIZE = -1, 0x2, 0x1
user32.SetWindowPos(int(win.winId()), HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)   # nothing may cover the bar while we look
pause(1.0)
windows_dark = app.styleHints().colorScheme() == Qt.ColorScheme.Dark
print("Windows is currently:", "dark" if windows_dark else "light")
results = {}
flags = {}
for mode in (theme.LIGHT, theme.DARK, theme.SYSTEM):
    look.choose(mode)
    pause(1.2)
    results[mode] = bar_lightness()
    want_light = mode == theme.LIGHT or (mode == theme.SYSTEM and not windows_dark)
    for _ in range(30):                                                  # Windows repaints the bar with a short fade (and a busy PC makes it longer): look again until it has settled
        settled = results[mode] > 170 if want_light else results[mode] < 90
        if settled:
            break
        pause(0.4)
        results[mode] = bar_lightness()
    flags[mode] = dwm_dark_flag()
    print(f"  mode {mode:<6} -> Windows dark-frame flag {flags[mode]}, title bar grey level {results[mode]}")
ok_light = results[theme.LIGHT] > 170 and flags[theme.LIGHT] == 0
ok_dark = results[theme.DARK] < 90 and flags[theme.DARK] == 1
ok_system = ((results[theme.SYSTEM] < 90 and flags[theme.SYSTEM] == 1) if windows_dark
             else (results[theme.SYSTEM] > 170 and flags[theme.SYSTEM] == 0))
for name, ok in (("Açık: bar is light (also on a dark Windows)", ok_light), ("Koyu: bar is dark (also on a light Windows)", ok_dark),
                 ("Windows ayarını kullan: bar follows Windows", ok_system)):
    print(("OK    " if ok else "FAIL  ") + name)
    if not ok:
        fails.append(name)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED")
sys.exit(1 if fails else 0)
