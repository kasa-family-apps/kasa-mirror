# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The two-way clipboard and the person's own clipboard, on a connected test phone:  python tools/clipboardtest.py <serial>
Only made-up text is used. The computer's clipboard and the phone's clipboard text are put back afterwards."""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
os.environ["KASA_MIRROR_AGENT_PIPE_TAG"] = "-clip-%d" % os.getpid()
os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()
from PySide6.QtCore import QMimeData, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.agent_client import Client  # noqa: E402
from kasamirror.host import adb, save_places  # noqa: E402

serial = sys.argv[1]
failed = []


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        failed.append(label)


rig = Rig("en")
app = rig.app
pc = QGuiApplication.clipboard()
saved = QMimeData()
now = pc.mimeData()
for f in now.formats():
    saved.setData(f, now.data(f))


def pause(s=0.3):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def run(fn):
    box = {}
    t = threading.Thread(target=lambda: box.update(r=fn()), daemon=True)
    t.start()
    while t.is_alive():
        pause(0.01)
    return box.get("r")


tab = None
phone_before = None
shots = Path(tempfile.mkdtemp())
try:
    dev = next(d for d in adb.list_devices() if d.serial == serial)
    rig.window.set_devices([dev])
    tab = rig.open(dev)
    end = time.time() + 40
    while time.time() < end and not tab.canvas.native_size()[0]:
        pause(0.3)
    link = tab.link
    phone_before = run(link.clipboard_text)
    check("the phone's clipboard can be read", phone_before is not None)
    text = "KASA test panosu ğüşıöç 日本語 ✓ %d" % int(time.time())
    check("computer to phone: text is put on the phone's clipboard", run(lambda: link.set_clipboard_text(text)))
    check("phone to computer: the same text is read back, every letter", run(link.clipboard_text) == text)
    pc.setText("person's own text")
    pause(1.5)
    check("nothing is watched: the computer's clipboard does not change by itself", pc.text() == "person's own text")
    tab.action_map()["clip.get"].trigger()
    pause(2.0)
    check("the menu entry brings the phone's clipboard to the computer", pc.text() == text, pc.text())
    pc.setText("person's own text")
    tab.action_map()["clip.copy"].trigger()
    pause(2.5)
    check("Ctrl+C with nothing selected on the phone leaves the computer's clipboard alone", pc.text() == "person's own text", pc.text())
    tab.link.set_target
    from PySide6.QtTest import QTest  # noqa: E402
    sent = []
    real_tap = link.tap_key
    link.tap_key = lambda code, meta=0: sent.append((code, meta))
    tab.canvas.setFocus()
    rig.window.activateWindow()
    pause(0.5)
    QTest.keyClick(tab.canvas, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    pause(2.0)
    link.tap_key = real_tap
    check("Ctrl+C in the picture goes to the phone as Ctrl+C", [c for c, _m in sent] == [31], str(sent))

    # ---- the agent: its work leaves the person's clipboard alone, what it is asked to do works
    arm = rig.brain.agent
    check("the agent door opens", arm.start())
    save_places.set_folder(save_places.SHOTS, shots) if hasattr(save_places, "set_folder") else None
    c = Client(session=True)

    def call(cmd, **a):
        from kasamirror.arms.agent import guards
        guards.Guard.human_until.clear()
        guards.Guard.phone_human_until.clear()
        return run(lambda: c.call(cmd, a))

    pc.setText("person's own text")
    for cmd in ("phone.view", "phone.screenshot"):
        r = call(cmd, serial=serial)
        check(f"{cmd} leaves the computer's clipboard alone", r.get("ok") and pc.text() == "person's own text", str(r.get("error")))
    r = call("phone.region", serial=serial, x=0.0, y=0.0, w=1.0, h=0.1)
    pause(0.5)
    check("phone.region saves the file and leaves the clipboard alone", r.get("ok") and r.get("saved") and pc.text() == "person's own text", str({k: v for k, v in r.items() if k != "image"}))
    first = r.get("path")
    r = call("phone.region", serial=serial, x=0.0, y=0.0, w=1.0, h=0.1, copy=True)
    pause(0.5)
    check("phone.region with copy true puts it on the clipboard", r.get("ok") and pc.mimeData().hasImage(), str(r.get("error")))
    for p in (first, r.get("path")):
        if p:
            Path(p).unlink(missing_ok=True)                    # the files this test itself made
    pc.setText("person's own text")
    r = call("phone.set_clipboard", serial=serial, text="from the agent ✓")
    check("an agent sets the phone's clipboard", r.get("ok"), str(r))
    r = call("phone.clipboard", serial=serial)
    check("an agent reads it; the computer's clipboard is left alone", r.get("text") == "from the agent ✓" and pc.text() == "person's own text", str(r))
    r = call("phone.clipboard", serial=serial, copy_to_pc=True)
    check("with copy_to_pc it reaches the computer's clipboard", r.get("copied_to_pc") and pc.text() == "from the agent ✓", str(r))
    pc.setText("sent from the computer")
    r = call("phone.set_clipboard", serial=serial, from_pc=True)
    check("with from_pc the computer's text goes to the phone", r.get("ok") and run(link.clipboard_text) == "sent from the computer", str(r))
finally:
    if tab is not None and phone_before:
        run(lambda: tab.link.set_clipboard_text(phone_before))
    pc.setMimeData(saved)
    pause(0.5)
    rig.brain.shutdown()
print("\n" + ("ALL OK" if not failed else "FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
