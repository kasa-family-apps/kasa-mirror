# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""FIZIKSEL-EKRAN-01, without phones:  python tools/nophone.py physicalscreentest
The phone's physical screen dark while the mirroring goes on: the wire message (PC to phone and back), the question over the connection, the switch (it only darkens a screen that is on, the phone's
answer decides what it shows, a phone that cannot says so once, a second press while it answers changes nothing), the light given back when the connection ends, the switch in the Cihaz menu and
in KASA Control Center next to the power button (which stays what it was), and every word in 15 languages. The phone and its helper are stand-ins: no real phone, no real screen is touched."""
import os
import socket
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-ps-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()
from kasamirror.arms.language import LanguageArm, catalog  # noqa: E402
from kasamirror.arms.link import wire  # noqa: E402
from kasamirror.arms.link.phone_link import PhoneLink  # noqa: E402
from kasamirror.arms.link.requests import Requests  # noqa: E402
from kasamirror.arms.link.screen_requests import ScreenRequests  # noqa: E402
from kasamirror.arms.controls import ControlsFeature  # noqa: E402
from kasamirror.arms.controls import physical_screen as ps_mod  # noqa: E402
from kasamirror.arms.controls.physical_screen import PhysicalScreen  # noqa: E402
from kasamirror.arms.workspace.menus import LAYOUT  # noqa: E402
from kasamirror.ports import tr  # noqa: E402

language = LanguageArm(None)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s=0.15):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


# ================================================================================================ the wire
check("PC to phone: type 13, u32 request, u8 operation (0 read, 1 dark, 2 lit)", wire.pack_display(7, 1) == struct.pack(">BIB", 13, 7, 1) and wire.pack_display(7, 2)[-1] == 2)
a, b = socket.socketpair()
a.sendall(struct.pack(">BIBB", 13, 9, 0, 1))
check("phone to PC: type 13, u32 request, u8 status (0 done, 1 not supported, 2 failed), u8 state (0 dark, 1 lit)", wire.read_message(b) == ("display", (9, 0, 1)))
a.close()
b.close()

# ================================================================================================ the question over the connection
requests = Requests(timeout=0.5)
sent = []


def sender(number, op):
    sent.append((number, op))
    threading.Timer(0.05, lambda: requests.answer(number, (number, 0, 0 if op == 1 else 1))).start()
    return True


screen = ScreenRequests(requests, lambda n: True, lambda *a: True, send_display=sender)
check("a dark request is answered with (status, state) of the phone", screen.display(1) == (0, 0) and sent[-1][1] == 1)
check("a light request likewise", screen.display(2) == (0, 1))
check("no connection (nothing could be sent) and a helper that does not know the question are None, never a guess", ScreenRequests(requests, lambda n: True, lambda *a: True, send_display=lambda n, o: False).display(1) is None
      and ScreenRequests(requests, lambda n: True, lambda *a: True).display(1) is None)
slow = ScreenRequests(Requests(timeout=0.1), lambda n: True, lambda *a: True, send_display=lambda n, o: True)
check("a helper that is silent (an older one) is None after the short wait", slow.display(1) is None)

# ================================================================================================ the switch
ps_mod.VERIFY_WAIT = 0.01                      # (the tests do not wait for the real phone's pace)
ps_mod.SETTLE = 0.01


class Link(QObject):
    serial = "S1"
    session_started = Signal()
    session_ended = Signal()

    def __init__(self):
        super().__init__()
        self.wake = "mWakefulness=Awake"
        self.panel = ""                         # what `dumpsys SurfaceFlinger --displays` says ("" = not readable)
        self.replies = []
        self.ops = []

    def shell_result(self, command, timeout=10):
        if "SurfaceFlinger" in command:
            return self.panel
        return f"Power Manager State:\n  {self.wake}\n"

    def display_state(self, op=0):
        self.ops.append(op)
        r = self.replies.pop(0)
        return r() if callable(r) else r


def make():
    link = Link()
    ps = PhysicalScreen(link)
    log = {"checked": [], "enabled": [], "msg": []}
    ps.checked.connect(log["checked"].append)
    ps.enabled.connect(log["enabled"].append)
    ps.message.connect(lambda t, ms: log["msg"].append(t))
    return link, ps, log


def settle(ps):
    for _ in range(100):
        pause(0.03)
        if not ps._busy:
            break


link, ps, log = make()
link.replies = [(0, 0)]
ps.toggle(True)
settle(ps)
check("on: the phone is asked to darken (op 1) and answers dark: the switch shows it and says so", link.ops == [1] and log["checked"][-1] is True and tr("dark.on") in log["msg"])
link.replies = [(0, 1)]
ps.toggle(False)
settle(ps)
check("off: the light is asked for (op 2); the switch and the words follow the answer", link.ops == [1, 2] and log["checked"][-1] is False and tr("dark.off") in log["msg"])

link, ps, log = make()
link.wake = "mWakefulness=Asleep"
ps.toggle(True)
settle(ps)
check("a phone that sleeps is NOT asked (nothing is woken or lit for the person): the switch stays off and says what to do", link.ops == [] and log["checked"][-1] is False and tr("dark.asleep") in log["msg"])

link, ps, log = make()
link.replies = [(1, 2)]
ps.toggle(True)
settle(ps)
check("a phone that cannot: said once in plain words, the switch goes back and is disabled; nothing else changes", log["checked"][-1] is False and log["enabled"] == [False] and tr("dark.unsupported") in log["msg"])

link, ps, log = make()
link.replies = [(2, 1)]
ps.toggle(True)
settle(ps)
check("a refused request leaves the switch as it was and says so", log["checked"][-1] is False and tr("dark.failed") in log["msg"] and not log["enabled"])
link.replies = [None]
ps.toggle(True)
settle(ps)
check("no answer at all leaves it as it was and says so", log["checked"][-1] is False and tr("dark.no_answer") in log["msg"])

link, ps, log = make()
gate = threading.Event()
link.replies = [lambda: (gate.wait(1.0) and (0, 0)) or (0, 0)]
ps.toggle(True)
pause(0.1)
ps.toggle(True)
ps.toggle(False)
gate.set()
settle(ps)
check("a second press while the phone is still answering changes nothing (one request only)", link.ops == [1], str(link.ops))
before = list(link.ops)
ps.toggle(True)
check("the switch showing what the phone said does not ask again (the echo of its own change)", link.ops == before)

# ================================================================================================ FIZIKSEL-EKRAN-02: the real state, and a renewed connection
OFF, ON = "Display 1 (HWC display 0)\n    powerMode=OFF\nDisplay 2 (Virtual)\n    powerMode=ON\n", "Display 1 (HWC display 0)\n    powerMode=ON\nDisplay 2 (Virtual)\n    powerMode=ON\n"
link, ps, log = make()
link.panel, link.replies = OFF, [(0, 0)]
ps.toggle(True)
settle(ps)
check("a darkening is read back from the phone's display service: the panel is OFF, so it is shown dark (wanted and actual both true)", link.ops == [1] and log["checked"][-1] is True and ps.wanted and ps.actual)

link, ps, log = make()
link.panel, link.replies = ON, [(0, 0), (0, 1)]
ps.toggle(True)
settle(ps)
check("a darkening that 'was done' but did not take effect (the panel is still ON) is NEVER shown as dark: the helper is told to forget it, the switch stays off and says why", link.ops == [1, 2] and log["checked"][-1] is False and not ps.actual and not ps.wanted and tr("dark.not_effective") in log["msg"], str((link.ops, log["checked"], log["msg"])))
check("and that phone is not asked again: the switch rests", log["enabled"] == [False], str(log["enabled"]))

link, ps, log = make()
link.panel, link.replies = "", [(0, 0)]
ps.toggle(True)
settle(ps)
check("a phone that does not print its panel state in a readable way: the helper's word stands", link.ops == [1] and ps.actual)

def settle_both(ps):
    for _ in range(120):
        pause(0.03)
        if not ps._busy:
            break

# the connection is renewed (a change of resolution or quality): the choice is kept and applied again by itself
link, ps, log = make()
link.panel, link.replies = OFF, [(0, 0), (0, 0)]
ps.toggle(True)
settle(ps)
link.session_ended.emit()
pause(0.05)
check("while the connection is renewed the switch keeps showing the choice (no flicker), and what is real is tracked apart: wanted true, actual false", log["checked"][-1] is True and ps.wanted and not ps.actual)
link.session_started.emit()
settle_both(ps)
check("the new connection darkens the screen again by itself (op 1 again), the state is dark again and the person is told", link.ops == [1, 1] and ps.actual and ps.wanted and log["checked"][-1] is True and tr("dark.again") in log["msg"], str(link.ops))

link, ps, log = make()
link.panel, link.replies = OFF, [(0, 0), (2, 1)]
ps.toggle(True)
settle(ps)
link.session_ended.emit()
link.session_started.emit()
settle_both(ps)
check("if the screen cannot be darkened again the switch shows what is TRUE (lit), is not shown as done, and says why; the wish is dropped", log["checked"][-1] is False and not ps.actual and not ps.wanted and tr("dark.reapply_failed") in log["msg"], str(log))

link, ps, log = make()
link.panel, link.replies = OFF, [(0, 0)]
ps.toggle(True)
settle(ps)
link.session_ended.emit()
link.wake = "mWakefulness=Asleep"
link.session_started.emit()
settle_both(ps)
check("a phone that sleeps when the connection is renewed is not woken or asked: the switch shows lit and says what to do", link.ops == [1] and not ps.actual and tr("dark.asleep") in log["msg"])

link, ps, log = make()
link.session_started.emit()
settle_both(ps)
check("a new connection with no wish for dark asks nothing", link.ops == [] and not log["msg"])

link, ps, log = make()
link.panel, link.replies = OFF, [(0, 0)]
ps.toggle(True)
settle(ps)
link.session_ended.emit()
ps.toggle(False)                                           # the person switches it off while the connection is being renewed
link.session_started.emit()
settle_both(ps)
check("a wish withdrawn while the connection is renewed is not applied again", link.ops == [1] and not ps.wanted)

link, ps, log = make()
link.panel, link.replies = OFF, [(0, 0), (0, 1)]
ps.toggle(True)
settle(ps)
ps.toggle(False)
settle(ps)
check("switching off: the light is asked for, wanted and actual both false, and a later new connection does not darken", link.ops == [1, 2] and not ps.wanted and not ps.actual)
link.session_started.emit()
settle_both(ps)
check("... (checked: no request after a plain switch-off)", link.ops == [1, 2])

from kasamirror.arms.link.phone_link import PhoneLink as _PL  # noqa: E402
check("the real connection class announces its sessions (session_started / session_ended) and forgets what it darkened when a session ends", hasattr(_PL, "session_started") and hasattr(_PL, "session_ended"))
src_text = (Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "link" / "phone_link.py").read_text(encoding="utf8")
check("... in the order: started when the helper is up; ended after the reading loop, with the darkened flag cleared first", "self.session_started.emit()" in src_text and src_text.index("self._display_dark = False                      # the helper gave") < src_text.index("self.session_ended.emit()"))

# ================================================================================================ the light comes back when the connection ends
class Channel:
    def __init__(self):
        self.sent = []

    def display_power(self, request, op):
        self.sent.append((request, op))
        return True


pl = PhoneLink.__new__(PhoneLink)
pl._display_dark = True
pl._stopping = threading.Event()
pl._pipeline = SimpleNamespace(stop=lambda: None)
pl._server = None
pl._channel = Channel()
pl.stop()
check("stopping the connection of a phone this program darkened gives the light back (op 2) before it closes", pl._channel.sent == [(0, 2)])
pl2 = PhoneLink.__new__(PhoneLink)
pl2._display_dark = False
pl2._stopping = threading.Event()
pl2._pipeline = SimpleNamespace(stop=lambda: None)
pl2._server = None
pl2._channel = Channel()
pl2.stop()
check("... and sends nothing for a phone it did not darken", pl2._channel.sent == [])
pl3 = PhoneLink.__new__(PhoneLink)
pl3._display_dark = False
pl3._screen = SimpleNamespace(display=lambda op: (0, 0 if op == 1 else 1))
check("the connection remembers what it darkened (and clears it when the light is back)", pl3.display_state(1) == (0, 0) and pl3._display_dark is True and pl3.display_state(2) == (0, 1) and pl3._display_dark is False)

# ================================================================================================ the menu and the Control Center
feature = ControlsFeature(Link(), SimpleNamespace(actions=lambda: [], close=lambda: None))
acts = {a.label: a for a in feature.actions()}
dark, power = acts.get("display.dark"), acts.get("nav.power")
check("the switch is its own action, checkable, with a KEIS symbol, next to the power button which is unchanged", dark is not None and dark.checkable and dark.icon == "smartphone-off" and power is not None
      and power.label == "nav.power" and dark.label != power.label)
device_menu = LAYOUT["device"]
check("it stands in the Cihaz menu right after the power button", "display.dark" in device_menu and device_menu.index("display.dark") == device_menu.index("nav.power") + 1)

import json  # noqa: E402
bad = []
keys = ["display.dark", "display.dark_tip", "cc.screen", "cc.screen_lit", "cc.screen_dark", "dark.not_effective", "dark.reapply_failed", "dark.again", "dark.on", "dark.off", "dark.asleep", "dark.no_answer", "dark.unsupported", "dark.failed"]
for code in catalog.CODES:
    data = json.loads((Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales" / f"{code}.json").read_text(encoding="utf8"))
    if any(not data.get(k) for k in keys):
        bad.append(code)
check("every word of the switch exists in all 15 languages", not bad, str(bad))

print("\nFAILED: " + ", ".join(fails) if fails else "\nALL OK")
sys.exit(1 if fails else 0)
