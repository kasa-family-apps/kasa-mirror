# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Completed and incomplete ADB shell receipts after a transport error, and the questions over the mirroring connection (wire, matching of answers, silence). No phone."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms.controls.phone_rotation import ConnectedRotationLink, PhoneRotation, PENDING, KEYS, NOW, ROWS
from kasamirror.arms.link.phone_link import PhoneLink
from kasamirror.host import adb, device_prefs

ROW = "Row: 0 _id=42, value=1"


def child_with_receipt(*_args, **_kwargs):
    script = f"import sys,time; print({ROW!r}, flush=True); time.sleep(3)"
    return subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, encoding="utf-8", timeout=.8)


with patch.object(adb, "run", side_effect=child_with_receipt):
    assert PhoneLink("synthetic").shell_result(["verified-row"], timeout=.8) == ROW

for adapter in (PhoneLink, ConnectedRotationLink):
    link = adapter("synthetic")
    for output, expected in ((b"", ""), (ROW.encode(), ""), ((ROW + "\r\nfragment").encode(), ROW)):
        with patch.object(adb, "run", side_effect=subprocess.TimeoutExpired("fixture", 3, output=output)):
            assert link.shell_result(["reply"], timeout=3) == expected
    result = subprocess.CompletedProcess("fixture", 1, ROW + "\n", "")
    with patch.object(adb, "run", return_value=result):
        assert link.shell_result(["nonzero-after-reply"], timeout=3) == ROW


def check_rotation(fragment, expect_restore):
    link = PhoneLink("synthetic-" + fragment)
    angle = ["3", "41"]                                     # value, revision number

    def rows():
        return f"Row: 0 _id=4, name={KEYS[0]}, value=0\nRow: 1 _id={angle[1]}, name={KEYS[1]}, value={angle[0]}\n{ROWS}\n"

    def execute(args, serial, timeout):
        assert args[0] == "shell" and serial == link.serial
        command = args[-1]
        if f"put system {KEYS[1]} 1" in command:
            before = rows()
            angle[:] = ["1", "42"]
            second = {"complete": rows(), "truncated": rows()[:-1], "missing": ""}[fragment]
            raise subprocess.TimeoutExpired("fixture", timeout, output=(before + second).encode())
        assert f"put system {KEYS[1]} 3" in command, command
        before = rows()
        angle[:] = ["3", "43"]
        return subprocess.CompletedProcess("fixture", 0, before + f"0\n3\n{NOW}\n", "")

    with patch.object(adb, "run", side_effect=execute):
        feature = PhoneRotation(link)
        feature._turn_to(1)
        assert bool(device_prefs.get(link.serial, PENDING)) == expect_restore
        feature.close()
        assert angle[0] == ("3" if expect_restore else "1")
        assert not device_prefs.get(link.serial, PENDING)


with tempfile.TemporaryDirectory(prefix="rotation-receipt-") as temp:
    os.environ["LOCALAPPDATA"] = temp
    check_rotation("complete", True)
    check_rotation("truncated", False)
    check_rotation("missing", False)

# ---- over the mirroring connection
import socket  # noqa: E402
import struct  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

from kasamirror.arms.link import wire  # noqa: E402
from kasamirror.arms.link.rotation_requests import RotationRequests  # noqa: E402

assert wire.pack_rotation(5, 1, 1, 3, 66353) == struct.pack(">BIBBBq", 7, 5, 1, 1, 3, 66353) and len(wire.pack_rotation(1, 0, 0, 0, -1)) == 16
a, b = socket.socketpair()
a.sendall(struct.pack(">BIBBqBq", 7, 9, 0, 1, 66354, 254, -1) + struct.pack(">BIBBqBq", 7, 10, 2, 255, -1, 3, 12))
assert wire.read_message(b) == ("rotation", (9, 0, (("1", "66354"), ("null", ""))))
assert wire.read_message(b) == ("rotation", (10, 2, (("?", ""), ("3", "12"))))
a.close(), b.close()
sent = []
rows = (("0", "7"), ("1", "8"))


def send(request, op, key, value, expected):
    sent.append((op, key, value, expected))
    threading.Thread(target=lambda: (requests.answer((request + 999, 0, ())), requests.answer((request, 1 if value == 3 else 0, rows)))).start()
    return True


requests = RotationRequests(send, timeout=2.0)
assert requests.rows() == rows and requests.put(1, "1", ("0", "42")) == (True, rows) and requests.put(1, "3", ("null", "")) == (False, rows)
assert sent == [(0, 0, 0, -1), (1, 1, 1, 42), (1, 1, 3, -1)], sent
assert RotationRequests(lambda *a: False).rows() is None                    # no connection
t0 = time.monotonic()
assert RotationRequests(lambda *a: True, timeout=0.2).rows() is None and 0.15 < time.monotonic() - t0 < 1.0     # silence ends
quiet = RotationRequests(lambda *a: True, timeout=5.0)
threading.Timer(0.1, quiet.drop).start()
t0 = time.monotonic()
assert quiet.rows() is None and time.monotonic() - t0 < 1.0 and not quiet.requests.waiting                              # a lost connection ends the wait at once
assert PhoneLink("synthetic-offline").rotation_rows() is None
off = PhoneLink("synthetic-offline-2")
assert off.screenshot() is None and off.screen_timeout() is None and off.keep_active() is None
assert wire.pack_screenshot(3) == struct.pack(">BI", 8, 3) and wire.pack_timeout(4, 0, 0, -1) == struct.pack(">BIBii", 9, 4, 0, 0, -1) and wire.pack_keep_active(5) == struct.pack(">BI", 15, 5)
a, b = socket.socketpair()
a.sendall(struct.pack(">BIBI", 8, 11, 0, 4) + b"\x89PNG" + struct.pack(">BIBiB", 9, 12, 1, 600000, 3) + b"S22" + struct.pack(">BIBi", 14, 14, 0, 15000) + struct.pack(">BIBI", 8, 13, 0, wire.PICTURE_LIMIT + 1))
assert wire.read_message(b) == ("screenshot", (11, 0, b"\x89PNG")) and wire.read_message(b) == ("timeout", (12, 1, 600000, "S22")) and wire.read_message(b) == ("keep_active", (14, 0, 15000))
try:
    wire.read_message(b)
    raise AssertionError("an impossible length was accepted")
except RuntimeError:
    pass
a.close(), b.close()
from kasamirror.arms.link.requests import Requests  # noqa: E402
from kasamirror.arms.link.screen_requests import ScreenRequests  # noqa: E402

shared = Requests(timeout=1.0)
pictures = ScreenRequests(shared, lambda n: not threading.Thread(target=shared.answer, args=(n, (n, 0, b"png"))).start(),
                          lambda n, op, v, e: not threading.Thread(target=shared.answer, args=(n, (n, 0, 600000, "S"))).start(),
                          send_keep_active=lambda n: not threading.Thread(target=shared.answer, args=(n, (n, 0, 15000))).start())
assert pictures.picture() == b"png" and pictures.timeout() == (600000, "S") and pictures.keep_active() == (True, 15000)
failing = ScreenRequests(shared, lambda n: not threading.Thread(target=shared.answer, args=(n, (n, 2, b""))).start(), lambda *a: False)
assert failing.picture() is None and failing.timeout() is None and failing.keep_active() is None and not shared.waiting

print("ALL OK: complete receipt restores; truncated or missing receipt never overwrites the setting; questions over the connection are matched, end on silence and on loss")
