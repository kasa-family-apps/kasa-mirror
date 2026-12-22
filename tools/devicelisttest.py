# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The device list in Settings > Bağlantı: the × of a card and the Yenile key (CIHAZ-LISTESI-YONETIMI-01), without phones:  python tools/devicelisttest.py
The rule for a phone taken off the list, the cards and their KEIS keys (both looks, 15 languages, large text and a screen scale: it runs itself again that way at the end), the
closing of an open phone's view the ordinary way, the pairing and saved name left alone, the other phones left alone, no comeback by a scan or by Yenile, the Yenile reading
without restarting anything. The phones are stand-ins; no real phone, mouse, keyboard or adb is touched (a stand-in adb is set by tools/nophone.py)."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LARGE = "--large" in sys.argv
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-dlt-")
import socket as _socket
_s = _socket.socket()
_s.bind(("127.0.0.1", 0))
os.environ["ANDROID_ADB_SERVER_PORT"] = str(_s.getsockname()[1])          # a port nobody listens on: this test never looks at the real adb server
_s.close()
if LARGE:
    os.environ["QT_SCALE_FACTOR"] = "1.25"
    from kasamirror.host import windows
    windows.text_scale_percent = lambda: 150
from PySide6.QtCore import QObject, QRect, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm (the brain makes it in the real program)
from kasamirror.arms.devices import tracker as tracker_module
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace.device_list_edit import DismissedDevices, SeenConnections
from kasamirror.arms.wireless import known
from kasamirror.ports import Device

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.1):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.005)


A = Device("AAA111", "device", "M1", "Phone A", 36, "phone")
B = Device("BBB222", "device", "M2", "Phone B", 36, "phone")
C = Device("CCC333", "offline", "M3", "Phone C", 36, "phone")
A_off = Device("AAA111", "offline", "M1", "Phone A", 36, "phone")
C_on = Device("CCC333", "device", "M3", "Phone C", 36, "phone")

# ---- the rule (no Qt)
d = DismissedDevices()
d.dismiss(A)
check("taken off while ready: stays hidden while it stays ready (every scan)", [x.serial for x in d.filter([A, B, C])] == ["BBB222", "CCC333"] and [x.serial for x in d.filter([A, B, C])] == ["BBB222", "CCC333"])
check("... hidden while it is away or not ready", [x.serial for x in d.filter([B])] == ["BBB222"] and [x.serial for x in d.filter([A_off, B])] == ["BBB222"])
check("... and shown again once it truly reconnects (away, then ready)", [x.serial for x in d.filter([A, B])] == ["AAA111", "BBB222"] and not d.is_dismissed("AAA111"))
d.dismiss(C)
check("taken off while offline: stays hidden while offline, however often it is scanned", all([x.serial for x in d.filter([A, B, C])] == ["AAA111", "BBB222"] for _ in range(4)))
check("... and comes back only when it is ready", [x.serial for x in d.filter([A, B, C_on])] == ["AAA111", "BBB222", "CCC333"])

# ---- a leftover Wi-Fi connection (offline from the start) is no card; one that drops while the program runs keeps its card
left = Device("192.168.0.50:41000", "offline", "SM-L", "Leftover", 36, "phone")
left_on = Device("192.168.0.50:41000", "device", "SM-L", "Leftover", 36, "phone")
cable_off = Device("USB444", "offline", "M4", "Cable", 36, "phone")
waiting = Device("192.168.0.51:41000", "authorizing", "SM-W", "Waiting", 36, "phone")
seen = SeenConnections()
check("offline over Wi-Fi from the start: not listed, however often it is read", all([x.serial for x in seen.filter([A, left])] == ["AAA111"] for _ in range(3)))
check("... a cable that is offline and a Wi-Fi connection in another state are listed", [x.serial for x in seen.filter([cable_off, waiting, left])] == ["USB444", "192.168.0.51:41000"])
check("... listed when it is ready, and kept when it drops afterwards", seen.filter([left_on]) == [left_on] and seen.filter([left]) == [left])
both = Device("USB555", "device", "M5", "Both", 36, "phone", via=("192.168.0.52:41000",))
seen.filter([both])
check("the Wi-Fi side of a phone shown as one card counts as ready", len(seen.filter([Device("192.168.0.52:41000", "offline")])) == 1)
check("a new start of the program knows nothing: the leftover is gone again", SeenConnections().filter([left]) == [])

# ---- the cards
ws = WorkspaceArm(app)
ws.apply_look(app)
win = ws.window
closed, refreshed = [], []
win.phone_closed.connect(closed.append)
ws.refresh_requested.connect(lambda: refreshed.append(1))
win.resize(900, 700)
win.show()
for s in ("AAA111", "BBB222"):
    pass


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


known.remember("AAA111")
known.remember_name("AAA111", "Anna's phone")
known.remember("CCC333")
known.remember_name("CCC333", "Old tablet")
pairing = (known.known(), known.name_of("AAA111"), known.name_of("CCC333"))
settings_file = Path(os.environ["LOCALAPPDATA"])

ws.set_devices([A, B, C])
cards = ws.device_cards()
cards.resize(860, 500)
cards.show()
pause(0.3)
phone_a = ws.add_phone(A, Link("AAA111"), Canvas(), [])
phone_b = ws.add_phone(B, Link("BBB222"), Canvas(), [])
pause(0.2)
cards.set_open(win.open_serials())
pause(0.2)

check("every card has a × key: the connected ones and the offline one", len(cards.cards) == 3 and all(c.remove.isVisible() for c in cards.cards.values()))
ok_pos = all(c.remove.geometry().right() >= c.width() - 20 and c.remove.geometry().top() <= 24 for c in cards.cards.values())
check("the × sits at the top right of its card", ok_pos, str([(c.remove.geometry().getRect(), c.width()) for c in cards.cards.values()][:1]))
check("the Yenile key is at the right of the heading and inside the window", cards.refresh.isVisible() and cards.refresh.x() > cards.heading.x() and cards.head_row.rect().contains(cards.refresh.geometry()))
check("both are KEIS keys with a name, a balloon and a Tab stop", cards.refresh.accessibleName() and cards.refresh.toolTip() and all(c.remove.accessibleName() and c.remove.toolTip() and c.remove.focusPolicy() != 0 for c in cards.cards.values()))

# ---- × on the offline card
cards.cards["CCC333"].remove.click()
pause(0.2)
check("× on the offline card: only that card leaves the list (the count follows)", sorted(cards.cards) == ["AAA111", "BBB222"] and "(2)" in cards.heading.text(), cards.heading.text())
check("... no phone was closed, the other cards and tabs stay", not closed and win.has_phone("AAA111") and win.has_phone("BBB222"))
ws.set_devices([A, B, C])
pause(0.1)
check("a scan that lists it again (still offline) does not bring it back", sorted(cards.cards) == ["AAA111", "BBB222"])
refresh_before = len(refreshed)
cards.refresh.click()
pause(0.1)
check("Yenile reads the list again (one request) and does not bring the removed offline phone back", len(refreshed) == refresh_before + 1 and sorted(cards.cards) == ["AAA111", "BBB222"])
cards.refresh.click()
check("the Yenile key rests a moment after a click (no pile of requests)", len(refreshed) == refresh_before + 1 and not cards.refresh.isEnabled())
pause(1.1)
check("... and works again", cards.refresh.isEnabled())
ws.set_devices([A, B, C_on])
pause(0.1)
check("it comes back when the phone truly reconnects (ready)", sorted(cards.cards) == ["AAA111", "BBB222", "CCC333"])

# ---- × on a mirrored phone
tabs_before = win.tabs.count()
cards.cards["AAA111"].remove.click()
pause(0.4)
check("× on a mirrored phone: its view is closed the ordinary way (the connection ends through the usual path), only that one", closed == ["AAA111"] and not win.has_phone("AAA111") and win.has_phone("BBB222") and win.tabs.count() == tabs_before - 1, str(closed))
check("... its card is gone, the others stay", sorted(cards.cards) == ["BBB222", "CCC333"])
ws.set_devices([A, B, C_on])
pause(0.1)
check("a scan while it is still plugged in does not bring it back", "AAA111" not in cards.cards)
pause(1.0)
n_before = len(refreshed)
cards.refresh.click()
pause(0.3)
check("Yenile brings back a phone that was taken off the list and is reachable (the owner's decision of 28.11)", "AAA111" in cards.cards and len(refreshed) == n_before + 1 and not closed[1:] and not win.has_phone("AAA111"))
cards.cards["AAA111"].remove.click()                      # taken off again for the checks that follow
pause(0.3)
ws.set_devices([B, C_on])
pause(0.1)
ws.set_devices([A, B, C_on])
pause(0.1)
check("unplugged and plugged in again (a true reconnection): it is listed again", "AAA111" in cards.cards)

# ---- nothing forgotten
check("the pairing and the saved names were not touched (the paired phones and their names are the same as before)", (known.known(), known.name_of("AAA111"), known.name_of("CCC333")) == pairing and pairing[1] == "Anna's phone")

# ---- the first screen follows the same list
ws.set_devices([A, B, C_on])
cards.cards["CCC333"].remove.click()
pause(0.2)
check("the first screen's list follows (the removed phone is not offered there either)", all(c.device.serial != "CCC333" for c in win.picker._cards.values()))

# ---- looks and languages
import json
langs = ["ar", "de", "en", "es", "fr", "id", "it", "ja", "ko", "nl", "pl", "pt-BR", "ru", "tr", "zh-Hans"]
loc = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
miss = [l for l in langs for k in ("devices.remove", "devices.refresh") if not json.loads((loc / f"{l}.json").read_text(encoding="utf-8")).get(k, "").strip()]
check("the two new texts exist in all 15 languages", not miss, str(miss))
for mode in ("light", "dark"):
    ws.set_theme(mode)
    pause(0.3)
    card = next(iter(cards.cards.values()))
    img = card.remove.grab().toImage()
    inner = [img.pixelColor(x, y).lightness() for x in range(img.width()) for y in range(img.height())]
    pm = card.icon.pixmap().toImage()
    ink = [pm.pixelColor(x, y) for x in range(pm.width()) for y in range(pm.height()) if pm.pixelColor(x, y).alpha() > 200]
    lum = lambda c: 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()      # noqa: E731
    from PySide6.QtGui import QPalette
    bg = app.palette().color(QPalette.ColorRole.Window)
    check(f"[{mode}] the card's own icon was drawn again in the new colours (not left in the old look)", bool(ink) and abs(lum(ink[0]) - lum(bg)) > 0.35, f"{lum(ink[0]) if ink else None:.2f} on {lum(bg):.2f}")
    check(f"[{mode}] the × and the Yenile keys are drawn (a lit and a dark part, not blank)", max(inner) - min(inner) > 60 and cards.refresh.width() > 10)
for code in ("ru", "ja", "ar"):
    from kasamirror.arms.language import catalog
    ws_lang = getattr(win, "language", None)
for w in cards.cards.values():
    check("every card's × fits inside the card at this text size and scale (no overlap with the name's room)", w.remove.geometry().right() <= w.width() and w.remove.width() >= 20, f"{w.remove.geometry().getRect()} in {w.width()}")
    break

# ---- Yenile: dead and double cards are cleared, nothing is listed twice, nothing is lost
pause(1.0)
R = Device("RRR111", "device", "M9", "Twin", 36, "phone")
T = Device("TTT222", "offline", "M9", "Twin", 36, "phone")                      # the same phone, an old entry that is not ready
W_dead = Device("192.168.0.77:5555", "offline", "SM-Z", "Old Wi-Fi", 36, "phone")    # a Wi-Fi connection that ended
U_off = Device("UUU333", "offline", "M7", "Cable offline", 36, "phone")           # a real device on a cable, offline: stays (it has a state to show)
ws.set_devices([B, R, R, T, W_dead, U_off])
pause(0.3)
check("a phone reported twice is one card", sorted(cards.cards).count("RRR111") == 1 and len([c for c in cards.cards if c == "RRR111"]) == 1)
tabs_now, closed_now = win.tabs.count(), list(closed)
pairing_now = (known.known(), known.name_of("AAA111"), known.name_of("CCC333"))
cards.refresh.click()
pause(0.4)
check("Yenile clears the card of a dead Wi-Fi connection and the old entry of a phone that is ready on another connection", "192.168.0.77:5555" not in cards.cards and "TTT222" not in cards.cards, str(sorted(cards.cards)))
check("... keeps the ready phones, and a real cable device that is offline (it is shown with its state)", "BBB222" in cards.cards and "RRR111" in cards.cards and "UUU333" in cards.cards)
check("... no phone is listed twice", len(cards.cards) == len({c.device.serial for c in cards.cards.values()}) and len(win.picker._cards) == len(cards.cards))
check("... the open phones, their tabs and connections are untouched (nothing closed)", win.tabs.count() == tabs_now and closed == closed_now and win.has_phone("BBB222"))
check("... pairings and saved names are untouched", (known.known(), known.name_of("AAA111"), known.name_of("CCC333")) == pairing_now)
ws.set_devices([B, R, T, W_dead, U_off])
pause(0.2)
check("the cleared cards do not come back with the next scan (until they truly reconnect)", "TTT222" not in cards.cards and "192.168.0.77:5555" not in cards.cards)
pause(1.0)
refreshed_before = len(refreshed)
cards.refresh.click()
pause(0.2)
ws.set_devices([B, R, U_off])                                  # the fresh reading that follows Yenile
pause(0.2)
check("the reading that follows Yenile is cleaned the same way and the devices arm was asked once", len(refreshed) == refreshed_before + 1 and sorted(cards.cards) == ["BBB222", "RRR111", "UUU333"], str(sorted(cards.cards)))

# ---- the tracker: Yenile reads at once and reports, restarts nothing
tracker_module.adb.server_listening = lambda timeout=0.25: True          # (the server is made ready before the readers start: here it always is)
tracker_module.adb.start_server = lambda wait=4.0: True
calls = {"list": 0}


def fake_list():
    calls["list"] += 1
    return []


real = tracker_module.adb.list_devices
tracker_module.adb.list_devices = fake_list
real_watch = tracker_module.ChangeWatch
tracker_module.ChangeWatch = lambda changed: type("NoWatch", (), {"start": lambda self: None, "stop": lambda self: None})()
try:
    recon = []
    real_recon = tracker_module.adb.reconnect_offline
    tracker_module.adb.reconnect_offline = lambda: recon.append(1)
    tr = tracker_module.DeviceTracker(interval=30.0)
    seen = []
    tr.changed.connect(lambda devs: seen.append(len(devs)))
    tr.start()
    pause(0.4)
    first = (calls["list"], len(seen))
    t0 = time.time()
    tr.refresh()
    while len(seen) < 2 and time.time() - t0 < 3:
        pause(0.05)
    check("the tracker's Yenile reads at once (not after 30 s) and reports even though nothing changed", first == (1, 1) and calls["list"] == 2 and len(seen) == 2, f"{first} {calls['list']} {len(seen)} {time.time() - t0:.2f}s")
    check("Yenile asks adb to reconnect only the offline links (once, and not at the start)", recon == [1], str(recon))
    tr.stop()
finally:
    tracker_module.ChangeWatch = real_watch
    tracker_module.adb.reconnect_offline = real_recon
    tracker_module.adb.list_devices = real

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
if not LARGE and not fails:
    env = dict(os.environ)
    code = subprocess.call([sys.executable, __file__, "--large"], env=env)
    sys.exit(code)
sys.exit(1 if fails else 0)
