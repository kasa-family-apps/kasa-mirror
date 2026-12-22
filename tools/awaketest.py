# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeping every connected phone's screen on (UYANIK-TUT-02):  python tools/awaketest.py   (no phone: made-up phones and made-up sessions)
  * with the switch on every connected phone is signalled "in use", mirrored or not, cable or Wi-Fi, also the ones that connect later; nothing on a phone is ever written
  * the interval is a third of the phone's own screen timeout, at most 15 s, 2 s when it is not known, and follows a timeout that changes while the phone is in use
  * a mirrored phone is served over its open connection, a phone that is not over a picture-less session that is given up as soon as the phone is mirrored
  * the signals end with the switch, the phone and the program; a phone that cannot be kept on is reported once
  * what earlier versions changed (the screen timeout) is given back once, only while it is still their value; a phone out of reach keeps its note; a user who never used the switch costs no adb call"""
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication  # noqa: E402

from kasamirror.arms.controls import ControlsArm, awake_keeper as ak, awake_restore as rs, awake_signal as sig  # noqa: E402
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
sig.MIN_INTERVAL, sig.SAFE_INTERVAL, sig.RETRY = 0.01, 0.04, 0.05           # the real values are seconds; the test runs in a few milliseconds each


def until(predicate, seconds=3.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def dev(serial, state="device", kind="phone"):
    return Device(serial, state, "SM-X", kind=kind)


class Session:
    """A made-up picture-less session: opened, answers keep_active with the phone's timeout, closed."""
    made: list = []
    fail_open = set()
    refuse = set()
    timeouts: dict = {}

    def __init__(self, serial):
        self.serial, self.opened, self.closed, self.signals, self.stamps, self.alive = serial, False, False, 0, [], False
        Session.made.append(self)

    def open(self):
        if self.serial in Session.fail_open:
            raise RuntimeError("cannot start")
        self.opened = self.alive = True

    def keep_active(self):
        self.signals += 1
        self.stamps.append(time.monotonic())
        return (self.serial not in Session.refuse, Session.timeouts.get(self.serial, 150))

    def close(self):
        self.closed, self.alive = True, False


def sessions_of(serial):
    return [s for s in Session.made if s.serial == serial]


class Link:
    """A mirrored phone's open connection."""
    def __init__(self, timeout=150, refuse=False):
        self.signals, self.timeout, self.refuse, self.stamps = 0, timeout, refuse, []

    def keep_active(self):
        self.signals += 1
        self.stamps.append(time.monotonic())
        return (not self.refuse, self.timeout)


def reset():
    Session.made.clear()
    Session.fail_open.clear()
    Session.refuse.clear()
    Session.timeouts.clear()


# ---- the interval: a third of the phone's own timeout, at most 15 s, 2 s when not known
fast = (0.01, 0.04, 0.05)                                                        # the test's own small values
sig.MIN_INTERVAL, sig.SAFE_INTERVAL = 1.0, 2.0
check("a third of the screen timeout (30 s: 10 s, lock screen 5 s: 1.67 s)", abs(sig.interval_for(30000) - 10.0) < 1e-9 and abs(sig.interval_for(5000) - 5 / 3) < 1e-9)
check("at most 15 s however long the timeout (1 min, 10 min, never)", sig.interval_for(60000) == 15.0 == sig.interval_for(600000) == sig.interval_for(MAX))
check("a very short timeout is followed no closer than a second", sig.interval_for(1500) == 1.0)
check("2 s when the phone does not say (unknown, 0, negative)", sig.interval_for(None) == sig.interval_for(-1) == sig.interval_for(0) == 2.0)
sig.MIN_INTERVAL, sig.SAFE_INTERVAL = fast[0], fast[1]

# ---- a user who never used the switch and owes nothing: no adb command, no session
commands = []
keeper = ak.AwakeKeeper(lambda serial, command: commands.append((serial, command)) or "", session=Session)
keeper.set_devices([dev("USBPHONE01"), dev("192.168.1.20:40000")])
time.sleep(0.2)
check("a user who never used the switch and owes no phone anything: no adb command, no session, no thread", commands == [] and Session.made == [] and ak.global_wanted() is None and keeper.wanted() is False)

# ---- on: every connected phone is signalled, nothing is written
keeper.set_enabled(True)
Session.timeouts.update({"USBPHONE01": 600, "192.168.1.20:40000": 300})        # milliseconds: intervals of 0.2 s and 0.1 s would be real (a third), 0.01 s with the test's floor
check("the switch is kept", ak.global_wanted() is True and keeper.wanted())
check("on: every connected phone (cable and Wi-Fi, none mirrored) is signalled over a picture-less session of its own",
      until(lambda: sessions_of("USBPHONE01") and sessions_of("192.168.1.20:40000") and sessions_of("USBPHONE01")[0].signals >= 3 and sessions_of("192.168.1.20:40000")[0].signals >= 3))
later_phone = "LATEPHONE03"
keeper.set_devices([dev("USBPHONE01"), dev("192.168.1.20:40000"), dev(later_phone), dev("NOAUTH0004", "unauthorized"), dev("TVSET00005", kind="tv")])
check("a phone connected later is kept on too; a phone that is not authorised and a TV are left alone",
      until(lambda: sessions_of(later_phone) and sessions_of(later_phone)[0].signals >= 2) and not sessions_of("NOAUTH0004") and not sessions_of("TVSET00005"))
check("one session per phone, not one per signal", all(len(sessions_of(s)) == 1 for s in ("USBPHONE01", "192.168.1.20:40000", later_phone)))
check("nothing on any phone was asked or written (no adb command at all)", commands == [], str(commands[:2]))

# ---- the interval follows the phone's own timeout while it is in use
s_usb = sessions_of("USBPHONE01")[0]
Session.timeouts["USBPHONE01"] = 150                                           # a third of 150 ms is 0.05 s
time.sleep(0.15)
mark = len(s_usb.stamps)
time.sleep(0.6)
gaps = [b - a for a, b in zip(s_usb.stamps[mark:], s_usb.stamps[mark + 1:])]
check("the interval follows a timeout that changes meanwhile (about 0.05 s for 150 ms)", len(gaps) >= 5 and 0.03 < sum(gaps) / len(gaps) < 0.09, f"{len(gaps)} gaps, mean {sum(gaps) / max(1, len(gaps)):.3f}")
Session.timeouts["USBPHONE01"] = -1                                            # not known any more
time.sleep(0.15)
mark = len(s_usb.stamps)
time.sleep(0.6)
gaps = [b - a for a, b in zip(s_usb.stamps[mark:], s_usb.stamps[mark + 1:])]
check("when the phone does not say, the safe interval is used (0.04 s in the test)", len(gaps) >= 8 and 0.025 < sum(gaps) / len(gaps) < 0.07, f"{len(gaps)} gaps, mean {sum(gaps) / max(1, len(gaps)):.3f}")

# ---- a phone that goes: its signals and its session end
keeper.set_devices([dev("192.168.1.20:40000"), dev(later_phone)])
check("a phone that went is let go: its session is closed and no signal follows", until(lambda: s_usb.closed))
count = s_usb.signals
time.sleep(0.2)
check("... no more signals", s_usb.signals == count)
keeper.set_devices([dev("USBPHONE01"), dev("192.168.1.20:40000"), dev(later_phone)])
check("... and when it comes back it is kept on again (a new session)", until(lambda: len(sessions_of("USBPHONE01")) == 2 and sessions_of("USBPHONE01")[1].signals >= 2))

# ---- mirrored: the open connection carries it, the picture-less session is given up; unmirrored: a session again
links = {}
mirrored = ak.AwakeKeeper(lambda serial, command: commands.append((serial, command)) or "", helper=lambda serial: links.get(serial), session=Session)
reset()
Session.timeouts["MIRRORED001"] = 150
mirrored.set_devices([dev("MIRRORED001")])
mirrored.set_enabled(True)
check("not mirrored: a picture-less session carries the signals", until(lambda: sessions_of("MIRRORED001") and sessions_of("MIRRORED001")[0].signals >= 2))
link = Link()
links["MIRRORED001"] = link
check("then mirrored: the signals go over the open connection and the picture-less session is closed", until(lambda: link.signals >= 3 and sessions_of("MIRRORED001")[0].closed))
made = len(sessions_of("MIRRORED001"))
time.sleep(0.2)
check("... while mirrored no session is made again", len(sessions_of("MIRRORED001")) == made)
links.clear()
check("the mirror ends: a picture-less session takes over again", until(lambda: len(sessions_of("MIRRORED001")) == made + 1 and sessions_of("MIRRORED001")[-1].signals >= 2))
mirrored.set_enabled(False)
check("off: the signals stop and the session is closed", until(lambda: all(s.closed for s in sessions_of("MIRRORED001"))))
count = (link.signals, sum(s.signals for s in sessions_of("MIRRORED001")))
time.sleep(0.2)
check("... nothing is signalled any more", (link.signals, sum(s.signals for s in sessions_of("MIRRORED001"))) == count and not [c for c in commands if "put" in c[1]])

# ---- the program ends: everything ends with it
reset()
keeper2 = ak.AwakeKeeper(lambda serial, command: "", session=Session)
keeper2.set_devices([dev("ENDING00001"), dev("ENDING00002")])
keeper2.set_enabled(True)
until(lambda: sessions_of("ENDING00001") and sessions_of("ENDING00002") and sessions_of("ENDING00001")[0].signals >= 1)
t = time.monotonic()
keeper2.shutdown()
took = time.monotonic() - t
count = sum(s.signals for s in Session.made)
time.sleep(0.2)
check("program end: every session is closed at once and the signals stop (the phone's own timeout is in force again)", all(s.closed for s in Session.made) and sum(s.signals for s in Session.made) == count and took < 2.5, f"{took:.2f} s")
check("... the switch stays on for the next start", ak.global_wanted() is True)
keeper2.set_enabled(False)
check("the switch off is kept", ak.global_wanted() is False and not keeper2.wanted())

# ---- a phone that cannot be kept on is reported once and left alone
for label, setup in (("has no such call (refuses the signal)", lambda s: Session.refuse.add(s)), ("cannot start the session", lambda s: Session.fail_open.add(s))):
    reset()
    said = []
    k = ak.AwakeKeeper(lambda serial, command: "", session=Session)
    k.message.connect(lambda text, ms: said.append(text))
    setup("PICKY00001")
    k.set_devices([dev("PICKY00001")])
    k.set_enabled(True)
    ok = until(lambda: bool(said))
    time.sleep(0.4)
    check(f"a phone that {label}: reported once, no limit of our own put in its place", ok and len(said) == 1 and "kabul etmedi" in said[0], str(said))
    k.set_enabled(False)
Session.refuse.clear()
Session.fail_open.clear()

# ---- what earlier versions changed is given back, once, only while it is still theirs
class Phones:
    """Made-up phones by adb serial: each has its own serial number (ro.serialno) and a timeout."""

    def __init__(self):
        self.phones: dict[str, dict] = {}
        self.log: list[tuple[str, str]] = []

    def add(self, serial, hw=None, timeout=30000):
        self.phones[serial] = {"hw": hw or serial, "timeout": timeout, "reach": True}
        return self.phones[serial]

    def run(self, serial, command):
        self.log.append((serial, command))
        p = self.phones.get(serial)
        if p is None or not p["reach"]:
            return ""
        if command == rs.QUESTION:
            return f"{p['timeout']}\n{p['hw']}"
        back = re.search(r'if \[ "\$p" = (\S+) \]; then case \$b in 2147483647\|3600000\) settings put system screen_off_timeout (\d+);;', command)
        if back and command == rs.give_back_command(back[1].strip("'"), int(back[2])):
            before = p["timeout"]
            if back[1].strip("'") == p["hw"] and before in (rs.FOREVER_MS, rs.EARLIER_MS):
                p["timeout"] = int(back[2])
            return f"{before}\n{p['timeout']}\n{p['hw']}"
        return "unexpected"


def settle(k):
    k.wait(5)
    app.processEvents()


reset()
world = Phones()
last = world.add("OLDUSB00001", timeout=rs.FOREVER_MS)
device_prefs.put("OLDUSB00001", rs.PENDING, "30000")
wifi = world.add("192.168.1.20:40000", hw="OLDWIFI0002", timeout=rs.EARLIER_MS)
device_prefs.put("OLDWIFI0002", rs.PENDING, "60000")
user = world.add("USERSET0003", timeout=120000)
device_prefs.put("USERSET0003", rs.PENDING, "45000")
k = ak.AwakeKeeper(world.run, session=Session)
k.set_enabled(False)
k.set_devices([dev("OLDUSB00001"), dev("192.168.1.20:40000"), dev("USERSET0003")])
settle(k)
check("a previous version's value comes back (the switch is off now): cable, and Wi-Fi with the older one-hour value", last["timeout"] == 30000 and wifi["timeout"] == 60000, f"{last['timeout']} {wifi['timeout']}")
check("... and the notes are gone", device_prefs.get("OLDUSB00001", rs.PENDING) == "" and device_prefs.get("OLDWIFI0002", rs.PENDING) == "")
check("a value the user set since is never overwritten (the note is dropped)", user["timeout"] == 120000 and device_prefs.get("USERSET0003", rs.PENDING) == "")
check("giving back is one command after the question, and no signal session was made with the switch off", [c for s, c in world.log if s == "OLDUSB00001"].count(rs.QUESTION) == 1 and sum("put" in c for s, c in world.log if s == "OLDUSB00001") == 1 and not Session.made)

world = Phones()
away = world.add("OUTOFREACH01", timeout=rs.FOREVER_MS)
away["reach"] = False
device_prefs.put("OUTOFREACH01", rs.PENDING, "15000")
k = ak.AwakeKeeper(world.run, session=Session)
k.set_devices([dev("OUTOFREACH01")])
settle(k)
check("a phone that is out of reach keeps its note (nothing can be given back now)", away["timeout"] == rs.FOREVER_MS and device_prefs.get("OUTOFREACH01", rs.PENDING) == "15000")
away["reach"] = True
k.set_devices([])
k.set_devices([dev("OUTOFREACH01")])
settle(k)
check("... and gets its value back when it connects again", away["timeout"] == 15000 and device_prefs.get("OUTOFREACH01", rs.PENDING) == "")

world = Phones()
first = world.add("10.0.0.7:5555", hw="FIRSTPHONE1", timeout=20000)
device_prefs.put("FIRSTPHONE1", rs.PENDING, "20000")
other = world.add("OTHERPHONE2", timeout=rs.FOREVER_MS)
world.phones["10.0.0.7:5555"] = {"hw": "OTHERPHONE2", "timeout": rs.FOREVER_MS, "reach": True}       # another phone answers on that address
second = world.phones["10.0.0.7:5555"]
k = ak.AwakeKeeper(world.run, session=Session)
k.set_devices([dev("10.0.0.7:5555")])
settle(k)
check("another phone answering on the same address is never given the first phone's value; the first one's note stays", second["timeout"] == rs.FOREVER_MS and device_prefs.get("FIRSTPHONE1", rs.PENDING) == "20000")
device_prefs.put("FIRSTPHONE1", rs.PENDING, "")

# ---- the switch on with a phone that is owed something: given back, and the phone is signalled instead
reset()
world = Phones()
both = world.add("BOTHPHONE001", timeout=rs.FOREVER_MS)
device_prefs.put("BOTHPHONE001", rs.PENDING, "30000")
k = ak.AwakeKeeper(world.run, session=Session)
k.set_enabled(True)
k.set_devices([dev("BOTHPHONE001")])
settle(k)
check("switch on with a note from before: the phone's own timeout comes back and it is signalled instead", both["timeout"] == 30000 and until(lambda: sessions_of("BOTHPHONE001") and sessions_of("BOTHPHONE001")[0].signals >= 2))
check("... and no setting was written but that one give-back", sum("put" in c for _s, c in world.log) == 1)
k.set_enabled(False)

# ---- the arm, the texts
from kasamirror.arms.workspace import menus  # noqa: E402
check("the controls arm gives the one keeper; the View menu has no entry for it", isinstance(ControlsArm().awake_keeper(Session), ak.AwakeKeeper) and "awake.toggle" not in menus.LAYOUT["view"])
check("the owner's Turkish words", catalog.load("tr")["awake.toggle"] == "Telefon ekranını uyanık tut" and catalog.load("tr")["awake.tip"] == "Bağlı telefonların ekranlarının otomatik olarak kapanmasını önler. Ekranı manuel olarak kapatmanızı engellemez.")
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
check("its texts exist in all 15 languages", all(catalog.load(c).get(k) for c in codes for k in ("awake.toggle", "awake.tip", "awake.failed")))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
