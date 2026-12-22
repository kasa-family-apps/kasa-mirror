# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The layout of Settings > Bağlantı (BAGLANTI-POLISH-01):  python tools/connectiontest.py   (no phone; made-up devices and network answers)
  * the phones as a grid: three to a row, two, one; long names fade at the cut end and show whole on hover; icon, connection and real state kept
  * QR: state and time left, "Yeni kod" and "İptal" side by side right, same code size; pairing code: phone on top, address wide and code narrow, Pair bottom right
  * network list: phone icon, the remembered name of a phone paired here (else "Bilinmeyen cihaz"), its pairing state, the address; no identity tails; nothing is contacted
  * nothing needs a sideways scroll in any of the 15 languages"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtCore import QPoint  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.wireless import known  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import Device, texts  # noqa: E402

LISTED = ("adb-PAIRED00001-AaAaAa _adb-tls-connect._tcp 192.168.1.20:40001\n"
          "adb-STRANGER002-BbBbBb _adb-tls-connect._tcp 192.168.1.30:40002\n")
asked = []
adb.mdns_services = lambda: LISTED
adb.mdns_available = lambda: True
adb.connect = lambda *a, **k: asked.append(("connect", a)) or ""
adb.identity = lambda *a, **k: asked.append(("identity", a)) or ("", "")
rig = Rig()
app, brain = rig.app, rig.brain
brain.workspace.apply_look(app)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(seconds=0.15):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def at(widget, root):
    return widget.mapTo(root, QPoint(0, 0))


long_name = "Aile telefonu - salondaki çok uzun isimli Galaxy S25 Ultra yedek cihazı"
devices = [Device("R5CT000001", "device", "SM-A", name=long_name, kind="phone"), Device("R5CT000002", "device", "SM-B", name="S22", kind="phone"),
           Device("192.168.1.9:40000", "offline"), Device("R5CT000004", "device", "SM-D", name="Tablet", kind="tablet")]
brain.settings.open("connection")
win = brain.settings._window
win.resize(1080, 900)                                   # (the compact cards of the approved design need 660 px for three to a row)
brain.workspace.set_devices([Device(d.serial, "device") if d.serial == "192.168.1.9:40000" else d for d in devices])     # (it was connected, then dropped: only such a Wi-Fi entry has a card)
brain.workspace.set_devices(devices)
pump()
page = win.stack.currentWidget()
cards = page.devices
c = list(cards.cards.values())
check("normal width: three cards to a row", cards.columns == 3 and len({at(x, cards).y() for x in c[:3]}) == 1 and at(c[3], cards).y() > at(c[0], cards).y() and at(c[0], cards).x() < at(c[1], cards).x() < at(c[2], cards).x(), str([(at(x, cards).x(), at(x, cards).y()) for x in c]))
check("a long name is cut with a soft fade and shown whole on hover", c[0].name.is_cut() and c[0].name.toolTip() == " ".join(long_name.split()) and not c[1].name.is_cut() and c[1].name.toolTip() == "")
check("icon, connection kind and the real state stay", all(not x.icon.pixmap().isNull() for x in c) and "USB" in c[1].detail.text() and "Wi-Fi" in c[2].detail.text() and c[1].status.text() == "Hazır" and "Çevrimdışı" in c[2].status.text())
win.resize(780, 900)
pump()
narrow_two = cards.columns
win.resize(390, 900)
pump()
check("narrower: two cards, then one", narrow_two == 2 and cards.columns == 1 and len({at(x, cards).x() for x in cards.cards.values()}) == 1, f"{narrow_two} {cards.columns}")
win.resize(1080, 900)
pump()

# ---- QR
panel = page.wireless
panel.start_qr()
pump()
words_x, new_pos, cancel_pos = at(panel.qr_status, panel).x(), at(panel.qr_new, panel), at(panel.qr_cancel, panel)
check("QR: state and time on the left, New code and Cancel side by side on the right of the same row", not panel.qr_row.stacked() and words_x < new_pos.x() < cancel_pos.x() and abs(new_pos.y() - cancel_pos.y()) <= 3 and abs(at(panel.qr_status, panel).y() - new_pos.y()) < 60 and cancel_pos.x() + panel.qr_cancel.width() >= panel.qr_row.width() - 40, f"{words_x} {new_pos} {cancel_pos}")
pm = panel.qr_image.pixmap()
check("the code keeps its size", pm.width() / pm.devicePixelRatio() >= 200, str(pm.width() / pm.devicePixelRatio()))
panel.cancel_qr()
pump()
check("idle: no empty status lines take room", panel.qr_status.isHidden() and panel.qr_time.isHidden() and panel.qr_image.isHidden())

# ---- pairing code
phone, address, code, pair = (at(w, panel) for w in (panel.code_found, panel.address, panel.code, panel.pair_button))
check("pairing code: the phone choice on top across the card", phone.y() < address.y() and panel.code_found.width() > panel.address.width())
check("... address left and wide, the six digits right and narrow, on one row", address.y() == code.y() and address.x() < code.x() and panel.address.width() > 2 * panel.code.width(), f"{panel.address.width()} {panel.code.width()}")
check("... Pair at the bottom right", pair.y() > code.y() and pair.x() + panel.pair_button.width() >= code.x() + panel.code.width() - 4, f"{pair} {code}")

# ---- network list
known.remember("PAIRED00001")
check("a name is remembered only for a phone paired here", known.remember_name("PAIRED00001", "Salon\tTelefonu\n") and not known.remember_name("STRANGER002", "Yabancı") and known.name_of("PAIRED00001") == "SalonTelefonu" or known.name_of("PAIRED00001") == "Salon Telefonu", known.name_of("PAIRED00001"))
brain.wireless.set_devices([Device("adb-PAIRED00001-AaAaAa._adb-tls-connect._tcp", "device", "SM-A", name="Salon Telefonu")])
check("the name the connected phone itself reports is noted", known.name_of("PAIRED00001") == "Salon Telefonu")
brain.wireless.set_devices([Device("adb-STRANGER002-BbBbBb._adb-tls-connect._tcp", "device", "SM-B", name="Yabancı")])
check("... and never for a phone that was not paired here", known.name_of("STRANGER002") == "")
panel._refresh()
pump(0.6)
rows = [panel.net_list.itemWidget(panel.net_list.item(i)) for i in range(panel.net_list.count())]
check("each phone on the network is one compact row: name, pairing state, address", [(r.name.text(), r.state.text(), r.address.text()) for r in rows] == [("Salon Telefonu", "Bu bilgisayarla eşleştirilmiş", "192.168.1.20:40001"), ("Bilinmeyen cihaz", "Bu bilgisayarda eşleştirme kaydı yok", "192.168.1.30:40002")], str([(r.name.text(), r.state.text()) for r in rows]))
check("the icon is left, the address right; no identity tail is shown as a name", all(at(r.name, r).x() > 20 and at(r.address, r).x() > at(r.name, r).x() for r in rows) and not any("0001" in r.name.text() or "R002" in r.name.text() for r in rows))
check("the list is only as tall as its rows", panel.net_list.height() <= 2 * panel.net_list.sizeHintForRow(0) + 18, f"{panel.net_list.height()} {panel.net_list.sizeHintForRow(0)}")
check("nothing was connected to or asked to learn a name", asked == [], str(asked))
panel.net_list.setCurrentRow(1)
panel._refresh()
pump(0.6)
check("the chosen row stays chosen through the refreshes", panel.net_list.currentRow() == 1)
refresh, connect = at(panel.net_refresh, panel), at(panel.net_connect, panel)
check("Refresh and Connect side by side at the right", abs(refresh.y() - connect.y()) <= 3 and refresh.x() < connect.x() and connect.x() + panel.net_connect.width() >= panel.net_buttons.width() - 40, f"{refresh} {connect} {panel.net_buttons.width()}")
check("'El ile bağlantı adresi', the field and its Connect button on one row", panel.manual_title.text() == "El ile bağlantı adresi" and abs(at(panel.net_address, panel).y() - at(panel.net_address_connect, panel).y()) <= 4 and at(panel.net_address, panel).x() < at(panel.net_address_connect, panel).x())
known.forget_all()
check("forgetting the pairings forgets the names", known.name_of("PAIRED00001") == "")

# ---- widths and languages
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
too_wide = []
for lang in codes:
    brain.language.choose(lang)
    for width in (380, 520, 640, 860):
        win.resize(width, 800)
        panel.start_qr()
        pump(0.05)
        if page.horizontalScrollBar().maximum() > 0 or panel.width() > page.viewport().width():
            too_wide.append((lang, width, page.horizontalScrollBar().maximum()))
        panel.cancel_qr()
check("no sideways scroll in any language, 380 to 860 pixels, with a code on show", not too_wide, str(too_wide[:6]))
win.resize(380, 800)
pump()
check("narrow: the pairing fields and the QR row stack", panel.code_row.stacked() and panel.qr_row.stacked() and at(panel.code, panel).y() > at(panel.address, panel).y())
need = ["wifi.unknown_device", "wifi.state_paired", "wifi.state_unpaired", "wifi.manual_title"]
check("the new texts are in all 15 languages, the removed ones gone", all(catalog.load(x).get(k) for x in codes for k in need) and not any(k in catalog.load(x) for x in codes for k in ("wifi.phone_item", "wifi.address_connect")))
win.close()
brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", flush=True)
time.sleep(0.4)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
