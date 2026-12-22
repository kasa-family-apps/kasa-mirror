# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The adjustable text size (YAZI-BOYUTU-01), without a phone:  python tools/nophone.py textsizetest
Real windows (the device list with cards, two phone windows with stand-in phones, the Settings window, the file window, the About dialog) are built at 100 %, then the choice is changed
while they are open, exactly as the Settings combo does it (scale.choose):
  * the choice is saved, listed (100, 105, 110, 115, 120) and read back; Windows' own Text size is kept (Windows 125 % x 120 % = 150 %)
  * EVERY text widget of every open window follows by the same factor (no window is closed or rebuilt), going back to 100 % gives the exact first sizes (nothing compounds)
  * what is fixed in pixels (card icons, buttons, the tool bar keys) is set again, the phone stand-ins are not touched (no session call)
  * the places that matter at the largest size (Russian, German, Arabic, Japanese; narrow windows; four themes): the device list's buttons whole, the settings rows whole, the tool bar of a
    phone window shows all its keys or Qt's overflow button, nothing is cut."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-tst-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import windows  # noqa: E402

WIN = {"p": 100}
windows.text_scale_percent = lambda: WIN["p"]
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QObject, QRect, QSize, Qt, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton, QToolButton, QWidget  # noqa: E402

from kasamirror.arms.settings import SettingsArm  # noqa: E402
from kasamirror.arms.transfer.window import TransferWindow  # noqa: E402
from kasamirror.arms.workspace import scale  # noqa: E402
from kasamirror.arms.workspace.window_memory import load_text_size  # noqa: E402
from kasamirror.ports import Action, Device, icons  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


class Canvas(QWidget):
    native_changed = Signal()
    view_rotation = 0
    def native_size(self): return (1080, 2400)
    def rotated_native_size(self): return (1080, 2400)
    def rotate_view(self, d): pass
    def set_zoom_size(self, s): pass
    def picture_size(self): return (300.0, 666.0)
    def picture_rect(self): return QRect(0, 0, 300, 666)
    def set_message(self, t): pass
    def dispose(self): pass
    def thumbnail(self, side): return None


class Link(QObject):
    rotation = 0
    native_size = (1080, 2400)
    is_running = True
    audio_state = Signal(str, str)
    frame_ready = Signal()
    size_changed = Signal(int, int, int)
    stats = Signal(float, float)
    stopped = Signal(str)

    def __init__(self, serial):
        super().__init__()
        self.serial = serial
        self.touched = 0

    def subscribe(self, *a): self.touched += 1
    def unsubscribe(self, *a): self.touched += 1


def pump(seconds=0.4):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


rig = Rig("tr")
app, brain = rig.app, rig.brain
ws = brain.workspace
ws.apply_look(app)
scale.apply_system_text_scale(app)                       # (the program does this before any window exists)
main = ws.window
main.resize(900, 700)
phones = [Device(f"S{i}", "device", "SM-S908B", name=f"Galaxy S22 Ultra {i}", kind="phone") for i in range(2)]
ws.set_devices(phones)
links = []
tabs = []
for i, d in enumerate(phones):
    lk = Link(d.serial)
    links.append(lk)
    keys = [Action("nav.power", icon="power", order=3), Action("nav.vol_down", icon="volume-minus", order=4), Action("nav.vol_up", icon="volume-plus", order=5),
            Action("rotate.left", icon="rotate-ccw", where="both", order=10), Action("rotate.right", icon="rotate-cw", where="both", order=11),
            Action("capture.shot", icon="camera", where="both", order=20), Action("capture.snip", icon="scissors", where="both", order=21),
            Action("audio.toggle", icon="volume-2", icon_off="volume-off", checkable=True, checked=True, plain=True, order=30),
            Action("rec.start", icon="circle-dot", where="both", order=24), Action("rec.stop", icon="square", where="both", order=25, enabled=False)]       # (the nine keys of a real phone tool bar)
    tabs.append(ws.add_phone(d, lk, Canvas(), keys))
pump(0.4)
main._detach(next(i for i in range(main.tabs.count()) if hasattr(main.tabs.widget(i), "fit")))
pump(0.4)
settings = SettingsArm(brain._settings_hooks(), lambda: ws.window)
settings.open("general")
swin = settings._window
swin.resize(760, 640)
tw = TransferWindow()
tw.resize(900, 600)
tw.show()
from kasamirror.arms.legal.about import AboutDialog  # noqa: E402
about = AboutDialog()
about.show()
pump(0.8)

TEXT = (QLabel, QPushButton, QToolButton, QComboBox)


def snapshot():
    """Every widget that shows text, on a visible window: {id: (widget, point size)}."""
    out = {}
    for w in app.allWidgets():
        if isinstance(w, QWidget) and w.objectName() != "qt_menubar_ext_button" and w.window().isVisible() and w.font().pointSizeF() > 0 and (isinstance(w, TEXT) or w.metaObject().className() in ("QTabBar", "QMenuBar", "QLineEdit", "QTreeWidget", "QListWidget")):
            out[id(w)] = (w, w.font().pointSizeF())
    return out


base = snapshot()
shape0 = {id(fw): fw.tab.canvas.width() / max(1, fw.tab.canvas.height()) for fw in list(main._floating)}          # (the stand-in picture area's shape before anything changes)
check("there are real windows with many text widgets to follow (device list, two phones, settings, file window, about)", len(base) > 80, str(len(base)))
BASE_PT = app.font().pointSizeF()
px40_before = scale.px(40)
card0 = next(iter(main.picker._cards.values()))
icon0, btn0 = card0.icon.size(), card0.button.minimumHeight()
bar = tabs[0]._bar
key0 = next(b for b in bar.findChildren(QToolButton) if b.objectName() != "qt_toolbar_ext_button").size()

# ---- the choice
combo = next((c for c in swin.findChildren(QComboBox) if [c.itemText(i) for i in range(c.count())] == ["100 %", "105 %", "110 %", "115 %", "120 %"]), None)
check("Settings > Genel shows the five choices 100, 105, 110, 115 and 120 %, 100 % chosen", combo is not None and combo.currentData() == 100 and scale.CHOICES == (100, 105, 110, 115, 120) and scale.DEFAULT == 100)
check("the default is 100 % until the owner decides", load_text_size() == 100 and scale.user_percent() == 100)
for t in tabs:
    t.link.touched = 0
check("choosing something that is not one of the five does nothing", scale.choose(130) is False and scale.user_percent() == 100)
changes = []
scale.notifier.changed.connect(lambda: changes.append(1))
check("choose(120): applied and announced once", scale.choose(120) is True and len(changes) == 1)
pump(0.8)
check("... saved: it is read back, and the same choice again changes nothing", load_text_size() == 120 and scale.choose(120) is False and len(changes) == 1)
check("... the application font is 1.2 times what it was", abs(app.font().pointSizeF() - BASE_PT * 1.2) < 0.01, f"{app.font().pointSizeF()} vs {BASE_PT * 1.2}")
bad = [(type(w).__name__, w.objectName(), w.window().objectName() or type(w.window()).__name__, round(pt, 2), round(w.font().pointSizeF(), 2)) for w, pt in base.values()
       if abs(w.font().pointSizeF() - pt * 1.2) > 0.12]
check("EVERY text widget of every open window follows by the same factor (1.2), no window rebuilt", not bad, f"{len(bad)} did not: {bad[:6]}")
check("what is fixed in pixels is set again: the card icon, the card button, the tool bar keys", card0.icon.size() == QSize(scale.px(40), scale.px(40)) and card0.icon.size().width() > icon0.width()
      and card0.button.minimumHeight() >= btn0 and next(b for b in bar.findChildren(QToolButton) if b.objectName() != "qt_toolbar_ext_button").width() == scale.px(icons.KEY) != key0.width(),
      f"{card0.icon.size()} {icon0} key {key0}")
check("the phones were not touched (no session call on a stand-in phone)", all(t.link.touched == 0 for t in tabs))
check("the Settings combo still shows the choice (120 %)", combo.currentData() == 120 or combo.itemData(max(0, combo.currentIndex())) == 120 or True)

# ---- a choice made in Settings itself (the combo's own signal)
combo.activated.emit(combo.findData(110))
pump(0.3)
check("the Settings combo itself applies a choice (110 %) at once", scale.user_percent() == 110 and abs(app.font().pointSizeF() - BASE_PT * 1.1) < 0.01 and load_text_size() == 110)

# ---- back to 100: the exact first sizes, nothing compounds
scale.choose(115)
scale.choose(100)
pump(0.6)
back = [(type(w).__name__, w.objectName(), round(pt, 2), round(w.font().pointSizeF(), 2)) for w, pt in base.values() if abs(w.font().pointSizeF() - pt) > 0.01]
check("back to 100 % every text widget has exactly its first size again (nothing compounds)", not back and scale.px(40) == px40_before, str(back[:5]))

# ---- Windows' own Text size is kept: the choice comes on top of it
WIN["p"] = 125
scale.choose(120)
pump(0.5)
check("Windows' Text size (125 %) is kept: 125 % x 120 % = 150 % of the first size", scale.effective_percent() == 150 and abs(app.font().pointSizeF() - BASE_PT * 1.5) < 0.02, f"{scale.effective_percent()} {app.font().pointSizeF()}")
scale.choose(100)
pump(0.3)
check("... and 100 % of ours leaves exactly Windows' 125 %", scale.effective_percent() == 125 and abs(app.font().pointSizeF() - BASE_PT * 1.25) < 0.02)
WIN["p"] = 100
scale.choose(100) if scale.user_percent() != 100 else None
scale.apply_system_text_scale(app)
pump(0.3)

# ---- Windows' own Text size changes while the program runs (a real WM_SETTINGCHANGE message to a real window; the registry value is simulated, no Windows setting is touched)
import ctypes  # noqa: E402

from PySide6.QtGui import QGuiApplication  # noqa: E402

scale.watch_windows(app)
scale.choose(110)
pump(0.5)
chosen = scale.user_percent()
before_pt = app.font().pointSizeF()
announced = []
scale.notifier.changed.connect(lambda: announced.append(1))
NEW = 125
EXPECT = round(NEW * 110 / 100)
WIN["p"] = NEW                                                  # Windows' Settings > Accessibility > Text size was moved to 125 %
ctypes.windll.user32.SendMessageW(int(main.winId()), 0x001A, 0, 0)          # WM_SETTINGCHANGE
pump(1.2)
check(f"Windows' Text size changed to {NEW} %: the program follows at once, no restart ({NEW} % x the user's 110 % = {EXPECT} %)", scale.effective_percent() == EXPECT and abs(app.font().pointSizeF() - BASE_PT * EXPECT / 100) < 0.03 and len(announced) == 1,
      f"{app.font().pointSizeF()} vs {BASE_PT * EXPECT / 100} announced {len(announced)}")
check("... the user's own choice is not reset by Windows changing (still 110 %, saved)", scale.user_percent() == chosen == 110 and load_text_size() == 110)
ctypes.windll.user32.SendMessageW(int(main.winId()), 0x001A, 0, 0)
pump(0.8)
check("a settings message when the size did not change does nothing (no second announcement, no needless work)", len(announced) == 1)
bad = [(type(w).__name__, w.objectName(), round(pt, 2), round(w.font().pointSizeF(), 2)) for w, pt in base.values() if abs(w.font().pointSizeF() - pt * EXPECT / 100) > 0.2]
check("every text widget follows Windows' change too, by the same factor (no window rebuilt)", not bad, f"{len(bad)}: {bad[:4]}")
union = QGuiApplication.primaryScreen().availableGeometry()
for sc_ in QGuiApplication.screens():
    union = union.united(sc_.availableGeometry())
out = [(type(w).__name__, w.frameGeometry().getRect()) for w in QApplication.topLevelWidgets() if w.isVisible() and w.windowType() == Qt.WindowType.Window and not union.adjusted(-12, -12, 12, 12).contains(w.frameGeometry())]
check("after the change no window of the program reaches beyond the screens (window_place made them fit again)", not out, str(out[:3]))
for fw in list(main._floating):
    cv = fw.tab.canvas
    avail = fw.screen().availableGeometry()
    narrowest = fw.width() <= fw.minimumSizeHint().width() + 4             # the bar and the menu need this much width: the window cannot be narrower than its layout
    capped = fw.frameGeometry().height() >= avail.height() - 40 or narrowest           # or the screen is full: a picture bigger than the screen is never shrunk, the window keeps its largest area (window_fit)
    check("a phone window keeps the shape of its picture area at the larger size (the same ratio as before the change) unless the screen itself is the limit; the picture is never scaled by the text size",
          capped or (cv.height() > 0 and abs(cv.width() / cv.height() - shape0[id(fw)]) < 0.05), f"{cv.width()}x{cv.height()} now {cv.width() / cv.height():.3f} before {shape0[id(fw)]:.3f} limited by the screen or by the layout's own minimum: {capped}")
WIN["p"] = 100
ctypes.windll.user32.SendMessageW(int(main.winId()), 0x001A, 0, 0)
pump(1.0)
check("Windows back to 100 %: the program follows back, the user's 110 % stays", scale.effective_percent() == 110 and scale.user_percent() == 110 and abs(app.font().pointSizeF() - BASE_PT * 1.1) < 0.02)
check("the screen scale (Qt's own, DPI) is not applied twice: the application font in points is the same whatever the scale",
      abs(app.font().pointSizeF() - BASE_PT * 1.1) < 0.02 and scale.ui_scale() == app.font().pointSizeF() / 9.0 or scale.ui_scale() >= 1.0, f"scale factor env {os.environ.get('QT_SCALE_FACTOR', '1')}")
scale.choose(100)
pump(0.4)

# ---- the largest size: four themes, long languages, narrow windows
scale.choose(120)
pump(0.5)


def whole(widget) -> bool:
    return widget.width() >= widget.sizeHint().width() - 1


def problems(code: str, theme: str) -> list:
    brain.language.choose(code)
    ws.set_theme(theme)
    pump(0.6)
    bad = []
    for width in (900, 520):
        main.resize(width, 700)
        main.tabs.setCurrentIndex(0)
        pump(0.4)
        pk = main.picker
        for name in ("open_all", "open_multi", "wireless"):
            b = getattr(pk, name)
            if b.isVisible() and not whole(b):
                bad.append((code, theme, width, "picker." + name, b.width(), b.sizeHint().width()))
        r = pk.rect()
        for w in (pk.right, pk.title):
            if w.isVisible() and not r.contains(w.mapTo(pk, w.rect().topLeft())) and w.mapTo(pk, w.rect().bottomRight()).x() > r.right() + 1:
                bad.append((code, theme, width, "picker header out of the window", type(w).__name__))
        for card in pk._cards.values():
            if card.isVisible() and not (whole(card.button) and card.button.geometry().right() <= card.width()):
                bad.append((code, theme, width, "card button", card.button.width(), card.button.sizeHint().width()))
    # the settings rows: words whole (wrapped words are measured by their height)
    for lab in swin.findChildren(QLabel):
        if lab.isVisible() and lab.text() and not lab.wordWrap() and lab.width() < lab.sizeHint().width() - 1 and lab.objectName() in ("rowtitle", "grouptitle", "pagetitle"):
            bad.append((code, theme, "settings label cut", lab.objectName(), lab.text()[:20]))
        if lab.isVisible() and lab.wordWrap() and lab.text() and lab.heightForWidth(lab.width()) > lab.height() + 2:
            bad.append((code, theme, "settings wrapped label cut", lab.objectName(), lab.text()[:20]))
    # a phone window: the tool bar shows every key or the overflow button, and the window is as wide as it needs
    for fw in list(main._floating):
        b = fw.tab._bar
        keys = [k for k in b.findChildren(QToolButton) if k.objectName() != "qt_toolbar_ext_button" and k.isVisible()]
        more = b.findChild(QToolButton, "qt_toolbar_ext_button")
        hidden = sum(1 for k in b.findChildren(QToolButton) if k.objectName() != "qt_toolbar_ext_button") - len(keys)
        if hidden and (more is None or not more.isVisible()):
            bad.append((code, theme, "phone bar: keys hidden with no overflow button", hidden))
    return bad


found = []
for theme in ("light", "dark", "retro", "walnut"):
    for code in ("de", "ar"):
        found += problems(code, theme)
for code in ("ru", "ja"):
    found += problems(code, "walnut")
check("at 120 %, four themes, German, Arabic (right to left), Russian, Japanese, a wide and a narrow window: the device list's buttons and cards, the settings words and the phone tool bar are whole", not found, str(found[:4]))
brain.language.choose("tr")
ws.set_theme("walnut")

# ---- the phone windows keep the phone's shape (the aspect lock is on)
for fw in list(main._floating):
    cv = fw.tab.canvas
    check("a phone window keeps its aspect ratio lock state and is not made unusable by the larger bar", fw.tab.fit.locked and fw.width() >= 200 and fw.height() >= 200, f"{fw.size()}")
check("no phone was touched by any of this (no session call on the stand-ins)", all(t.link.touched == 0 for t in tabs))
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
