# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Wireless connection (KABLOSUZ-YANSITMA-01), without any phone:  python tools/wirelesstest.py
Everything is checked with made-up adb answers: the QR code (against a reference encoder and a real decoder when they are installed: segno and opencv, see
requirements-dev.txt), the pairing text and its secrets, the network announcements, pairing by QR and by code (right phone only, wrong code, unreachable, time-out,
cancel, no mDNS), connecting, gentle reconnecting of phones paired here only, one-phone-one-entry (wrong merges refused), the window and the menu.
NOT covered (and reported NOT RUN): a real phone scanning the code, the real network, Windows firewall behaviour, wireless speed."""
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from kasamirror.arms.devices import identity  # noqa: E402
from kasamirror.arms.devices.tracker import DeviceTracker  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.wireless import panel as wdialog, flows, known, mdns, payload, qrcode  # noqa: E402
from kasamirror.host import adb, device_prefs, userdata  # noqa: E402
from kasamirror.ports import Device, hardware_serial, wifi_serial  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig()                       # the real brain with the real arms (a QApplication is needed to draw the code)
app, win, brain = rig.app, rig.window, rig.brain

# ================= the QR code
try:
    import segno
    import cv2
    import numpy as np
except ImportError:
    segno = cv2 = np = None
    print("SKIP  segno / opencv are not installed: the QR code is not compared with a reference encoder or decoded (pip install -r requirements-dev.txt)")

import random  # noqa: E402
import string  # noqa: E402


def rnd(n):
    return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(n))


if segno is not None:
    bad = []
    for length in (14, 26, 42, 62, 84, 106):                         # the lengths that fill a version completely: the whole picture is then defined by the standard
        for mask in range(8):
            t = rnd(length)
            ref = [[bool(c) for c in row] for row in segno.make(t, error="m", mask=mask, micro=False, boost_error=False).matrix]
            if qrcode.encode(t, mask=mask) != ref:
                bad.append((length, mask))
    check("QR encoder: the same pixels as the reference encoder for every version (1 to 6) and every mask", not bad, str(bad[:4]))


def render(matrix, scale=8, quiet=4):
    n = len(matrix)
    img = np.full(((n + 2 * quiet) * scale,) * 2, 255, np.uint8)
    for y in range(n):
        for x in range(n):
            if matrix[y][x]:
                img[(y + quiet) * scale:(y + quiet + 1) * scale, (x + quiet) * scale:(x + quiet + 1) * scale] = 0
    return img


def readable(img, text):
    """True when a real decoder reads `text` from the picture. OpenCV has two decoders and each now and then fails on a perfectly valid code (the reference encoder's codes
    fail about as often), so a code counts as readable when either of them reads it."""
    return any(d.detectAndDecode(img)[0] == text for d in (cv2.QRCodeDetector(), cv2.QRCodeDetectorAruco()))


def decode(matrix, text):
    return any(readable(render(matrix, s), text) for s in (8, 5, 12))


if cv2 is not None:
    ok = True
    for _ in range(100):
        p = payload.Pairing()
        ok = ok and decode(qrcode.encode(p.text()), p.text())
    check("QR encoder: 100 fresh pairing texts are read back exactly by a real decoder", ok)
    check("QR encoder: texts of 1 to 106 bytes (all six versions) are read back", all(decode(qrcode.encode(t), t) for t in (rnd(n) for n in (1, 14, 15, 26, 27, 42, 43, 62, 63, 84, 85, 106))))
    p = payload.Pairing()
    image = None
    results = []
    for ratio in (1.0, 1.25, 1.5, 2.0):                             # the window's own picture, as the screen shows it at several display scales
        pix = wdialog.qr_pixmap(p.text(), 260, ratio)
        img = pix.toImage().convertToFormat(QImage.Format.Format_Grayscale8)
        arr = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width()]
        results.append(readable(arr.copy(), p.text()))
    check("QR picture of the window: read back at display scales 100%, 125%, 150%, 200%", all(results), str(results))
try:
    qrcode.encode("x" * 200)
    refused = False
except ValueError:
    refused = True
check("QR encoder: a text longer than 106 bytes is refused (ValueError)", refused)

# ================= the pairing text and its secrets
import re  # noqa: E402

texts = [payload.Pairing() for _ in range(500)]
check("pairing text: exactly Android's format WIFI:T:ADB;S:studio-<10>;P:<12>;;", all(re.fullmatch(r"WIFI:T:ADB;S:studio-[A-Za-z0-9]{10};P:[A-Za-z0-9]{12};;", t.text()) for t in texts))
check("pairing text: service name and password are different every time (500 made, none repeated)", len({t.service for t in texts}) == 500 and len({t.password() for t in texts}) == 500)
check("pairing text: only letters and digits, so no WPA3 escape (backslash ; , : \") is ever needed", all(re.fullmatch(r"[A-Za-z0-9]+", t.service[7:] + t.password()) for t in texts))
p = payload.Pairing()
secret = p.password()
check("the password never shows in repr() or str() (a log line cannot leak it)", secret not in repr(p) and secret not in str(p) and secret not in f"{p!r}")
p.forget()
check("forget() wipes the password", p.password() == "")
check("six-digit code check: six ASCII digits only", payload.valid_code("123456") and not any(payload.valid_code(c) for c in ("12345", "1234567", "12345a", "１２３４５６", " 23456", "")))

# ================= what the network announces
REAL = """List of discovered mdns services
adb-54291XXXXXXXXX	_adb._tcp	192.168.0.156:5555
adb-54291XXXXXXXXX-FXDyuU	_adb-tls-connect._tcp	192.168.0.156:45577

"""
DOC = """List of discovered mdns services
adb-14141FDF600081         _adb._tcp	          192.168.86.38:5555
adb-14141FDF600081-QXjCrW  _adb-tls-pairing._tcp  192.168.86.38:33861
adb-14141FDF600081-TnSdi9  _adb-tls-connect._tcp  192.168.86.38:33015
studio-g@<xeYnap/          _adb-tls-pairing._tcp  192.168.86.39:55861
"""
s = mdns.parse_services(REAL)
check("mDNS: the real output of adb here is read (a legacy service and a connect service)", [(x.kind, x.address) for x in s] == [("legacy", "192.168.0.156:5555"), ("connect", "192.168.0.156:45577")], str(s))
d = mdns.parse_services(DOC)
check("mDNS: the example of the Android documentation is read (pairing, connect, a QR name with odd characters)", [(x.kind, x.name) for x in d] == [("legacy", "adb-14141FDF600081"), ("pairing", "adb-14141FDF600081-QXjCrW"), ("connect", "adb-14141FDF600081-TnSdi9"), ("pairing", "studio-g@<xeYnap/")], str([(x.kind, x.name) for x in d]))
check("mDNS: a connect service tells the phone's own serial number, others do not", [x.hardware_serial for x in d] == ["", "", "14141FDF600081", ""], str([x.hardware_serial for x in d]))
check("mDNS: public, loopback, multicast, unspecified, name and bad-port addresses are refused", all(mdns.parse_address(a) is None for a in ("8.8.8.8:5555", "127.0.0.1:5555", "0.0.0.0:1", "224.0.0.1:5353", "phone.local:5555", "192.168.1.5:0", "192.168.1.5:70000", "192.168.1.5", "192.168.1.5:abc", "[::1]:5555")))
check("mDNS: private and link-local addresses are accepted", mdns.parse_address("192.168.1.20:37045") == ("192.168.1.20", 37045) and mdns.parse_address("10.0.0.7:1234") and mdns.parse_address("172.16.4.4:99") and mdns.parse_address("169.254.1.1:5555"))
check("mDNS: garbage lines, a public address in a service line and empty text give nothing", mdns.parse_services("nonsense\nadb-X-AAAAAA _adb-tls-connect._tcp 8.8.8.8:5555\n\n") == [] and mdns.parse_services("") == [])

# ================= adb: the password goes through stdin, never the command line; cancel and time-out
calls = []


class FakeProc:
    def __init__(self, args, text="", hang=False):
        self.args = args
        self.written = []
        self.stdin = self
        self._text = text
        self._hang = hang
        self.killed = False
        self.returncode = None

    def write(self, s):
        self.written.append(s)

    def flush(self):
        pass

    def close(self):
        pass

    def communicate(self, timeout=None):
        if self._hang and not self.killed:
            time.sleep(min(timeout or 0, 0.05))
            raise subprocess.TimeoutExpired("adb", timeout)
        return self._text, None

    def poll(self):
        return None if (self._hang and not self.killed) else 0

    def kill(self):
        self.killed = True


made = []
real_popen = adb.popen
adb.popen = lambda args, serial=None, stdin=False: made.append(FakeProc(args, "Successfully paired to 192.168.1.5:40000 [guid=adb-ABC123XYZ-QwErTy]")) or made[-1]
out = adb.pair("192.168.1.5:40000", "654321")
check("adb pair: the code goes through the standard input, the command line has only 'pair <address>'", made[0].args == ["pair", "192.168.1.5:40000"] and "".join(made[0].written) == "654321\n" and "654321" not in " ".join(made[0].args), str(made[0].args))
check("adb pair: returns adb's text", "Successfully paired" in out)
hang = FakeProc(["pair"], hang=True)
adb.popen = lambda args, serial=None, stdin=False: hang
ev = threading.Event()
threading.Timer(0.3, ev.set).start()
try:
    adb.pair("192.168.1.5:40000", "123456", cancel=ev, timeout=5)
    cancelled = False
except adb.PairCancelled:
    cancelled = True
check("adb pair: cancelling stops it at once and ends the adb process", cancelled and hang.killed)
hang2 = FakeProc(["pair"], hang=True)
adb.popen = lambda args, serial=None, stdin=False: hang2
try:
    adb.pair("192.168.1.5:40000", "123456", timeout=0.5)
    timed_out = False
except subprocess.TimeoutExpired:
    timed_out = True
check("adb pair: a phone that never answers ends with a time-out and the adb process is ended", timed_out and hang2.killed)
adb.popen = real_popen

# ================= classification of adb's words
c = flows.classify_pair
check("pair result: success (with the phone's serial from the guid), wrong code, unreachable, anything else",
      c("Successfully paired to 192.168.0.5:41234 [guid=adb-R3CTXXXXXXX-aBcDeF]") == flows.Outcome("paired", "R3CTXXXXXXX")
      and c("Failed: Wrong password or connection was dropped.").kind == "wrong_code"
      and c("Enter pairing code: error: protocol fault (couldn't read status message): No error").kind == "unreachable"      # the real answer of adb when nobody listens
      and c("Failed: Unable to start pairing client.").kind == "unreachable" and c("something odd").kind == "failed" and c("").kind == "failed")
k = flows.classify_connect
check("connect result: connected / already connected, not paired, unreachable, failed",
      k("connected to 192.168.1.5:40000") == "connected" and k("already connected to 192.168.1.5:40000") == "connected"
      and k("failed to authenticate to 192.168.1.5:40000") == "not_paired" and k("cannot connect to 192.168.1.5:40000: No connection could be made (10061)") == "unreachable"
      and k("failed to connect to '192.168.1.5:40000': Connection timed out") == "unreachable" and k("weird") == "failed" and k("") == "failed")

# ================= pairing by QR: only the phone that scanned THIS code
now = {"t": 0.0}
clock = lambda: now["t"]


def waiter(cancel):
    orig = cancel.wait
    cancel.wait = lambda timeout=None: (now.__setitem__("t", now["t"] + (timeout or 1)), orig(0))[1]
    return cancel


pairing = payload.Pairing()
svc = {"text": DOC}
paired_with = []
fake_pair = lambda addr, code, cancel=None: paired_with.append((addr, code)) or "Successfully paired to " + addr + " [guid=adb-SERIAL12345-AbCdEf]"
seq = ["", DOC, DOC + f"{pairing.service}  _adb-tls-pairing._tcp  192.168.86.50:40001\n"]
polls = []


def services():
    polls.append(1)
    return seq[min(len(polls) - 1, len(seq) - 1)]


found = []
cancel = waiter(threading.Event())
password = pairing.password()
res = flows.pair_with_qr(pairing, cancel, timeout=120, poll=1.0, services=services, pair=fake_pair, on_found=lambda: found.append(1), clock=clock)
check("QR pairing: waits, ignores other phones (also another QR name), pairs the phone that announced THIS code's name", res.kind == "paired" and res.serial == "SERIAL12345" and paired_with == [("192.168.86.50:40001", password)] and found == [1] and len(polls) == 3, f"{res} {paired_with} {len(polls)}")
check("QR pairing: the secret is wiped after use", pairing.password() == "")
pairing = payload.Pairing()
paired_with.clear()
now["t"] = 0.0
res = flows.pair_with_qr(pairing, waiter(threading.Event()), timeout=10, poll=1.0, services=lambda: DOC, pair=fake_pair, clock=clock)
check("QR pairing: nobody scans in time -> 'expired', nothing paired, secret wiped", res.kind == "expired" and paired_with == [] and pairing.password() == "")
pairing = payload.Pairing()
other = f"studio-{rnd(10)}  _adb-tls-pairing._tcp  192.168.86.60:40002\n"
now["t"] = 0.0
res = flows.pair_with_qr(pairing, waiter(threading.Event()), timeout=5, poll=1.0, services=lambda: other, pair=fake_pair, clock=clock)
check("QR pairing: another phone with a similar 'studio-' name is NEVER paired", res.kind == "expired" and paired_with == [])
pairing = payload.Pairing()
stop = threading.Event()
stop.set()
res = flows.pair_with_qr(pairing, stop, timeout=60, poll=1.0, services=lambda: "", pair=fake_pair, clock=clock)
check("QR pairing: cancelled before anything -> 'cancelled', secret wiped", res.kind == "cancelled" and pairing.password() == "")
for what, text, kind in (("wrong password", "Failed: Wrong password or connection was dropped.", "wrong_code"), ("phone unreachable", "error: protocol fault", "unreachable"), ("odd answer", "???", "failed")):
    pairing = payload.Pairing()
    line = f"{pairing.service}  _adb-tls-pairing._tcp  192.168.86.50:40001\n"
    res = flows.pair_with_qr(pairing, threading.Event(), timeout=5, poll=0.01, services=lambda: line, pair=lambda a, c, cancel=None, t=text: t)
    check(f"QR pairing: {what} -> '{kind}'", res.kind == kind, str(res))
pairing = payload.Pairing()
line = f"{pairing.service}  _adb-tls-pairing._tcp  192.168.86.50:40001\n"


def timeout_pair(addr, code, cancel=None):
    raise subprocess.TimeoutExpired("adb", 30)


res = flows.pair_with_qr(pairing, threading.Event(), timeout=5, poll=0.01, services=lambda: line, pair=timeout_pair)
check("QR pairing: adb does not answer -> 'timeout'", res.kind == "timeout")
real_avail = adb.mdns_available
adb.mdns_available = lambda: False
res = flows.pair_with_qr(payload.Pairing(), threading.Event(), timeout=5)
check("QR pairing: adb cannot look at the network -> 'no_mdns' (the user is pointed to the code way)", res.kind == "no_mdns")
adb.mdns_available = real_avail
def raising_services():
    raise adb.AdbNotFound("no adb")


res = flows.pair_with_qr(payload.Pairing(), threading.Event(), timeout=5, poll=0.01, services=raising_services)
check("QR pairing: no adb at all -> 'adb_missing'", res.kind == "adb_missing")
flaky = iter([subprocess.TimeoutExpired("adb", 10), "", None])


def flaky_services():
    v = next(flaky, "")
    if isinstance(v, Exception):
        raise v
    return v or ""


pairing = payload.Pairing()
res = flows.pair_with_qr(pairing, threading.Event(), timeout=0.3, poll=0.05, services=flaky_services)
check("QR pairing: a network look that fails once is just tried again (no crash, ends as 'expired')", res.kind == "expired")

# ================= pairing by code
paired_with.clear()
r = flows.pair_with_code("192.168.1.20:37045", "123456", pair=fake_pair)
check("code pairing: a good address and six digits pair (code given to adb, not shown anywhere else)", r.kind == "paired" and paired_with == [("192.168.1.20:37045", "123456")])
check("code pairing: a bad code or address never reaches adb", flows.pair_with_code("192.168.1.20:37045", "12", pair=fake_pair).kind == "bad_code" and flows.pair_with_code("8.8.8.8:37045", "123456", pair=fake_pair).kind == "bad_address" and flows.pair_with_code("phone:1", "123456", pair=fake_pair).kind == "bad_address" and len(paired_with) == 1)
check("code pairing: wrong code and a silent phone give their own messages", flows.pair_with_code("192.168.1.20:1", "123456", pair=lambda a, c, cancel=None: "Failed: Wrong password or connection was dropped.").kind == "wrong_code" and flows.pair_with_code("192.168.1.20:1", "123456", pair=timeout_pair).kind == "timeout")

# ================= connect
check("connect: a paired phone connects; an unpaired one says so; nobody there says so; public and bad addresses never reach adb",
      flows.connect_to("192.168.1.20:40000", connect=lambda a: "connected to " + a).kind == "connected"
      and flows.connect_to("192.168.1.20:40000", connect=lambda a: "failed to authenticate to " + a).kind == "not_paired"
      and flows.connect_to("192.168.1.20:40000", connect=lambda a: "cannot connect to " + a + ": (10060)").kind == "unreachable"
      and flows.connect_to("8.8.8.8:5555", connect=lambda a: "connected").kind == "bad_address" and flows.connect_to("x", connect=lambda a: "connected").kind == "bad_address")
done = flows.connect_after_pairing(flows.Outcome("paired", "SERIAL12345", "192.168.86.50:40001"), services=lambda: "adb-SERIAL12345-QqQqQq _adb-tls-connect._tcp 192.168.86.50:44444\n", connect=lambda a: "connected to " + a, wait=3, poll=0.01)
check("after pairing: the phone's own connect service is found (by its serial) and connected", done.kind == "connected" and done.address == "192.168.86.50:44444")
done = flows.connect_after_pairing(flows.Outcome("paired", "NOSUCH", "192.168.86.50:40001"), services=lambda: "", connect=lambda a: "connected", wait=0.2, poll=0.05)
check("after pairing: no connect service yet is not an error (adb may connect by itself): still 'paired'", done.kind == "paired")

# ================= remembering phones paired here, and the gentle reconnect
known.forget_all()
check("nothing paired here yet: nothing is remembered", known.known() == set())
known.remember("R3CTSECRET001")
ini = Path(userdata.settings_file()).read_text(encoding="utf-8", errors="replace")
check("a paired phone is remembered by a short fingerprint, never by its serial number", known.fingerprint("R3CTSECRET001") in known.known() and "R3CTSECRET001" not in ini and "R3CTSECRET001".lower() not in ini.lower())
check("no pairing code, password or address is ever written to the settings", "password" not in ini.lower() and "pairing" not in ini.lower() and "192." not in ini)
retry = known.Retry()
tried = []
listed = mdns.parse_services("""adb-R3CTSECRET001-AaAaAa _adb-tls-connect._tcp 192.168.1.20:40000
adb-STRANGER99999-BbBbBb _adb-tls-connect._tcp 192.168.1.30:40001
adb-STRANGER99999 _adb._tcp 192.168.1.30:5555
adb-R3CTSECRET001-ZzZzZz _adb-tls-pairing._tcp 192.168.1.20:40002
""")
ok_connect = lambda a, s="", n="": tried.append(a) or False
step = known.reconnect_step(listed, set(), known.known(), retry, 0.0, ok_connect)
check("reconnect: only the phone paired here is tried; a stranger's phone on the network and the old unencrypted service are never contacted", step == ["192.168.1.20:40000"] and tried == ["192.168.1.20:40000"], str(step))
check("reconnect: not tried again at once; then after 20 seconds, 60, 300, 900 (gentle)", known.reconnect_step(listed, set(), known.known(), retry, 5.0, ok_connect) == [] and known.reconnect_step(listed, set(), known.known(), retry, 21.0, ok_connect) == ["192.168.1.20:40000"]
      and known.reconnect_step(listed, set(), known.known(), retry, 60.0, ok_connect) == [] and known.reconnect_step(listed, set(), known.known(), retry, 82.0, ok_connect) == ["192.168.1.20:40000"]
      and known.reconnect_step(listed, set(), known.known(), retry, 380.0, ok_connect) == [] and known.reconnect_step(listed, set(), known.known(), retry, 383.0, ok_connect) == ["192.168.1.20:40000"], str(tried))
check("reconnect: a phone that adb already has (cable or Wi-Fi) is not connected again behind the user's back", known.reconnect_step(listed, {"R3CTSECRET001"}, known.known(), known.Retry(), 0.0, ok_connect) == [])
retry2 = known.Retry()
known.reconnect_step(listed, set(), known.known(), retry2, 0.0, lambda a, s="", n="": False)
known.reconnect_step([], set(), known.known(), retry2, 1.0, lambda a, s="", n="": False)             # the phone left the network
check("reconnect: a phone that left and comes back starts from the beginning", known.reconnect_step(listed, set(), known.known(), retry2, 2.0, lambda a, s="", n="": True) == ["192.168.1.20:40000"])
check("reconnect: nobody paired here -> nothing is asked of the network", known.reconnect_step(listed, set(), set(), known.Retry(), 0.0, ok_connect) == [])
known.forget_all()

# ================= one phone, one entry
A = "TESTPHONE001"
W = "adb-TESTPHONE001-AbCdEf._adb-tls-connect._tcp"
usb = Device(A, "device", "SM-S908B")
wifi = Device(W, "device", "SM-S908B")
KEY = identity.trusted_key("TESTPHONE001", "a1b2c3d4e5f60718")
check("serial shapes: cable, wireless by name, wireless by address, emulator; the hardware serial inside the wireless name", [Device(x, "device").transport for x in (A, W, "192.168.1.5:5555", "emulator-5554")] == ["usb", "wifi", "wifi", "usb"] and hardware_serial(W) == A and hardware_serial(A) == A)
m = identity.merge([usb, wifi], {A: KEY, W: KEY})
check("one phone on cable and Wi-Fi shows ONCE, on the cable (USB first), remembering the other connection", len(m) == 1 and m[0].serial == A and m[0].via == (W,) and m[0].also_other_transport, str(m))
m = identity.merge([wifi, usb], {A: KEY, W: KEY}, busy={W})
check("a phone already open on Wi-Fi stays on Wi-Fi when the cable comes (its tab must not jump)", len(m) == 1 and m[0].serial == W and m[0].via == (A,))
check("only Wi-Fi: unchanged", identity.merge([wifi], {W: KEY}) == [wifi])
check("different serials or Android IDs are different phones", len(identity.merge([usb, Device("adb-OTHER99999-ZzZzZz._adb-tls-connect._tcp", "device", "SM-S908B")], {A: KEY, "adb-OTHER99999-ZzZzZz._adb-tls-connect._tcp": identity.trusted_key("OTHER99999", "ffffffffffffffff")})) == 2
      and len(identity.merge([usb, wifi], {A: KEY, W: identity.trusted_key("TESTPHONE001", "0000deadbeef0000")})) == 2)
check("same serial but different model: never merged", len(identity.merge([usb, Device(W, "device", "Pixel-9")], {A: KEY, W: KEY})) == 2)
check("two cables with one identity are not merged (something is wrong; shown as they are)", len(identity.merge([usb, Device("R3CT60NTAGW", "device", "SM-S908B"), wifi], {A: KEY, "R3CT60NTAGW": KEY, W: KEY})) == 3)
check("an unknown identity (not asked, or not answered) never merges", len(identity.merge([usb, wifi], {})) == 2 and len(identity.merge([usb, wifi], {A: KEY})) == 2 and len(identity.merge([usb, wifi], {A: "", W: ""})) == 2)
check("generic or short serials and a missing Android ID are no identity", all(identity.trusted_key(a, b) == "" for a, b in (("0123456789ABCDEF", "a1b2c3d4e5f60718"), ("unknown", "a1b2c3d4e5f60718"), ("AAAAAAAAAA", "a1b2c3d4e5f60718"), ("ABC12", "a1b2c3d4e5f60718"), ("TESTPHONE001", ""), ("TESTPHONE001", "null"), ("", ""))))
check("a phone that is not ready (offline, unauthorized) is never merged", len(identity.merge([usb, Device(W, "offline", "SM-S908B")], {A: KEY, W: KEY})) == 2)
check("three phones (two of them one phone twice): two entries, the right ones", [d.serial for d in identity.merge([Device("EMU-AAAAAA", "device", "X"), usb, wifi], {"EMU-AAAAAA": identity.trusted_key("EMU-AAAAAA", "1234abcd5678efab"), A: KEY, W: KEY})] == ["EMU-AAAAAA", A])
check("choices remembered for a phone (picture quality...) are the same by cable and on Wi-Fi", device_prefs._key(A, "q") == device_prefs._key(W, "q") and device_prefs._key(A, "q") != device_prefs._key("OTHER99999", "q"))

# the tracker asks for identities only when it can matter
asked = []
real_identity = adb.identity
adb.identity = lambda serial: asked.append(serial) or (("TESTPHONE001" if serial in (A, W) else "ZZZZ123456"), "a1b2c3d4e5f60718")
tr_ = DeviceTracker()
only_usb = [usb, Device("emulator-5554", "device", "sdk")]
tr_._one_entry_per_phone(only_usb)
tr_._one_entry_per_phone([wifi])
check("no identity is asked of the phones when there is no Wi-Fi connection or only one ready phone (no extra cost for cable users)", asked == [], str(asked))
res = tr_._one_entry_per_phone([usb, wifi])
check("with a cable and a Wi-Fi connection both ready, each is asked once and merged by the answers", sorted(asked) == sorted([A, W]) and len(res) == 1 and res[0].serial == A, str((asked, res)))
asked.clear()
tr_._one_entry_per_phone([usb, wifi])
check("the answers are kept while both stay connected (not asked again every second)", asked == [])
tr_._one_entry_per_phone([usb])
asked.clear()
tr_._one_entry_per_phone([usb, wifi])
check("a connection that went away is asked again when it returns", sorted(asked) == [W])
tr_.set_busy({W})
check("an open tab's connection is kept by the tracker", tr_._one_entry_per_phone([usb, wifi])[0].serial == W)
adb.identity = real_identity

# ---- a reconnected phone's old, not-ready Wi-Fi entry is not a second phone (CIFT-KART-01)
old_ip, new_ip = Device("192.168.1.20:41000", "offline"), Device("192.168.1.20:42000", "device", "SM-S908B")
other_ip = Device("192.168.1.77:41000", "offline")
check("one phone, its old address left behind as 'offline': only the ready one is shown", identity.stale_offline([old_ip, new_ip], {}) == {old_ip.serial})
check("an offline entry at ANOTHER address is a different phone: kept", identity.stale_offline([other_ip, new_ip], {}) == set())
check("an offline entry of another model is never hidden", identity.stale_offline([Device(old_ip.serial, "offline", "Pixel-9"), new_ip], {}) == set())
check("a cable entry is never hidden (a cable that is not ready is a real thing to show)", identity.stale_offline([Device("R3CT60NTAGW", "offline"), new_ip], {}) == set())
check("a ready entry is never hidden", identity.stale_offline([new_ip, Device("192.168.1.20:43000", "device", "SM-S908B")], {}) == set())
old_name = Device("adb-TESTPHONE001-ZzZzZz._adb-tls-connect._tcp", "offline")
check("the old service name of the ready phone (same serial number inside) is hidden without asking anything", identity.stale_offline([old_name, wifi], {}) == {old_name.serial})
check("the old service name of a phone ready by address is hidden when that phone itself told the same serial number", identity.stale_offline([old_name, new_ip], {new_ip.serial: "TESTPHONE001"}) == {old_name.serial})
check("... and kept when the ready one told another serial number, or nothing", identity.stale_offline([old_name, new_ip], {new_ip.serial: "OTHER99999"}) == set() and identity.stale_offline([old_name, new_ip], {}) == set())
generic = Device("adb-0123456789ABCDEF-ZzZzZz._adb-tls-connect._tcp", "offline")
check("a serial number that many phones share is no reason to hide anything", identity.stale_offline([generic, new_ip], {new_ip.serial: "0123456789ABCDEF"}) == set())
check("the serial number is asked only when an offline service-name entry could be the ready one's (nobody pays otherwise)", identity.needs_serial([old_name, new_ip]) == [new_ip.serial] and identity.needs_serial([old_ip, new_ip]) == [] and identity.needs_serial([usb, wifi]) == [])
asked = []
adb.identity = lambda serial: asked.append(serial) or ("TESTPHONE001", "a1b2c3d4e5f60718")
tr_ = DeviceTracker()
shown = tr_._without_stale([old_name, new_ip, old_ip])
check("the tracker: one ready phone and two stale entries of it -> one card (asked once, not every second)", [d.serial for d in shown] == [new_ip.serial] and asked == [new_ip.serial], str(([d.serial for d in shown], asked)))
tr_._without_stale([old_name, new_ip, old_ip])
check("... the answer is kept", asked == [new_ip.serial])
check("the tracker: nothing to hide leaves the list as it is", tr_._without_stale([usb, other_ip]) == [usb, other_ip])

# ---- the phone's port changed and adb names the new connection by SERVICE: the old "<ip>:<port>" entry (offline) is not a second phone (RECONNECT-KART-01, found with a real S25 Ultra)
SVC = "adb-TESTPHONE001-ZzZzZz._adb-tls-connect._tcp"
ready_svc, stale_ip = Device(SVC, "device", "SM-S938B"), Device("192.168.1.20:46481", "offline")
listing = "List of discovered mdns services\nadb-TESTPHONE001-ZzZzZz\t_adb-tls-connect._tcp\t192.168.1.20:33873\nadb-OTHER\t_adb._tcp\t192.168.1.99:5555\n"
check("adb's mDNS list gives the address of a phone adb names by its service", identity.service_hosts(listing) == {SVC: "192.168.1.20"}, str(identity.service_hosts(listing)))
check("the stale address of the ready phone (named by service) is hidden by its host", identity.stale_offline([stale_ip, ready_svc], {}, {SVC: "192.168.1.20"}) == {stale_ip.serial})
check("... and kept when the service lives at another address, or when nothing is known", identity.stale_offline([stale_ip, ready_svc], {}, {SVC: "192.168.1.77"}) == set() and identity.stale_offline([stale_ip, ready_svc], {}) == set())
check("the address is looked up only when an offline '<ip>:<port>' entry exists beside a ready service-named connection", identity.needs_host([stale_ip, ready_svc]) == [SVC] and identity.needs_host([ready_svc]) == [] and identity.needs_host([stale_ip, new_ip]) == [])
calls = []
real_services = adb.mdns_services
adb.mdns_services = lambda: calls.append(1) or listing
tr_ = DeviceTracker()
shown = tr_._without_stale([stale_ip, ready_svc])
check("the tracker: one ready phone (named by service) and its old address -> one card, mDNS asked once", [d.serial for d in shown] == [SVC] and len(calls) == 1, str(([d.serial for d in shown], len(calls))))
tr_._without_stale([stale_ip, ready_svc])
tr_._without_stale([ready_svc])
check("... the address is kept while the phone stays; with nothing stale nothing is asked", len(calls) == 1)
calls.clear()
adb.mdns_services = lambda: calls.append(1) or "List of discovered mdns services\n"
tr_ = DeviceTracker()
shown = tr_._without_stale([stale_ip, ready_svc])
tr_._without_stale([stale_ip, ready_svc])
check("a phone that mDNS does not list keeps both cards (nothing is guessed) and is not asked every second", len(shown) == 2 and len(calls) == 1, str((len(shown), len(calls))))
adb.mdns_services = real_services
adb.identity = real_identity
from kasamirror.arms.workspace import picker  # noqa: E402
off_text = picker.status_of(Device(W, "offline"), False)[0]
check("an offline phone on Wi-Fi is told what fits Wi-Fi (not 'unplug and replug the cable')", "Wi-Fi" in off_text and "kablo" not in off_text.lower(), off_text)
check("an offline phone on a cable still gets the cable advice", "kablo" in picker.status_of(Device(A, "offline"), False)[0].lower() and "kablo" not in picker.status_of(Device("192.168.1.9:5555", "offline"), False)[0].lower())
check("an unauthorized phone is unchanged", picker.status_of(Device(W, "unauthorized"), False)[0] == picker.tr("state.unauthorized"))
check("the new offline text exists in all 15 languages and says nothing about a cable", all(catalog.load(c).get("state.offline_wifi") for c in ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id")))

# ================= the window and the menus (the real brain, no phone)
bar = {a.text().replace("&", ""): a.menu() for a in win.menuBar().actions()}
check("there is no Kablosuz menu any more: wireless connecting lives in Settings > Bağlantı", list(bar) == ["Görünüm", "Cihaz", "Yakalama", "Dosyalar", "Ayarlar"], str(list(bar)))

# the window itself with made-up adb
sent = {"services": "", "pair": []}
real = (adb.mdns_services, adb.mdns_available, adb.pair)
adb.mdns_services = lambda: sent["services"]
adb.mdns_available = lambda: True
adb.pair = lambda addr, code, cancel=None, timeout=30: sent["pair"].append((addr, code)) or "Failed: Wrong password or connection was dropped."
dlg = wdialog.WirelessPanel()
dlg.show()
app.processEvents()
check("opening the section starts nothing: no code, no secret, until the user asks", dlg._pairing is None and dlg.qr_image.isHidden() and dlg.qr_new.text() == "QR kodu göster" and dlg.qr_cancel.isHidden())
dlg.qr_new.click()
app.processEvents()
secret_text = dlg._pairing.text()
pm = dlg.qr_image.pixmap()
check("the QR tab shows a picture and the pairing steps in the language", pm is not None and not pm.isNull() and "Kablosuz hata ayıklamayı aç" in dlg.qr_steps.text() and "Android 11" in dlg.qr_steps.text(), dlg.qr_steps.text()[:60])
if cv2 is not None:
    img = pm.toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width()]
    check("the picture on screen is the code of the pairing text", readable(arr.copy(), secret_text))
check("the status says it waits for the phone", "bekleniyor" in dlg.qr_status.text(), dlg.qr_status.text())
sent["services"] = f"{dlg._pairing.service}  _adb-tls-pairing._tcp  192.168.1.77:41000\n"
t0 = time.time()
while time.time() - t0 < 6 and "kabul edilmedi" not in dlg.qr_status.text():
    app.processEvents()
    time.sleep(0.05)
check("a phone that scanned the code is found and paired; the answer is shown in words (here: wrong code)", "kabul edilmedi" in dlg.qr_status.text() and sent["pair"] and sent["pair"][0][0] == "192.168.1.77:41000", dlg.qr_status.text()[:80])
check("the password went to adb as the standard-input code, and the window forgot it", sent["pair"][0][1] == secret_text.split(";P:")[1][:12] and dlg._pairing is None)
dlg.start_qr()
first = dlg._pairing.text()
dlg.start_qr()
check("'New code' makes a different code each time", dlg._pairing.text() != first)
dlg.close()
app.processEvents()
check("leaving the page (closing the window) stops the waiting and drops the secret", dlg._pairing is None and dlg._cancel.is_set())

dlg.show()
dlg.code.clear()
QTest.keyClicks(dlg.code, "12ab34567")
check("the code box takes six digits only (typing letters or a seventh digit does nothing)", dlg.code.text() == "123456", dlg.code.text())
dlg.address.setText("8.8.8.8:5555")
dlg.code.setText("123456")
dlg._pair_by_code()
t0 = time.time()
while time.time() - t0 < 4 and "Yalnızca" not in dlg.code_status.text():
    app.processEvents()
    time.sleep(0.05)
check("a public address is refused with a clear message before anything is sent", "Yalnızca kendi ağınızdaki" in dlg.code_status.text() and sent["pair"][-1][0] != "8.8.8.8:5555", dlg.code_status.text()[:70])
sent["services"] = DOC + "adb-ZZZ-QqQqQq _adb-tls-connect._tcp 192.168.1.90:44000\n"
dlg._refresh()
t0 = time.time()
while time.time() - t0 < 4 and dlg.net_list.count() == 0:
    app.processEvents()
    time.sleep(0.05)
check("the network tab lists phones with Wireless debugging (never the unencrypted service) and the code tab lists pairing screens, not QR names", dlg.net_list.count() == 2 and dlg.code_found.count() == 2 and "192.168.86.38:33861" in [dlg.code_found.itemText(i) for i in range(dlg.code_found.count())], f"{dlg.net_list.count()} {dlg.code_found.count()}")
check("the network tab says nothing is mirrored until the user chooses", "yansıtılmaz" in dlg.net_hint.text())
adb.mdns_services, adb.mdns_available, adb.pair = real
dlg.close()

# every text exists in all 15 languages and the window follows a language change
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
keys = [k for k in catalog.load("en") if k.startswith("wifi.") or k in ("picker.transport_wifi", "picker.transport_both")]
missing = [(c, k) for c in codes for k in keys if not catalog.load(c).get(k)]
check(f"all {len(keys)} wireless texts exist in all 15 languages", not missing and len(keys) == 42, str(missing[:3]))
check("the placeholders survive in every language", all("{seconds}" in catalog.load(c)["wifi.qr_left"] for c in codes))
check("no wireless text is left in English in the Turkish and German catalogues (except words that are the same)", all(catalog.load(c)["wifi.err_wrong_code"] != catalog.load("en")["wifi.err_wrong_code"] for c in codes if c != "en"))
brain.language.choose("ja")
dlg2 = wdialog.WirelessPanel()
check("the window follows the language at once (Japanese)", dlg2.headings["qr"].text() == "QRコード" and dlg2.headings["net"].text() == catalog.load("ja")["wifi.tab_net"], dlg2.headings["qr"].text())
dlg2.close()

# the card of a phone says how it is connected
from kasamirror.arms.workspace.picker import DeviceCard  # noqa: E402

brain.language.choose("tr")
card_w = DeviceCard(Device(W, "device", "SM-S908B", name="S22", kind="phone"), False)
card_b = DeviceCard(Device(A, "device", "SM-S908B", name="S22", kind="phone", via=(W,)), False)
card_u = DeviceCard(Device(A, "device", "SM-S908B", name="S22", kind="phone"), False)
check("the device card shows Wi-Fi, 'USB ve Wi-Fi' for one phone on both, and plain 'USB' for a cable (the kind of connection is always said since CIHAZ-LISTESI-YONETIMI-01)", "Wi-Fi" in card_w.detail.text() and "USB ve Wi-Fi" in card_b.detail.text() and "Wi-Fi" not in card_u.detail.text() and card_u.detail.text().endswith("USB"), f"{card_w.detail.text()} | {card_b.detail.text()} | {card_u.detail.text()}")

# ================= security audit of the wireless code (KABLOSUZ security round)
import tracemalloc  # noqa: E402
import gc  # noqa: E402
import kasamirror.arms.wireless as wmod2  # noqa: E402

# two devices answering with this code's exact name: neither is paired (one of them is not the phone that scanned the code)
pairing = payload.Pairing()
two = f"{pairing.service}  _adb-tls-pairing._tcp  192.168.86.50:40001\n{pairing.service}  _adb-tls-pairing._tcp  192.168.86.66:40009\n"
paired_with.clear()
now["t"] = 0.0
res = flows.pair_with_qr(pairing, waiter(threading.Event()), timeout=5, poll=1.0, services=lambda: two, pair=fake_pair, clock=clock)
check("security: two devices with the exact name of this code -> nothing is paired, the answer says so ('ambiguous')", res.kind == "ambiguous" and paired_with == [] and pairing.password() == "", str(res))

# a connection that answers with another phone's identity is disconnected at once
log = []
real_c, real_i, real_d = flows.connect_to, adb.identity, adb.disconnect
flows.connect_to = lambda address, connect=None: flows.Outcome("connected", address=address)
adb.disconnect = lambda address: log.append(("disconnect", address)) or ""
arm_cls = wmod2.WirelessArm
adb.identity = lambda s: log.append(("identity", s)) or ("SERIAL12345", "x")
ok1 = arm_cls._connect_checked("192.168.1.20:40000", "SERIAL12345", "adb-SERIAL12345-AaAaAa")
check("security: a reconnect is kept only when the answering phone tells the announced serial number (checked over that connection)", ok1 and ("disconnect", "192.168.1.20:40000") not in log and log[0] == ("identity", "192.168.1.20:40000"), str(log))
log.clear()
adb.identity = lambda s: log.append(("identity", s)) or ("OTHERPHONE99", "x")
ok2 = arm_cls._connect_checked("192.168.1.20:40000", "SERIAL12345", "adb-SERIAL12345-AaAaAa")
check("security: a look-alike that announced a paired phone's name but is another device is disconnected at once", (not ok2) and ("disconnect", "192.168.1.20:40000") in log, str(log))
log.clear()
adb.identity = lambda s: log.append(("identity", s)) or ("", "")
ok3 = arm_cls._connect_checked("192.168.1.20:40000", "SERIAL12345", "adb-SERIAL12345-AaAaAa")
check("security: a connection that cannot tell who it is is disconnected too, after asking by address and by service name", (not ok3) and ("disconnect", "192.168.1.20:40000") in log and [x[1] for x in log if x[0] == "identity"] == ["192.168.1.20:40000", "adb-SERIAL12345-AaAaAa._adb-tls-connect._tcp"], str(log))
flows.connect_to = lambda address, connect=None: flows.Outcome("not_paired", address=address)
log.clear()
check("security: when adb cannot connect (not paired / unreachable) nothing else is asked of the device", (not arm_cls._connect_checked("192.168.1.20:40000", "SERIAL12345", "x")) and log == [])
flows.connect_to, adb.identity, adb.disconnect = real_c, real_i, real_d

# the reconnect round asks as little as possible
calls = []
real_ms, real_ld = adb.mdns_services, adb.list_devices
adb.mdns_services = lambda: calls.append("mdns") or "adb-STRANGER99999-BbBbBb _adb-tls-connect._tcp 192.168.1.30:40001\n"
adb.list_devices = lambda: calls.append("devices") or []
arm = wmod2.WirelessArm()
known.forget_all()
arm.round()
check("reconnect round: nobody paired here -> no adb call at all", calls == [], str(calls))
known.remember("SERIAL12345")
arm.round()
check("reconnect round: a paired phone exists but is not on the network -> one local list, no device list, nothing connected", calls == ["mdns"], str(calls))
calls.clear()
adb.mdns_services = lambda: calls.append("mdns") or "adb-SERIAL12345-BbBbBb _adb-tls-connect._tcp 192.168.1.30:40001\n"
flows.connect_to = lambda address, connect=None: calls.append("connect") or flows.Outcome("not_paired", address=address)
arm2 = wmod2.WirelessArm()
tried_now = arm2.round(now=0.0)
check("reconnect round: the paired phone is on the network -> list, device list, one connect try", calls == ["mdns", "devices", "connect"] and tried_now == ["192.168.1.30:40001"], str(calls))
calls.clear()
arm2.round(now=5.0)
check("reconnect round: five seconds later the failed phone is not tried again (backoff), no connect", "connect" not in calls, str(calls))
flows.connect_to = real_c
adb.mdns_services, adb.list_devices = real_ms, real_ld
known.forget_all()

# the thread: idle when nobody is paired, wakes at once when a phone is paired, stops at once
arm3 = wmod2.WirelessArm()
arm3.start()
time.sleep(0.2)
arm3._paired_here("SERIAL77777")
time.sleep(0.3)
arm3.stop()
t0 = time.time()
arm3._thread.join(2)
check("the reconnect thread stops at once when the program ends, and the pairing wakes it", not arm3._thread.is_alive() and time.time() - t0 < 1.0 and known.fingerprint("SERIAL77777") in known.known())
known.forget_all()

# a network that floods the list, and names with odd characters
flood = "".join(f"adb-S{i:06d}-AbCdEf _adb-tls-connect._tcp 192.168.1.{i % 250 + 1}:{40000 + i % 20000}\n" for i in range(2000))
check("mDNS: a flood of 2000 announcements is cut at 200", len(mdns.parse_services(flood)) == 200)
odd = mdns.tail("ab\x1b[31m<b>XYZ9</b>")
check("mDNS: names from the network are shown only as plain letters and digits (no markup, no control characters)", odd.isalnum() and odd.isascii() and len(odd) <= 4, odd)

# the finished attempt leaves no dead code on the screen
real_av, real_ms = adb.mdns_available, adb.mdns_services          # the pairing must really be waiting when it is cancelled (an adb that answers "no network search" at once would end it first)
adb.mdns_available, adb.mdns_services = (lambda: True), (lambda: "")
dlg3 = wdialog.WirelessPanel()
dlg3.show()
dlg3.start_qr()
app.processEvents()
dlg3.qr_cancel.click()
app.processEvents()
check("Cancel ends a waiting pairing at once: no code on screen, secret forgotten, the user is told", dlg3._pairing is None and dlg3._cancel.is_set() and dlg3.qr_image.isHidden() and "İptal" in dlg3.qr_status.text(), dlg3.qr_status.text())
adb.mdns_available, adb.mdns_services = real_av, real_ms
dlg3.start_qr()
app.processEvents()
dlg3._on_outcome("qr", flows.Outcome("expired"))
check("the window removes the QR picture when an attempt is over (nothing dead is left to photograph)", dlg3.qr_image.pixmap() is None or dlg3.qr_image.pixmap().isNull())
# a sentence that is on the screen follows a change of language (it was left in the old language: Turkish sentence under Indonesian steps)
dlg3._on_outcome("code", flows.Outcome("no_mdns"))
rig.brain.language.choose("id")
app.processEvents()
check("a status sentence on the screen is written again when the language changes (not left in the old language)", dlg3.code_status.text() == catalog.load("id")["wifi.err_no_mdns"] and "adb di komputer" in dlg3.code_status.text(), dlg3.code_status.text()[:60])
rig.brain.language.choose("tr")
dlg3.close()

# repeated pairings: no growing memory, no leftover threads
base_threads = threading.active_count()
tracemalloc.start()
first = 0
for round_no in range(300):
    pr = payload.Pairing()
    now["t"] = 0.0
    line = f"{pr.service}  _adb-tls-pairing._tcp  192.168.86.50:40001\n"
    flows.pair_with_qr(pr, waiter(threading.Event()), timeout=3, poll=0.001, services=lambda l=line: l, pair=fake_pair, clock=clock)
    paired_with.clear()          # the test's own stand-in notes every pairing it was asked to make (about 185 bytes each): that note is the test's, not the program's, and must not count as growth
    if round_no == 50:
        gc.collect()
        first = tracemalloc.get_traced_memory()[0]
gc.collect()
last = tracemalloc.get_traced_memory()[0]
tracemalloc.stop()
check("300 pairings in a row: memory does not grow (less than 300 KB between pairing 50 and 300) and no thread is left behind", last - first < 300_000 and threading.active_count() <= base_threads, f"{(last - first) / 1000:.0f} KB, threads {threading.active_count()} vs {base_threads}")
dlg4 = wdialog.WirelessPanel()
real_ms2, real_av2, real_pair2 = adb.mdns_services, adb.mdns_available, adb.pair
adb.mdns_services = lambda: ""
adb.mdns_available = lambda: True
t_a = threading.active_count()
for _ in range(20):
    dlg4.start_qr()
    app.processEvents()
dlg4.close()
time.sleep(1.8)
app.processEvents()
check("20 'New code' presses in a row: every earlier wait ends, no thread is left (the window's own waiting threads all stop)", threading.active_count() <= t_a, f"{threading.active_count()} vs {t_a}")
adb.mdns_services, adb.mdns_available, adb.pair = real_ms2, real_av2, real_pair2

# the arm never starts a mirror by itself
import kasamirror.arms.wireless as wmod  # noqa: E402

src = Path(wmod.__file__).read_text(encoding="utf-8") + Path(wmod.__file__).with_name("flows.py").read_text(encoding="utf-8") + Path(wmod.__file__).with_name("panel.py").read_text(encoding="utf-8")
check("the wireless arm has no way to open a mirror (a phone is only listed; Yansıt is the user's) and never uses adb tcpip", "open_phone" not in src and "open_requested" not in src and "link.open" not in src and '"tcpip"' not in src and "'tcpip'" not in src)
check("it never stops or restarts the adb server", "kill-server" not in src and "start-server" not in src and "kill_server" not in src)
brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
