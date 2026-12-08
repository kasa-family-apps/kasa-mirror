# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The main window's sizes with the five menus (no phone):  python tools/menuwindowtest.py [folder for pictures]
The first window, the smallest one and a wide one, in the 15 languages and at the text sizes; a saved size is kept; a phone's tab is not held to the list's minimum.
Set QT_SCALE_FACTOR before running to try a Windows display scale."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtCore import QPoint, QRect, QSize, Qt  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import window_layout as wl  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

rig = Rig()
app, brain, win = rig.app, rig.brain, rig.window
brain.workspace.apply_look(app)
fails = []
pictures = Path(sys.argv[1]) if len(sys.argv) > 1 else None
CODES = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(seconds=0.15):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


big = QRect(0, 0, 2560, 1400)
check("first window: 680 x 950 where the screen has room", wl.start_size(big) == QSize(680, 950))
small = QRect(0, 0, 1366, 728)
check("first window on a small screen stays inside its free area", wl.start_size(small).height() <= small.height() - 2 * wl.MARGIN - wl.TITLE_ROOM and wl.start_size(small).width() == 680, str(wl.start_size(small)))
tiny = QRect(0, 0, 400, 500)
check("the smallest size never asks for more than a screen has", wl.list_minimum(tiny, 900).width() <= tiny.width() and wl.list_minimum(tiny, 900).height() <= tiny.height())

brain.workspace.set_devices([Device(f"SIZEPHONE{i}", "device", "SM-X", name=f"Telefon {i}") for i in range(5)])
pump(0.4)
free = win.screen().availableGeometry()
print(f"      screen free area {free.width()} x {free.height()}, scale {win.devicePixelRatioF()}")


def cut_report(tag):
    """What would be lost: a menu title outside the bar, the agents field outside the window or squeezed."""
    bad = []
    bar, picker = win.menuBar(), win.picker
    outside = [a.text() for a in bar.actions() if not bar.rect().contains(bar.actionGeometry(a))]
    if outside:
        bad.append((tag, "menu titles", outside))
    field = picker.agents
    if not field.isVisible() or not picker.rect().contains(QRect(field.mapTo(picker, QPoint(0, 0)), field.size())):
        bad.append((tag, "agents field outside"))
    need = field.layout().heightForWidth(field.width()) if field.layout().hasHeightForWidth() else field.minimumSizeHint().height()
    if field.height() < need - 2:
        bad.append((tag, "agents field squeezed", field.size().toTuple(), need))
    one = picker.list.item(0).sizeHint().height()
    if picker.list.viewport().height() < one:
        bad.append((tag, "no room for a whole device card", picker.list.viewport().height(), one))
    if picker.width() < picker.minimumSizeHint().width():
        bad.append((tag, "page narrower than it needs", picker.width(), picker.minimumSizeHint().width()))
    return bad


for percent in brain.workspace.text_size_choices()[::2]:
    brain.workspace.set_text_size(percent)
    problems, sizes = [], []
    for code in CODES:
        brain.language.choose(code)
        pump()
        for tag, (w, h) in (("first", (680, 950)), ("smallest", (10, 10)), ("wide", (1400, 900))):
            win.resize(min(w, free.width() - 48), min(h, free.height() - 48))
            pump(0.25)
            if tag == "smallest":
                win.resize(10, 10)
                pump(0.25)
            problems += cut_report(f"{code} {tag} {win.width()}x{win.height()}")
            if tag == "smallest":
                sizes.append((win.width(), win.height()))
            if pictures is not None and percent == 100 and tag == "smallest" and code in ("tr", "ar", "id"):
                win.grab().save(str(pictures / f"small_{code}.png"))
    check(f"text size {percent} %: nothing is cut in 15 languages at the first, smallest and wide size", not problems, str(problems[:5]))
    print(f"      smallest window at {percent} %: widths {min(s[0] for s in sizes)}-{max(s[0] for s in sizes)}, heights {min(s[1] for s in sizes)}-{max(s[1] for s in sizes)}")
brain.workspace.set_text_size(100)
brain.language.choose("tr")
pump(0.3)

other = QWidget()
index = win.tabs.addTab(other, "x")
win.tabs.setCurrentIndex(index)
pump()
win.resize(320, 700)
pump()
check("with something else than the device list in front the window is free to be narrow", win.width() < 430, str(win.width()))
bar = win.menuBar()
shown = [a for a in bar.actions() if bar.rect().contains(bar.actionGeometry(a))]
extra = [c for c in bar.children() if c.objectName() == "qt_menubar_ext_button" and c.isVisible()]
check("narrow phone view: every menu is still reachable (all titles fit, or the bar offers the rest)", len(shown) == len(bar.actions()) or bool(extra), f"{len(shown)} of {len(bar.actions())} titles, extension {bool(extra)}")
win.tabs.setCurrentIndex(0)
pump(0.3)
check("back on the device list the window takes its minimum width again", win.width() >= 430, str(win.width()))

from kasamirror.arms.workspace.window_memory import WindowMemory  # noqa: E402

WindowMemory.save_main(QPoint(60, 40), win.screen().name(), QSize(600, 700), False)
check("a size the user already has is kept", WindowMemory.load_main()["size"] == QSize(600, 700))

if pictures is not None:
    for mode in ("walnut", "retro", "light", "dark"):
        brain.workspace.set_theme(mode)
        win.resize(680, min(950, free.height() - 60))
        pump(0.3)
        for key in ("view", "device", "settings"):
            menu = win._menus.menus[key]
            menu.popup(win.mapToGlobal(QPoint(0, 40)))
            pump(0.2)
            menu.grab().save(str(pictures / f"menu_{mode}_{key}.png"))
            menu.hide()
        win.grab().save(str(pictures / f"window_{mode}.png"))

print(("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}"))
rig.brain.shutdown()
sys.exit(1 if fails else 0)
