# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The empty multi view (COKLU-GORUNUM-BOS-01):  python tools/multiemptytest.py   (stand-in phones, no phone)
A centred KEIS symbol, the name of the view and one line that follows the state: no device yet / 1 device in a window of its own / X devices in windows of their own; with windows of their own a second
line (they can be brought here). Nothing about USB, QR or ways of connecting. The count follows the windows by itself, and the whole note goes away while the view holds a phone.
Four themes, 15 languages, five text sizes, a narrow window, right to left."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-empty-")
from PySide6.QtCore import QObject, QRect, Qt, Signal
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm

IconsArm()
from kasamirror.arms.language import catalog
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.ports import Device, texts

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.08):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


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

    def subscribe(self, *a): pass
    def unsubscribe(self, *a): pass


state = {"lang": "tr"}
texts.install(lambda key, **v: catalog.load(state["lang"]).get(key, key).format(**v))
ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
win.resize(760, 640)
win.show()
tabs = [ws.add_phone(Device(f"S{i}", "device", "M", f"Phone {i}", 36, "phone"), Link(f"S{i}"), Canvas(), []) for i in range(3)]
pause(0.3)
win.set_multi(True)
pause(0.3)
multi = win.multi
note = multi._note
TR = catalog.load("tr")


def shown(w):
    return w.isVisibleTo(multi) and not w.isHidden()


# ---- nothing in the multi view yet: the three phones are in it now; take them out into windows one by one
check("with phones in the multi view the note is hidden", multi.count() == 3 and not note.isVisible())
for i in range(3):
    win._detach_from_multi if False else None
for serial in ("S0", "S1", "S2"):
    win._tear_cell(serial, win.mapToGlobal(win.rect().bottomRight()) + win.rect().bottomRight())     # each phone leaves the grid into a window of its own
    pause(0.4)
check("the three phones now have windows of their own and the grid is empty", len(win._floating) == 3 and multi.count() == 0)
check("the note is shown and names the state: three devices in separate windows", note.isVisibleTo(multi) and note.state.text() == "3 cihaz ayrı pencerelerde yansıtılıyor.", note.state.text())
check("the title is the name of the view and the second line offers to bring them here", note.title.text() == TR["multi.menu"] and note.sub.isVisibleTo(note) and note.sub.text() == "Cihazları buraya taşıyarak birlikte görüntüleyebilirsiniz.")
check("a KEIS symbol is shown (a picture, centred above the words)", note.icon.pixmap() is not None and not note.icon.pixmap().isNull() and abs(note.icon.mapTo(note, note.icon.rect().center()).x() - note.width() // 2) <= 3, str(note.icon.geometry()))
check("nothing about USB, QR or how to connect", all(w not in (note.title.text() + note.state.text() + note.sub.text()).upper() for w in ("USB", "QR", "KABLO", "BAĞLA")))
win._floating[0].close()
pause(0.5)
win._floating[0].close()
pause(0.5)
check("a window closed: the count follows by itself (1 device in a separate window)", len(win._floating) == 1 and note.state.text() == "1 cihaz ayrı pencerede yansıtılıyor.", note.state.text())
win._floating[0].close()
pause(0.5)
check("all windows closed: no device is mirrored yet, and the second line is gone", len(win._floating) == 0 and note.state.text() == "Henüz yansıtılan cihaz yok." and not note.sub.isVisibleTo(note), note.state.text())
# a phone joins the grid again
t9 = ws.add_phone(Device("S9", "device", "M", "Phone 9", 36, "phone"), Link("S9"), Canvas(), [])
win.tabs.removeTab(win.tabs.indexOf(t9))
multi.add_tab(t9)                                           # (what the program does when a phone is opened while the multi view is on)
pause(0.4)
win.tabs.setCurrentWidget(multi)
pause(0.3)
print("   multi.count", multi.count(), "note visible", note.isVisible(), "tabs", win.tabs.count(), flush=True)
check("the first phone joins the grid: the note goes away by itself", multi.count() >= 1 and not note.isVisibleTo(multi), f"count {multi.count()}")
win._close_in_multi("S9")
pause(0.4)
check("the grid is empty again: the note is back", multi.count() == 0 and note.isVisibleTo(multi))

# ---- looks: four themes, 15 languages, five text sizes, narrow, right to left
from kasamirror.arms.workspace import scale
for k in range(3):
    pass
win.tabs.setCurrentWidget(multi)
pause(0.3)
bad = []
for theme in ("walnut", "retro", "light", "dark"):
    ws.set_theme(theme)
    for code in ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"):
        state["lang"] = code
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if code == "ar" else Qt.LayoutDirection.LeftToRight)
        texts.changed.emit()
        for count in (0, 1, 2):
            note.set_windowed(count)
            for pct in ((100, 120) if code not in ("en", "de", "ar", "ja") else scale.CHOICES):
                scale.choose(pct)
                for width in (760, 300):
                    win.resize(width, 640)
                    pause(0.05)
                    tag = (theme, code, count, pct, width)
                    for lab in (note.title, note.state, note.sub):
                        if not lab.isVisibleTo(note):
                            continue
                        need = lab.heightForWidth(lab.width()) if lab.hasHeightForWidth() else lab.sizeHint().height()
                        if not lab.text() or lab.height() + 1 < need or lab.width() > note.width() + 1:
                            bad.append((tag, "cut or empty", lab.text()[:24], lab.height(), need))
                    if note.sub.isVisibleTo(note) != (count > 0):
                        bad.append((tag, "second line state"))
                    cx = note.icon.mapTo(note, note.icon.rect().center()).x()
                    if abs(cx - note.width() // 2) > 3:
                        bad.append((tag, "icon not centred", cx, note.width() // 2))
                    if count == 1 and code == "en" and note.state.text() != "1 device is being mirrored in a separate window.":
                        bad.append((tag, "wrong one-device text"))
scale.choose(100)
app.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
ws.set_theme("walnut")
state["lang"] = "tr"
texts.changed.emit()
note.set_windowed(0)
check("four themes, 15 languages, five text sizes, 0/1/2 windows, wide and narrow: every line whole, the second line only with windows, the symbol centred", not bad, str(bad[:3]))
# the catalogues: every language has the four lines, none is the English master, the count is kept
en = catalog.load("en")
miss, same, nocount = [], [], []
for code in ("tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"):
    c = catalog.load(code)
    for k in ("multi.state_none", "multi.state_one", "multi.state_many", "multi.move_hint"):
        if k not in c:
            miss.append((code, k))
        elif c[k] == en[k]:
            same.append((code, k))
    if "{count}" not in c.get("multi.state_many", ""):
        nocount.append(code)
check("all 15 languages have the four lines, none left in English, the count placeholder kept", not miss and not same and not nocount, str((miss[:2], same[:2], nocount)))
import ctypes  # noqa: E402
shots = Path(os.environ.get("MULTIEMPTY_SHOTS", ""))
if str(shots) not in ("", "."):
    shots.mkdir(parents=True, exist_ok=True)
    for theme in ("walnut", "light"):
        ws.set_theme(theme)
        for count in (0, 1, 3):
            note.set_windowed(count)
            win.resize(900, 640)
            pause(0.25)
            win.grab().save(str(shots / f"multi_empty_{theme}_{count}.png"))
check("the old long text about USB is gone from every language", all("multi.empty" not in catalog.load(c) for c in ("en", "tr", "de", "ar", "ja")))
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
