# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeping every connected phone's screen on (EKRAN-UYANIK-02):  python tools/awaketest.py   (no phone: made-up phones answer the settings commands)
  * with the switch on every connected phone is looked after, mirrored or not, cable or Wi-Fi, also the ones that connect later; no time limit of the program's own
  * only the screen timeout is touched (nothing wakes or unlocks a phone); the earlier value comes back on switch off, at program end, or at the next connection
  * a value the user changed meanwhile is never overwritten; a phone that refuses or shortens the value is left as it was and reported
  * a user who never turns the switch on causes no adb call at all
  * no phone waits for another, one phone on two connections is changed by one at a time, giving back is one command"""
import os
import re
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication  # noqa: E402

from kasamirror.arms.controls import ControlsArm, awake_keeper as ak  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.host import device_prefs  # noqa: E402
from kasamirror.ports import Device, texts  # noqa: E402

app = QApplication([])
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


texts.install(lambda key, **v: catalog.load("tr").get(key, key).format(**v))
MAX = 2_147_483_647


class Phones:
    """Made-up phones by adb serial: each has its own serial number (ro.serialno), a timeout, and may refuse or shorten a new value."""

    def __init__(self):
        self.phones: dict[str, dict] = {}
        self.log: list[tuple[str, str]] = []

    def add(self, serial, hw=None, timeout=30000, accepts=True, cap=None):
        self.phones[serial] = {"hw": hw or serial, "timeout": timeout, "accepts": accepts, "cap": cap, "reach": True}
        return self.phones[serial]

    def run(self, serial, command):
        self.log.append((serial, command))
        p = self.phones.get(serial)
        if p is None or not p["reach"]:
            return ""
        time.sleep(p.get("slow", 0))
        if command == ak.QUESTION:
            return f"{p['timeout']}\n{p['hw']}"
        written = re.fullmatch(r"settings put system screen_off_timeout (\d+); (.*)", command)
        if written and written[2] == ak.QUESTION:
            self.put(p, int(written[1]))
            return f"{p['timeout']}\n{p['hw']}"
        back = re.search(r'if \[ "\$p" = (\S+) \]; then case \$b in 2147483647\|3600000\) settings put system screen_off_timeout (\d+);;', command)
        if back and command == ak.give_back_command(back[1].strip("'"), int(back[2])):
            before = p["timeout"]
            if back[1].strip("'") == p["hw"] and before in (ak.FOREVER_MS, ak.EARLIER_MS):
                self.put(p, int(back[2]))
            return f"{before}\n{p['timeout']}\n{p['hw']}"
        return "unexpected"

    @staticmethod
    def put(p, value):
        if p["accepts"]:
            p["timeout"] = min(value, p["cap"]) if p["cap"] else value


def dev(serial, state="device", kind="phone"):
    return Device(serial, state, "SM-X", kind=kind)


def settle(keeper):
    keeper.wait(5)
    app.processEvents()


world = Phones()
usb = world.add("USBPHONE01", timeout=30000)
wifi = world.add("192.168.1.20:40000", hw="WIFIPHONE02", timeout=60000)
keeper = ak.AwakeKeeper(world.run)
messages = []
keeper.message.connect(lambda text, ms: messages.append(text))
keeper.set_devices([dev("USBPHONE01"), dev("192.168.1.20:40000")])
settle(keeper)
check("a user who never used the switch: no phone is asked anything", world.log == [] and ak.global_wanted() is None and keeper.wanted() is False)

keeper.set_enabled(True)
settle(keeper)
check("on: every connected phone (cable and Wi-Fi, none mirrored) gets the largest timeout Android takes, no shorter limit of our own", usb["timeout"] == MAX and wifi["timeout"] == MAX == ak.FOREVER_MS, f"{usb['timeout']} {wifi['timeout']}")
check("on: each earlier value is noted under the phone's own serial number", device_prefs.get("USBPHONE01", ak.PENDING) == "30000" and device_prefs.get("WIFIPHONE02", ak.PENDING) == "60000")
check("the switch is kept", ak.global_wanted() is True and keeper.wanted())

later = world.add("LATEPHONE03", timeout=15000)
other = world.add("NOAUTH0004")
tv = world.add("TVSET00005", timeout=1000)
keeper.set_devices([dev("USBPHONE01"), dev("192.168.1.20:40000"), dev("LATEPHONE03"), dev("NOAUTH0004", "unauthorized"), dev("TVSET00005", kind="tv")])
settle(keeper)
check("a phone connected later is looked after too", later["timeout"] == MAX and device_prefs.get("LATEPHONE03", ak.PENDING) == "15000")
check("a phone that is not authorised and a TV are left alone", other["timeout"] == 30000 and tv["timeout"] == 1000 and not any(s in ("NOAUTH0004", "TVSET00005") for s, _c in world.log))

keeper.set_enabled(False)
settle(keeper)
check("off: every phone has exactly its earlier value again, no note left", (usb["timeout"], wifi["timeout"], later["timeout"]) == (30000, 60000, 15000) and not any(device_prefs.get(h, ak.PENDING) for h in ("USBPHONE01", "WIFIPHONE02", "LATEPHONE03")))
commands = {c for _s, c in world.log}
check("only the screen timeout was ever read or written: nothing wakes, unlocks or presses a key", all("screen_off_timeout" in c and not re.search(r"\binput\b|\bwm\b|\bsvc\b|\bdumpsys\b|\bam\b|\bpm\b|settings (?:get|put) (?!system screen_off_timeout)", c) for c in commands), str(sorted(commands)[:3]))

# ---- out of reach when the switch goes off: done at the next connection
keeper.set_enabled(True)
settle(keeper)
usb["reach"] = False
keeper.set_devices([dev("192.168.1.20:40000"), dev("LATEPHONE03")])
keeper.set_enabled(False)
settle(keeper)
check("a phone that is gone keeps its note (nothing can be given back now)", usb["timeout"] == MAX and device_prefs.get("USBPHONE01", ak.PENDING) == "30000")
usb["reach"] = True
keeper.set_devices([dev("192.168.1.20:40000"), dev("LATEPHONE03"), dev("USBPHONE01")])
settle(keeper)
check("... and gets its value back when it connects again", usb["timeout"] == 30000 and device_prefs.get("USBPHONE01", ak.PENDING) == "")

# ---- the same phone over another connection
keeper.set_enabled(True)
settle(keeper)
air = world.add("192.168.1.30:41000", hw="USBPHONE01", timeout=MAX)
world.phones["192.168.1.30:41000"] = world.phones["USBPHONE01"]
keeper.set_devices([dev("192.168.1.30:41000")])
settle(keeper)
check("the same phone arriving over Wi-Fi keeps one note (not overwritten with our own value)", device_prefs.get("USBPHONE01", ak.PENDING) == "30000")
keeper.set_enabled(False)
settle(keeper)
check("... and over Wi-Fi gets the value it had on the cable", usb["timeout"] == 30000)

# ---- the user changes it while the switch is on
keeper.set_devices([dev("USBPHONE01")])
keeper.set_enabled(True)
settle(keeper)
usb["timeout"] = 120000                                         # set by the user on the phone
keeper.set_devices([])
keeper.set_devices([dev("USBPHONE01")])
settle(keeper)
check("a value the user set meanwhile is not overwritten when the phone reconnects", usb["timeout"] == 120000 and device_prefs.get("USBPHONE01", ak.PENDING) == "")
keeper.set_enabled(False)
settle(keeper)
check("... nor when the switch goes off", usb["timeout"] == 120000)
keeper.set_enabled(True)
settle(keeper)
check("turning the switch on again is a new wish: applied, the user's value is the one to give back", usb["timeout"] == MAX and device_prefs.get("USBPHONE01", ak.PENDING) == "120000")

# ---- the program ends, and starts again
keeper.shutdown()
check("at program end every connected phone gets its value back; the switch stays on", usb["timeout"] == 120000 and ak.global_wanted() is True)
again = ak.AwakeKeeper(world.run)
again.set_devices([dev("USBPHONE01")])
settle(again)
check("at the next start it is applied again", usb["timeout"] == MAX)
again.set_enabled(False)
settle(again)

# ---- refusing, shortening, silent, already never
for label, kw in (("refuses the value", {"accepts": False}), ("shortens the value", {"cap": 1_800_000})):
    w = Phones()
    p = w.add("PHONE-" + label[:3], timeout=30000, **kw)
    k = ak.AwakeKeeper(w.run)
    said = []
    k.message.connect(lambda text, ms: said.append(text))
    k.set_devices([dev("PHONE-" + label[:3])])
    k.set_enabled(True)
    settle(k)
    check(f"a phone that {label}: no limit of our own is accepted instead; its value is as before, nothing is noted, it is reported", p["timeout"] == 30000 and device_prefs.get("PHONE-" + label[:3], ak.PENDING) == "" and said and "kabul etmedi" in said[-1], f"{p['timeout']} {said}")
    k.set_enabled(False)
    settle(k)
w = Phones()
p = w.add("NEVER00006", timeout=MAX)
k = ak.AwakeKeeper(w.run)
k.set_devices([dev("NEVER00006")])
k.set_enabled(True)
settle(k)
k.set_enabled(False)
settle(k)
check("a phone already set to never is left exactly as it is", p["timeout"] == MAX and not any("put" in c for _s, c in w.log))
w = Phones()
w.add("SILENT0007")["reach"] = False
k = ak.AwakeKeeper(w.run)
k.set_devices([dev("SILENT0007")])
k.set_enabled(True)
settle(k)
check("a phone that does not answer is not written to", not any("put" in c for _s, c in w.log))
k.set_enabled(False)
settle(k)

# ---- what an earlier version left behind
w = Phones()
old = w.add("OLDPHONE08", timeout=ak.EARLIER_MS)
device_prefs.put("OLDPHONE08", ak.PENDING, "45000")
k = ak.AwakeKeeper(w.run)
k.set_devices([dev("OLDPHONE08")])
settle(k)
check("an earlier version's one-hour value still counts as ours: with the switch off the phone gets its own value back", old["timeout"] == 45000)

# ---- phones do not wait for each other; one phone on two connections; giving back is one command
w = Phones()
for n in range(4):
    w.add(f"FAST{n}XXXX", timeout=30000 + n)["slow"] = 0.15
k = ak.AwakeKeeper(w.run)
k.set_devices([dev(f"FAST{n}XXXX") for n in range(4)])
k.set_enabled(True)
settle(k)
w.log.clear()
t = time.monotonic()
k.shutdown()
took = time.monotonic() - t
check("four slow phones are given back together (one command each), not one after another", took < 0.45 and sorted(s for s, _c in w.log) == sorted(f"FAST{n}XXXX" for n in range(4))
      and [w.phones[f"FAST{n}XXXX"]["timeout"] for n in range(4)] == [30000, 30001, 30002, 30003], f"{took:.2f} s {len(w.log)} commands")
k.set_enabled(False)
settle(k)
for attempt in range(8):                                       # the same phone over cable and Wi-Fi, both connections at once, in both speeds
    w = Phones()
    one = w.add("TWICEPHONE9", timeout=45000)
    w.phones["10.0.0.9:5555"] = one
    one["slow"] = 0.002 * attempt
    k = ak.AwakeKeeper(w.run)
    k.set_devices([dev("TWICEPHONE9"), dev("10.0.0.9:5555")])
    k.set_enabled(True)
    settle(k)
    noted = device_prefs.get("TWICEPHONE9", ak.PENDING)
    on = one["timeout"]
    k.set_enabled(False)
    settle(k)
    if not (on == MAX and noted == "45000" and one["timeout"] == 45000 and device_prefs.get("TWICEPHONE9", ak.PENDING) == ""):
        break
check("one phone on two connections at once: its earlier value is never lost (8 tries)", on == MAX and noted == "45000" and one["timeout"] == 45000, f"{attempt} {on} {noted} {one['timeout']}")
w = Phones()
first = w.add("10.0.0.7:5555", hw="FIRSTPHONE1", timeout=20000)
k = ak.AwakeKeeper(w.run)
k.set_devices([dev("10.0.0.7:5555")])
k.set_enabled(True)
settle(k)
second = {"hw": "OTHERPHONE2", "timeout": MAX, "accepts": True, "cap": None, "reach": True}
w.phones["10.0.0.7:5555"] = second                             # another phone answers on the same address
k.set_enabled(False)
settle(k)
check("another phone on the same address is never given the first phone's value; the first one's note stays", second["timeout"] == MAX and device_prefs.get("FIRSTPHONE1", ak.PENDING) == "20000")
device_prefs.put("FIRSTPHONE1", ak.PENDING, "")

# ---- a mirrored phone is served over its open connection; the adb command stays as the way back
class Link:
    """The helper's side of one phone (server awake.ScreenTimeoutArm): the timeout and serial number; a write only if the value is still the one named."""
    def __init__(self, phone, silent=(), refuses=False):
        self.p, self.silent, self.refuses, self.asked = phone, set(silent), refuses, []

    def screen_timeout(self):
        self.asked.append("read")
        return None if "read" in self.silent else (self.p["timeout"], self.p["hw"])

    def set_screen_timeout(self, value, expected=None):
        self.asked.append("write")
        if "write" in self.silent:
            return None
        if self.refuses or expected is not None and self.p["timeout"] != expected:
            return False, self.p["timeout"], self.p["hw"]
        Phones.put(self.p, value)
        return True, self.p["timeout"], self.p["hw"]


for label, kw, shell_used in (("answers", {}, False), ("says nothing", {"silent": ("read", "write")}, True), ("reads but cannot write", {"refuses": True}, True),
                              ("loses the answer to a write", {"silent": ("write",)}, True)):
    w = Phones()
    p = w.add("MIRRORED001", timeout=33000)
    link = Link(p, **kw)
    k = ak.AwakeKeeper(w.run, helper=lambda serial, link=link: link)
    k.set_devices([dev("MIRRORED001")])
    k.set_enabled(True)
    settle(k)
    on, noted = p["timeout"], device_prefs.get("MIRRORED001", ak.PENDING)
    k.shutdown()
    check(f"a mirrored phone whose connection {label}: applied and given back, the note cleared" + ("" if shell_used else ", no adb command at all"),
          on == MAX and noted == "33000" and p["timeout"] == 33000 and device_prefs.get("MIRRORED001", ak.PENDING) == "" and bool(w.log) == shell_used and link.asked, f"{on} {noted} {p['timeout']} {len(w.log)} {link.asked}")
    k.set_enabled(False)
    settle(k)
w = Phones()
p = w.add("MIRRORED002", timeout=34000)
link = Link(p)
k = ak.AwakeKeeper(w.run, helper=lambda serial: link)
k.set_devices([dev("MIRRORED002")])
k.set_enabled(True)
settle(k)
p["timeout"] = 120000                                           # the user changes it, then the program closes
k.shutdown()
check("over the connection too, a value the user set is never overwritten", p["timeout"] == 120000 and device_prefs.get("MIRRORED002", ak.PENDING) == "" and not w.log)
k.set_enabled(False)
settle(k)

# ---- the arm, the texts
from kasamirror.arms.workspace import menus  # noqa: E402
check("the controls arm gives the one keeper; the View menu has no entry for it", isinstance(ControlsArm().awake_keeper(), ak.AwakeKeeper) and "awake.toggle" not in menus.LAYOUT["view"])
check("the owner's Turkish words", catalog.load("tr")["awake.toggle"] == "Telefon ekranını uyanık tut" and catalog.load("tr")["awake.tip"] == "Bağlı telefonların ekranlarının otomatik olarak kapanmasını önler. Ekranı manuel olarak kapatmanızı engellemez.")
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
check("its texts exist in all 15 languages, the removed ones are gone", all(catalog.load(c).get(k) for c in codes for k in ("awake.toggle", "awake.tip", "awake.failed")) and not any(k in catalog.load(c) for c in codes for k in ("awake.on", "awake.already")))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
