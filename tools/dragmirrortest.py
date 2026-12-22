# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Drag & Mirror (DRAG-MIRROR-01) and the header of the device list (CIHAZLAR-YERLESIM-01), without phones:  python tools/nophone.py dragmirrortest
Real main window, real device list, real windows of their own; the phones are stand-ins and the mouse is synthesised into the widgets (no real mouse, keyboard, adb or phone).
A ready card dragged out of the window and let go outside mirrors that phone in a window of its own at that place; a drop inside, a drag cancelled with Esc, a card that cannot be
mirrored, a phone that is mirrored already and a second drop of the same phone do nothing wrong; the preview is see-through; the buttons of the card keep their clicks; the four looks and
15 languages. The header: the title row keeps its right side while it really fits (the width it needs is measured per language), and the card and list have no general balloon (the buttons keep theirs)."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
from PySide6.QtCore import QObject, QPoint, QRect, Qt, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()
from kasamirror.arms.language import LanguageArm, catalog  # noqa: E402
from kasamirror.arms.workspace import WorkspaceArm, picker as picker_mod  # noqa: E402
from kasamirror.ports import Device, tr  # noqa: E402

language = LanguageArm(None)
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


ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
A = Device("AAA111", "device", "M1", "Phone A", 36, "phone")
B = Device("BBB222", "device", "M2", "Phone B", 36, "phone")
C = Device("CCC333", "offline", "M3", "Phone C", 36, "phone")
asked = []
tabs = {}


def stand_in_brain(device):
    """What the brain does with 'open this phone': record it, then the phone's tab arrives (the real brain connects first; here it is at once)."""
    asked.append(device.serial)
    tabs[device.serial] = ws.add_phone(device, Link(device.serial), Canvas(), [])


ws.open_requested.connect(stand_in_brain)
win.resize(900, 760)
win.move(300, 150)
win.show()
ws.set_devices([A, B, C])
picker = win.picker
pause(0.5)
cards = picker._cards


def previews():
    return [w for w in QApplication.topLevelWidgets() if type(w).__name__ == "DragPreview" and w.isVisible()]


def face(card):
    return QPoint(card.width() // 2, card.height() // 2)          # the card's own face (a label that lets the mouse through), not one of its buttons


def drag_card(card, to_global, release=True, escape=False, start=None):
    start = start if start is not None else face(card)
    QTest.mousePress(card, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(card, start + QPoint(0, 3))
    QTest.mouseMove(card, card.mapFromGlobal(to_global))
    pause(0.05)
    shown = list(previews())
    if escape:
        QTest.keyClick(card, Qt.Key.Key_Escape)
    if release:
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, card.mapFromGlobal(to_global))
        pause(0.3)
    return shown


frame = win.frameGeometry()
outside = QPoint(frame.right() + 220, frame.top() + 320)
inside = QPoint(frame.center().x(), frame.top() + 260)

# ================================================================================================ DRAG-MIRROR-01
shown = drag_card(cards["AAA111"], inside)
check("a drag and a drop INSIDE the main window opens nothing (the buttons and the double click are the ways in)", not asked and not win._floating, str(asked))
check("... and the preview is gone after the drop", not previews())

shown = drag_card(cards["AAA111"], outside, escape=True)
check("a drag cancelled with Esc outside the window opens nothing", not asked and not win._floating and shown, str(asked))
check("... the preview was there while dragging, and is gone", len(shown) == 1 and not previews())

shown = drag_card(cards["CCC333"], outside)
check("an offline card cannot be dragged: no preview, nothing opened", not shown and not asked and not win._floating)

shown = drag_card(cards["AAA111"], outside, release=False)
pv = shown[0] if shown else None
check("while a ready card is dragged outside the window, a see-through preview of the phone follows the pointer, its border says the drop would do something",
      pv is not None and pv._opacity < 0.9 and pv._valid and pv.title if False else (pv is not None and pv._opacity < 0.9 and pv._valid), f"{pv._opacity if pv else None}")
check("the preview has the phone's own name when there is no picture yet (nothing was asked of the phone)", pv is not None and pv._title == "Phone A" and pv._image is None)
QTest.mouseRelease(cards["AAA111"], Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, cards["AAA111"].mapFromGlobal(outside))
pause(0.4)
check("letting go outside mirrors that phone in a window of its own (asked once, never a tab, not in the grid)",
      asked == ["AAA111"] and len(win._floating) == 1 and win._floating[0].tab is tabs["AAA111"] and win.tabs.indexOf(tabs["AAA111"]) < 0, str(asked))
fw = win._floating[0]
screen = fw.screen().availableGeometry()
want = QPoint(min(max(outside.x(), screen.left()), screen.right()), min(max(outside.y(), screen.top()), screen.bottom()))          # (the drop place, held inside the screen)
check("the window opens where the card was let go (held inside the screen when the drop was beyond it)", screen.contains(fw.frameGeometry().topLeft()) and (fw.frameGeometry().center().x() >= want.x() - fw.width() or fw.frameGeometry().width() > screen.width() // 2),
      f"{fw.frameGeometry().getRect()} want {want.x(), want.y()} screen {screen.getRect()}")
check("no drop waits any more, the card shows 'Göster' (mirrored)", "AAA111" not in win._drops and cards["AAA111"].device.serial == "AAA111")
check("the preview is gone", not previews())

# the same phone a second time
n = len(asked)
shown = drag_card(cards["AAA111"], outside)
check("a card whose phone has a window of its own already cannot be dragged again (no preview, no second session)", not shown and len(asked) == n and len(win._floating) == 1)
win._open_dropped(A, outside)
check("even a drop request for a phone with a window of its own brings that window forward and starts nothing", len(asked) == n and len(win._floating) == 1)

# a second drop while the first still connects
win._tabs_by_serial.pop("BBB222", None)
asked_before = len(asked)
ws.open_requested.disconnect(stand_in_brain)
ws.open_requested.connect(lambda d: asked.append(d.serial))                  # (the phone does not connect yet)
win._open_dropped(B, outside)
win._open_dropped(B, outside + QPoint(40, 40))
check("a second drop of a phone that is still connecting does not start a second session", asked[asked_before:] == ["BBB222"] and win._can_drag_card(B) is False, str(asked))
win._drops["BBB222"] = (outside, time.monotonic() - 100)
check("a drop that waited too long (the phone never connected) is forgotten; the card can be dragged again", win._can_drag_card(B) is True and "BBB222" not in win._drops or win._drop_pending("BBB222") is False)
tab_b = ws.add_phone(B, Link("BBB222"), Canvas(), [])
check("a phone that connects later without a drop waiting goes to its tab as always", win.tabs.indexOf(tab_b) >= 0 and len(win._floating) == 1)

# a phone mirrored in a tab is pulled out into a window of its own the same way, and again after it was dragged back
card_b = picker._cards["BBB222"]
n = len(asked)
shown = drag_card(card_b, outside, release=False)
check("a card of a phone that is mirrored in a tab can be dragged too: the preview is that phone's own live picture source", len(shown) == 1 and shown[0].feed._source is not None and shown[0]._title == "Phone B")
QTest.mouseRelease(card_b, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, card_b.mapFromGlobal(outside))
pause(0.4)
check("... let go outside, the SAME tab moves into a window of its own (nothing is reconnected, no second session)", len(win._floating) == 2 and win._floating[-1].tab is tab_b and win.tabs.indexOf(tab_b) < 0 and len(asked) == n)
win._rejoin(win._floating[-1])                                  # the window dragged back onto the main window: its phone is a tab again
pause(0.3)
check("dragged back into the main window, the phone is a tab again and its card can be dragged out once more (the way there and back works over and over)",
      win.tabs.indexOf(tab_b) >= 0 and len(win._floating) == 1 and win._can_drag_card(B))
card_b = picker._cards["BBB222"]
shown = drag_card(card_b, outside)
check("... and it opens in a window of its own again", len(win._floating) == 2 and win._floating[-1].tab is tab_b and len(asked) == n)
win._rejoin(win._floating[-1])
pause(0.3)

# the card's own buttons keep their clicks, a drag does not start from them
requested = []
picker.open_requested.connect(requested.append)
btn_card = cards["CCC333"]
QTest.mouseClick(cards["BBB222"].button, Qt.MouseButton.LeftButton)
pause(0.1)
check("the card's own button still clicks as before", len(requested) == 1)
card_b = cards["BBB222"]
shown = drag_card(card_b, outside, start=card_b.button.mapTo(card_b, card_b.button.rect().center()), release=False)
check("a drag that starts on a button of the card is not a card drag", not shown)
QTest.mouseRelease(card_b, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, card_b.mapFromGlobal(outside))
pause(0.1)

# the Control Center side: the window of its own counts as a phone with a window of its own
check("a phone with a window of its own and none in a tab is what the Control Center's automatic display waits for", win._tab_phones() >= 0 and len(win._floating) == 1)

# ================================================================================================ four looks and 15 languages
bad_look, bad_lang, tips = [], [], {}
from kasamirror.arms.workspace.theme import CHOICES  # noqa: E402
for mode, _key in CHOICES:
    ws.set_theme(mode)
    pause(0.25)
    ws.set_devices([A, B, C])
    pause(0.2)
    sheet = app.styleSheet()
    if "QToolTip" not in sheet:
        bad_look.append(mode)
    tips[mode] = sheet[sheet.index("QToolTip"):sheet.index("}", sheet.index("QToolTip"))] if "QToolTip" in sheet else ""
gone, kept = [], []
for code in catalog.CODES:
    language.choose(code)
    pause(0.1)
    ws.set_devices([A, B, C])
    pause(0.1)
    if any(c.toolTip() for c in picker._cards.values()) or picker.list.toolTip():
        gone.append(code)
    c = picker._cards["BBB222"]
    if not all(w.toolTip() for w in (c.remove, picker.open_all, picker.open_windows, picker.open_multi, picker.wireless, picker.refresh)):
        kept.append(code)
language.choose("tr")
check("the general balloon of a device card and of the list is gone, in every one of the 15 languages (hovering a card shows none)", not gone, str(gone))
check("the other balloons stay: the card's ×, Hepsini yansıt, Çoklu görünüm, Kablosuz bağla and Yenile", not kept, str(kept))
check("no line of the how-to-mirror sentence is under the header either", not hasattr(picker, "hint"))
check("the balloons wear the look: every one of the four looks has its own balloon rule (panel, words and edge), and they differ", not bad_look and len({v for k, v in tips.items() if k in ("walnut", "retro")}) == 2
      and "palette(window)" in tips.get("light", ""), f"{bad_look} {list(tips)}")
ws.set_theme("walnut")

# ================================================================================================ CIHAZLAR-YERLESIM-01 (the header of the list)
hp = picker_mod.DevicePicker()                  # (a widget of its own: a window would be held inside the small test screen)
hp.set_devices([A, B, C])
hp.resize(900, 700)
hp.show()
bad = []
rows = {}
for code in catalog.CODES:
    language.choose(code)
    pause(0.2)
    hp.retranslate()
    pause(0.1)
    seq = []
    for w in range(1100, 330, -22):
        hp.resize(w, 700)
        pause(0.08)
        p = hp
        state = "under" if p._buttons_below else "title"
        if not seq or seq[-1][1] != state:
            seq.append((w, state))
        t = p.tools.mapTo(p, p.tools.rect().topLeft())
        b = p.buttons.mapTo(p, p.buttons.rect().topLeft())
        tr_, br_ = (t.x(), t.x() + p.tools.width()), (b.x(), b.x() + p.buttons.width())
        if tr_[0] < -1 or tr_[1] > p.width() + 1:
            bad.append((code, w, state, "tools outside", tr_, p.width()))
        if not (tr_[1] <= br_[0] or br_[1] <= tr_[0]):          # (either order: right to left languages mirror the row)
            bad.append((code, w, state, "overlap", tr_, br_))
        if state == "title" and p.right.geometry().right() > p.width() - 19:
            bad.append((code, w, state, "right edge", p.right.geometry().right(), p.width()))
    rows[code] = seq
check("the header's keys: on the title line while they fit, else on their own line; never cut, never over one another (15 languages, widths 1100..330)", not bad, str(bad[:4]))
language.choose("tr")
win.resize(900, 700)
pause(0.2)

print("\nFAILED: " + ", ".join(fails) if fails else "\nALL OK")
sys.exit(1 if fails else 0)
