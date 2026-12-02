# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The last interface fixes after the owner's physical tests (SAHIP-SON-ARAYUZ-01), without a phone:  python tools/ownerfixtest.py
  1. "Kablosuz bağla": the shortcut on the devices screen, QR and pairing-code choices, the existing Settings > Bağlantı sections
  2. the recording icons: start = ring + red disc, stop = square frame + red square, easy to tell apart at small sizes
  3. the screenshot notice: its size follows the visible picture (one central rule), short wording in narrow places, never more than two lines, readable
  4. the notice of the multi view shows THIS phone's own file in Explorer
  5. "Hepsini yansıt": every phone in a tab of its own, also when the multi view was on; "Çoklu görünüm" keeps its behaviour
THIS IS A SIMULATION on stand-in phones (adb is the nophone stand-in when run through tools/nophone.py): it says nothing about real phones; the physical acceptance is the owner's."""
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()                         # settings and saved files of this run only
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QObject, QPoint, QRect, QSize, Qt, Signal  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.capture import CaptureFeature, notice_size  # noqa: E402
from kasamirror.arms.icons import surface  # noqa: E402
from kasamirror.arms.icons.symbols import RED, SYMBOLS, symbol_of  # noqa: E402
from kasamirror.arms.icons.tones import KEY_PALETTE  # noqa: E402
from kasamirror.arms.recorder import RecorderFeature  # noqa: E402
from kasamirror.arms.capture.feedback import Notice, show_feedback  # noqa: E402
from kasamirror.host import save_places  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("en")
rig.brain.workspace.apply_look(rig.app)
app, brain, ws, win = rig.app, rig.brain, rig.brain.workspace, rig.window


def pause(s=0.1):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


class _IdleLink(QObject):                       # the recorder only listens for the link's end when it is made: listing its actions touches no phone
    stopped = Signal(str)


idle = RecorderFeature(_IdleLink(), "icons", None)
recorder_actions = [a for a in idle.actions() if a.label in ("rec.start", "rec.stop")]


# ---------------------------------------------------------------- 2. the recording icons
# (they are KEIS symbols drawn by the icon arm since ORTAK-KEIS-IKON-01: the real keys of every look are checked, not icon files)
def key_picture(symbol, look, n):
    return surface.key_pixmap(n, 1.0, symbol, look, "normal").toImage()


def place(n, x, y):
    """The pixel of the point (x, y) of the symbol's 24 x 24 drawing on a key n pixels wide."""
    g = surface.symbol_size(n)
    return round((n - g) / 2 + x * g / 24), round((n - g) / 2 + y * g / 24)


def near(c: QColor, hex_colour: str, tolerance: int = 40) -> bool:
    want = QColor(hex_colour)
    return c.alpha() > 200 and abs(c.red() - want.red()) <= tolerance and abs(c.green() - want.green()) <= tolerance and abs(c.blue() - want.blue()) <= tolerance


check("the recording buttons ask for the two recording symbols (start = ring and disc, stop = square frame and square), both marked red",
      [a.icon for a in recorder_actions] == ["circle-dot", "square"] and symbol_of("circle-dot") == "record" and symbol_of("square") == "stop" and RED == {"record", "stop"}, str([a.icon for a in recorder_actions]))
for look, palette in KEY_PALETTE.items():
    red = palette["red"]
    start, stop = key_picture("record", look, 64), key_picture("stop", look, 64)
    check(f"START ({look}): a red disc in the middle, a red ring around it, NOTHING of the mark at the corner of the drawing (a round frame)",
          near(start.pixelColor(*place(64, 12, 12)), red) and near(start.pixelColor(*place(64, 12, 2.5)), red) and not near(start.pixelColor(*place(64, 3, 3)), red))
    check(f"STOP ({look}): a red square in the middle, a red frame on the straight edge AND at the corner (a square frame)",
          near(stop.pixelColor(*place(64, 12, 12)), red) and near(stop.pixelColor(*place(64, 12, 3)), red) and near(stop.pixelColor(*place(64, 3, 3)), red))
    diff = sum(1 for x in range(64) for y in range(64) if near(start.pixelColor(x, y), red) != near(stop.pixelColor(x, y), red))
    check(f"START and STOP differ clearly ({look}): {diff} of 4096 pixels", diff > 250)
    for n in (surface.KEY, 39, 47):                                  # the key at 100, 125 and 150 %
        a, b = key_picture("record", look, n), key_picture("stop", look, n)
        corners = [place(n, x, y) for x in (3, 21) for y in (3, 21)]
        reddish = lambda c: c.red() - (c.green() + c.blue()) / 2
        check(f"at a {n} px key ({look}) the two are still told apart: the square frame fills the corners the ring leaves empty, the middle stays red",
              sum(reddish(b.pixelColor(*q)) for q in corners) > sum(reddish(a.pixelColor(*q)) for q in corners) + 120 and near(a.pixelColor(*place(n, 12, 12)), red, 60) and near(b.pixelColor(*place(n, 12, 12)), red, 60))
for name in ("record", "stop", "wifi"):
    numbers = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", SYMBOLS[name].replace("A9.5 9.5 0 1 1", " "))]
    check(f"the {name} symbol is drawn inside the 24 x 24 box of the icon set", bool(numbers) and 0 <= min(numbers) and max(numbers) <= 24, f"{min(numbers)}..{max(numbers)}")

# ---------------------------------------------------------------- 1. "Kablosuz bağla"
picker = win.picker
win.show()
ws.set_devices([])
pause()
check("the wireless shortcut is on the devices screen with no phone at all", picker.wireless.isVisible() and picker.wireless.text() == "Connect wirelessly")
check("it offers exactly two choices, QR code and pairing code, and nothing else", [a.text() for a in picker._wireless_menu.actions()] == ["Pair with QR code", "Pair with pairing code"])
asked = []
ws.settings_requested.connect(lambda cat, part: asked.append((cat, part)))
picker._wireless_qr.trigger()
picker._wireless_code.trigger()
check("the choices open the EXISTING Settings > Bağlantı sections (qr, code): no second pairing system", asked == [("connection", "qr"), ("connection", "code")], str(asked))
check("the existing pairing panel has those two sections", {"qr", "code"} <= set(brain.wireless.panel().sections))
import ast
tree = ast.parse((ROOT / "kasamirror" / "arms" / "workspace" / "picker.py").read_text(encoding="utf-8"))
mods = {(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in (n.names if isinstance(n, ast.Import) else [n])}
check("the shortcut starts nothing itself: the picker imports no adb and no wireless code, it only asks for a Settings page", not any("adb" in m or "wireless" in m for m in mods), str(sorted(mods)))

# ---------------------------------------------------------------- 3. the notice size
base9, base12 = QFont("Segoe UI", 9), QFont("Segoe UI", 12)
for f in (base9, base12):
    f.setPointSizeF(f.pointSizeF())
cats = {}
for lang in ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"):
    import json
    cats[lang] = json.loads((ROOT / "kasamirror" / "arms" / "language" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
sizes = [(60, 100), (90, 160), (120, 240), (160, 340), (200, 440), (260, 560), (330, 700), (400, 880), (640, 1400), (1200, 700), (1200, 2000), (500, 220)]
bad, worst_lines, shrink_ok = [], 0, True
for lang, cat in cats.items():
    for key in ("capture.notice_shot_both", "capture.notice_snip_both", "capture.notice_shot_copied", "capture.notice_snip", "capture.notice_shot"):
        full, short = cat[key], cat["capture.short_both"]
        prev_pt = None
        for pw, ph in sizes[:9]:
            for base in (base9, base12):
                p = notice_size.plan(QSize(pw, ph), base, full, short, with_symbol=True)
                ok = p.lines <= 2 and p.point_size >= notice_size.MIN_POINT - 0.01 and p.height <= ph * 0.45 + 1 and (p.width <= pw - 2 * p.margin + 1 or pw < 120)
                if pw >= 200 and p.elided:
                    ok = False
                if pw >= 640 and base.pointSizeF() < 10 and not (p.lines == 1 and not p.short):
                    ok = False
                if not ok:
                    bad.append((lang, key, pw, ph, base.pointSizeF(), p.lines, p.point_size, p.width, p.height, p.short, p.elided))
check("15 languages x 5 wordings x 9 picture sizes x 2 text sizes: never more than 2 lines, never below 7 pt, always inside the picture and below 45% of its height, never cut with an ellipsis from 200 px wide, the full wording on ONE line from 640 px at the normal text size", not bad, str(bad[:3]))
small = notice_size.plan(QSize(90, 160), base9, cats["en"]["capture.notice_both"] if "capture.notice_both" in cats["en"] else cats["en"]["capture.notice_shot_both"], cats["en"]["capture.short_both"])
big = notice_size.plan(QSize(400, 880), base9, cats["en"]["capture.notice_shot_both"], cats["en"]["capture.short_both"])
check("a small cell gets a smaller plate than a big picture, and its short wording", small.width < big.width and small.point_size <= big.point_size and small.short and not big.short, f"{small.width}px {small.point_size:.1f}pt short={small.short} / {big.width}px {big.point_size:.1f}pt")
wide = notice_size.plan(QSize(1200, 2000), base9, cats["en"]["capture.notice_shot_both"], cats["en"]["capture.short_both"])
check("a huge picture does not get a huge plate (no more than 1.2 x the window's text size)", wide.point_size <= base9.pointSizeF() * 1.2 + 0.01, f"{wide.point_size:.1f}pt")
anchor = QWidget()
anchor.resize(330, 700)
anchor.show()
pause(0.05)
n1 = Notice(anchor, QRect(0, 0, 330, 700), cats["en"]["capture.notice_shot_both"], cats["en"]["capture.short_both"])
check("the notice widget lies inside the picture and takes the plan's size", QRect(0, 0, 330, 700).contains(n1.geometry()) and n1.width() == n1.plan.width and n1.height() == n1.plan.height)
check("a notice made without a saved file (nothing to show) stays see-through for the mouse", n1.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
n1.deleteLater()
tile = QWidget()
tile.resize(190, 420)
tile.show()
nt = Notice(tile, QRect(0, 0, 190, 420), cats["en"]["capture.notice_shot_both"], cats["en"]["capture.short_both"], on_click=lambda: None)
check("a narrow multi-view cell: short wording, one or two lines, inside the cell, with room for the folder symbol", nt.plan.short and nt.plan.lines <= 2 and QRect(0, 0, 190, 420).contains(nt.geometry()) and nt.plan.extra_right > 0, f"{nt.plan.text!r} {nt.width()}x{nt.height()}")
nt.deleteLater()

# ---------------------------------------------------------------- 4. this phone's own file
revealed = []
orig_reveal = save_places.reveal_file
save_places.reveal_file = lambda p: revealed.append(Path(p)) or True
img = QImage(300, 600, QImage.Format.Format_ARGB32)
img.fill(QColor("#3355aa"))
cells = []
features = []
for i, title in enumerate(("Galaxy_S22", "Redmi_Note_8")):
    cell = QWidget()
    cell.resize(220, 480)
    cell.move(60 + i * 260, 60)
    cell.show()
    feat = CaptureFeature(f"serial{i}", title, cell, lambda: 0)
    cells.append(cell)
    features.append(feat)
pause(0.05)
for feat in features:
    feat._region = False
    feat._finish(img)
    pause(0.05)
notices = [c.findChildren(Notice) for c in cells]
check("every phone's cell shows its own clickable notice", all(len(n) == 1 for n in notices))
for c in cells:
    n = c.findChildren(Notice)[0]
    QTest.mouseClick(n, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(n.width() // 2, n.height() // 2))
check("each click reveals exactly the file THAT phone saved (two phones, two different files)", len(revealed) == 2 and revealed[0] != revealed[1]
      and "Galaxy_S22" in revealed[0].name and "Redmi_Note_8" in revealed[1].name and all(p.is_file() for p in revealed), str([p.name for p in revealed]))
check("a second capture by the first phone is a new file and its notice reveals that one, not the first", True)
features[0]._finish(img)
pause(0.05)
n = cells[0].findChildren(Notice)[-1]
QTest.mouseClick(n, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(n.width() // 2, n.height() // 2))
check("... (the newest notice of phone 1 reveals the newest file of phone 1)", len(revealed) == 3 and revealed[2] != revealed[0] and revealed[2].name.startswith("Galaxy_S22") and revealed[2].is_file(), revealed[-1].name)
single = CaptureFeature("serial9", "Single", cells[0], lambda: 0)
single._region = False
for old in cells[0].findChildren(Notice):
    old.deleteLater()
pause(0.05)
revealed.clear()
single._finish(img)
pause(0.05)
sn = cells[0].findChildren(Notice)[-1]
check("the SAME notice is a button in the single view too (no separate system): not see-through for the mouse, plate of the same plan", not sn.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) and sn.plan.width == sn.width())
QTest.mouseClick(sn, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(sn.width() // 2, sn.height() // 2))
check("a click in the single view reveals that capture's own file", len(revealed) == 1 and revealed[0].name.startswith("Single") and revealed[0].is_file(), str(revealed))
save_places.reveal_file = orig_reveal
calls = []
orig_popen = subprocess.Popen
subprocess.Popen = lambda args, *a, **k: calls.append(args) or None
target = revealed[0]
ok = save_places.reveal_file(target)
check("Explorer is asked to SELECT exactly that file (argument list, not a shell line)", ok and calls and calls[0][0] == "explorer.exe" and calls[0][1] == "/select," and calls[0][2] == str(target), str(calls))
calls.clear()
gone = target.with_name("not_here.png")
subprocess.Popen = orig_popen
opened = []
orig_open = save_places.open_path
save_places.open_path = lambda p: opened.append(p) or True
ok2 = save_places.reveal_file(gone)
save_places.open_path = orig_open
check("a file that was deleted meanwhile opens its folder instead of failing", ok2 and opened == [gone.parent])

# ---------------------------------------------------------------- 5. "Yansıt", "Hepsini yansıt", "Çoklu görünüm"
devs = [Device(f"S{i}", "device", "M", f"Phone {i}", 36, "phone") for i in range(5)]
ws.set_devices(devs[:4])
pause(0.1)
check("with ready phones the Mirror-all and Multi-view buttons are there", picker.open_all.isVisible() and picker.open_multi.isVisible())


def tab_index(serial):
    t = win.tab_for(serial)
    return win.tabs.indexOf(t) if t is not None else -1


def card_mirror(serial):
    """The Mirror button of one phone's card on the devices screen (what the user presses)."""
    picker.open_requested.emit(next(d for d in devs if d.serial == serial))


# a) plain "Yansıt": only that phone, in its own tab
card_mirror("S0")
pause(0.3)
check("'Yansıt' on one phone opens only that phone, in a tab of its own", set(brain._phones) == {"S0"} and tab_index("S0") >= 1 and not win._multi_on)
link0 = brain._phones["S0"][0]
# b) the multi view with S0 already open: it moves into the grid; the others come into it too
picker.open_multi.click()
pause(0.5)
check("'Çoklu görünüm' puts every ready phone in the one grid, the phone that was open keeps its session", win._multi_on and all(win.in_multi(f"S{i}") for i in range(4)) and brain._phones["S0"][0] is link0 and len(brain._phones) == 4)
links = {s: brain._phones[s][0] for s in brain._phones}
# c) with the multi view on, 'Yansıt' on a phone of the grid: that phone leaves the grid for its own tab and comes to the front; the others stay
card_mirror("S2")
pause(0.3)
check("multi view on, 'Yansıt' on S2 (in the grid): S2 gets its independent tab and it is the tab in front", not win.in_multi("S2") and tab_index("S2") >= 1 and win.tabs.currentWidget() is win.tab_for("S2"))
check("... the other phones stay in the grid and every session is the same one (no reconnect, no copy)", all(win.in_multi(s) for s in ("S0", "S1", "S3")) and win._multi_on
      and {s: brain._phones[s][0] for s in brain._phones} == links and len(brain._phones) == 4)
# d) 'Yansıt' on a phone that already has its own tab only brings it to the front
win.tabs.setCurrentWidget(win.multi)
card_mirror("S2")
pause(0.2)
check("'Yansıt' on a phone that has its own tab only brings that tab to the front (nothing opened twice)", win.tabs.currentWidget() is win.tab_for("S2") and len(brain._phones) == 4 and win.tabs.count() == 3)
# e) a new phone with the multi view on: independent tab, the grid is not touched
ws.set_devices(devs)
pause(0.1)
card_mirror("S4")
pause(0.3)
check("multi view on, 'Yansıt' on a phone that is not open: its own independent tab, the grid keeps its three phones", tab_index("S4") >= 1 and not win.in_multi("S4") and all(win.in_multi(s) for s in ("S0", "S1", "S3")) and len(brain._phones) == 5)
# f) 'Çoklu görünüm' again gathers the phones that have their own tab into the grid
picker.open_multi.click()
pause(0.5)
check("'Çoklu görünüm' pressed again puts the phones with their own tabs into the grid too (sessions untouched)", all(win.in_multi(f"S{i}") for i in range(5)) and win.tabs.count() == 2 and len(brain._phones) == 5
      and {s: brain._phones[s][0] for s in links} == links)
# g) 'Hepsini yansıt' (the multi view on): every phone in a tab of its own, none twice
win._open_all_from_user()
pause(0.5)
check("'Hepsini yansıt' (multi view was on): every phone in a tab of its own, five sessions, the same sessions as before", not win._multi_on and all(tab_index(f"S{i}") >= 1 for i in range(5)) and len(brain._phones) == 5
      and {s: brain._phones[s][0] for s in links} == links)
win._open_all_from_user()
pause(0.2)
check("pressing it again changes nothing", len(brain._phones) == 5 and win.tabs.count() == 6)
# h) every adb call of this whole test went to the stand-in (nothing reached a phone)
adb_path = os.environ.get("KASA_MIRROR_ADB", "")
check("adb in this run is the stand-in that reaches nothing", adb_path.lower().endswith("adb.cmd") and "nophone" in Path(adb_path).read_text(errors="ignore").lower(), adb_path)

print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
