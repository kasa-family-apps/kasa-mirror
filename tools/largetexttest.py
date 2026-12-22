# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Large Windows text size and screen scale, the way the program really meets them (OKUNABILIRLIK-01, DOSYA-GORUNUM-01):  python tools/nophone.py largetexttest
Windows' text size is simulated by replacing host.windows.text_scale_percent BEFORE the program is built (it reads it at start) and the screen scale with QT_SCALE_FACTOR, exactly as
tools/readabilitytest.py does; the longest words of the 15 languages (Russian, German) are used. It looks at the real geometry of what is on screen:
  * Settings > Bağlantı device cards: the state and the action are whole, inside the card and never on top of each other
  * the file panes' views: the View button, the column titles and the rows are not cut, an icon view's cells are as tall as their text needs
and it PROVES it can see the old defect: the same check is run once more with the old card behaviour put back (the state and action squeezed side by side in two narrow columns)
and must FAIL there."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-ltt-")
os.environ["QT_SCALE_FACTOR"] = "1.25"
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import windows  # noqa: E402

windows.text_scale_percent = lambda: 150
from _rig import Rig  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402

from kasamirror.arms.settings import SettingsArm  # noqa: E402
from kasamirror.arms.transfer import viewmodes  # noqa: E402
from kasamirror.arms.transfer.window import TransferWindow  # noqa: E402
from kasamirror.arms.workspace import device_cards  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, brain = rig.app, rig.brain
ws = brain.workspace
ws.apply_look(app)


def pump(seconds=0.5):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


one = Device("R5CT123456", "device", "SM-S908B", name="Galaxy S22 Ultra", kind="phone")
two = Device("192.168.0.30:40000", "device", "SM-S938B", name="Emre Dogan'in cok uzun adli Galaxy S25 Ultra telefonu", kind="phone")


def card_problems(code: str, width: int) -> list:
    """What is wrong with the device cards in Settings > Bağlantı at this language and window width (an empty list: nothing)."""
    brain.language.choose(code)
    pump(0.3)
    ws.set_devices([one, two])
    ws.window._mark_open(one.serial, True)
    arm = SettingsArm(brain._settings_hooks(), lambda: ws.window)
    arm.open("connection")
    win = arm._window
    win.resize(width, 700)
    pump(0.9)
    cards = win.pages["connection"][1].devices
    bad = []
    for card in cards.cards.values():
        sg, bg = card.status.geometry(), card.button.geometry()
        whole = card.status.width() >= card.status.sizeHint().width() and card.button.width() >= card.button.sizeHint().width()
        inside = sg.left() >= 0 and bg.right() <= card.width() and sg.right() <= card.width() and bg.left() >= 0
        apart = sg.right() < bg.left() or sg.bottom() < bg.top() or bg.right() < sg.left() or bg.bottom() < sg.top()
        if not (whole and inside and apart):
            bad.append((code, width, card.device.serial[:6], sg.getRect(), bg.getRect(), card.width()))
    win.close()
    return bad


narrow = [(c, w) for c in ("ru", "de") for w in (560, 430)]
found = [p for c, w in narrow for p in card_problems(c, w)]
check("Settings device cards at 150 % text and 1.25 scale: the state and the action are whole, inside the card, never on top of each other (Russian and German, 560 and 430 px)", not found, str(found[:2]))

# the same check must SEE the old defect: put the old card behaviour back (no stacking, columns by window width only) and it has to fail
real_resize, real_fit = device_cards.CompactCard.resizeEvent, device_cards.DeviceCards._fit_columns
device_cards.CompactCard.resizeEvent = lambda self, event: super(device_cards.CompactCard, self).resizeEvent(event)
device_cards.DeviceCards._fit_columns = lambda self: self.columns
ws.set_devices([])
pump(0.2)
old = [p for c, w in narrow for p in card_problems(c, w)]
device_cards.CompactCard.resizeEvent, device_cards.DeviceCards._fit_columns = real_resize, real_fit
check("the check is not blind: with the old card behaviour put back it finds the cut state and action", bool(old), f"{len(old)} problems")
ws.set_devices([])

# ---- the file panes at the same large size
brain.language.choose("ru")
pump(0.3)
big = Path(tempfile.mkdtemp(prefix="kasa-ltt-files-"))
(big / "Очень длинное имя папки для проверки").mkdir()
img = QImage(300, 200, QImage.Format.Format_RGB32)
for i in range(8):
    img.fill(QColor(30 * i, 200 - 20 * i, 90))
    img.save(str(big / f"Фотография_с_очень_длинным_названием_{i}.png"))
(big / "Презентация.pdf").write_bytes(b"x" * 3000)
w = TransferWindow()
w.resize(900, 640)
w.show()
w.left.choose("pc", str(big))
end = time.time() + 10
while len(w.left._rows) < 10 and time.time() < end:
    app.processEvents()
pump(0.4)
btn = w.left.view_btn
check("the View button shows its whole name (not cut) at the large size", btn.width() >= btn.sizeHint().width() and btn.width() > 40, f"{btn.width()} {btn.sizeHint().width()}")
for m in viewmodes.MODES:
    w.left.set_view(m.key)
    pump(0.5)
    v = w.left.list
    if m.key == "details":
        header = v.header()
        cut = [i for i in range(v.columnCount()) if header.sectionSize(i) < v.fontMetrics().horizontalAdvance(v.headerItem().text(i).replace("  ▲", "").replace("  ▼", "")) and i != 0]
        check("details: no column title is wider than its column (nothing cut) and the name column is readable", not cut and header.sectionSize(0) >= 150, str(cut))
    else:
        h = v.gridSize().height()
        need = (m.icon + 2 * v.fontMetrics().height()) if m.layout == "grid" else (3 * v.fontMetrics().height() if m.lines == 3 else v.fontMetrics().height())
        check(f"{m.key}: the cell is tall enough for its icon and text at this size (no text cut off below)", h + 6 >= need, f"cell {h} needs {need}")
        picked = v.item(1)
        picked.setSelected(True)
        pump(0.1)
        rect = v.visualItemRect(picked)
        check(f"{m.key}: a picked item's highlight is exactly its cell (never taller than the row, not on top of the next)", rect.height() <= (h or rect.height()) + 1, f"{rect.height()} vs {h}")
        picked.setSelected(False)
for p in (w.left, w.right):
    p.release()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
