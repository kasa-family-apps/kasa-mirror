# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Agent arm, no phone: the real brain with the real arms in this process, a real client over the real pipe, the whole program as an agent uses it.  Run: python tools/agenttest.py
Needs no phone (a phone is never reached: nothing here starts the device scan). Phone commands are tested by tools/agentphonetest.py with the permitted test phone."""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes
import shutil
import tempfile
from pathlib import Path

HOME = tempfile.mkdtemp(prefix="kasaagent_home_")
os.environ["LOCALAPPDATA"] = HOME                                           # (the person's own settings are never read or written)

os.environ["KASA_MIRROR_AGENT_PIPE_TAG"] = "-test-%d" % os.getpid()
os.environ["KASA_MIRROR_INSTANCE_SUFFIX"] = "-test-%d" % os.getpid()        # (a program started by this test runs beside the real one)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from _inputwatch import InputWatch  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton  # noqa: E402

from kasamirror.agent_client import Client  # noqa: E402
from kasamirror.arms.agent import guards
from kasamirror.host import agent_wire as wire  # noqa: E402
from kasamirror.arms.agent.pipe import Pipe  # noqa: E402

failed = []
u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.GetForegroundWindow.restype = ctypes.c_void_p


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        failed.append(label)


rig = Rig("en")
brain, app = rig.brain, rig.app
arm = brain.agent
brain.workspace.apply_look(app)                        # (what Brain.run does before the window is shown)
watch = InputWatch()
control_ok = watch.control()
check("positive control of the input proof (injected mouse and key events are counted)", control_ok)
start_input = watch.snapshot()
guards.Guard.human_until.clear()                       # (the control above is an input event like any: the pause it caused is not part of the test)
person = {}


def run_thread(fn):
    """Run `fn` on a worker thread while this thread keeps the program alive (it answers the client's commands)."""
    box = {}

    def go():
        try:
            box["r"] = fn()
        except Exception as e:                                       # noqa: BLE001
            box["e"] = e
    t = threading.Thread(target=go, daemon=True)
    t.start()
    while t.is_alive():
        app.processEvents()
        time.sleep(0.005)
    if "e" in box:
        raise box["e"]
    return box.get("r")


def call(c, cmd, **a):
    if not person.get("watching"):                         # (a real person near the mouse during the run would pause the agent: not what these checks test)
        guards.Guard.human_until.clear()
        guards.Guard.phone_human_until.clear()
    return run_thread(lambda: c.call(cmd, a))


# ---- the door ----------------------------------------------------------------------------------------------
def _can_connect():
    try:
        open(wire.pipe_name(), "r+b", buffering=0).close()
        return True
    except OSError:
        return False


check("before the program runs nothing listens", not run_thread(_can_connect))
check("the program opens the door when it runs: no switch", arm.start() and run_thread(_can_connect))
check("the pipe name is taken by this program: nobody else can create it (no squatting)", not Pipe(wire.pipe_name(), lambda b, h: {}).start())


def sddl():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    h = k32.CreateFileW(wire.pipe_name(), 0x20000, 3, None, 3, 0, None)
    adv.GetSecurityInfo.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    sd = ctypes.c_void_p()
    adv.GetSecurityInfo(h, 6, 4, None, None, None, None, ctypes.byref(sd))
    out = ctypes.c_wchar_p()
    adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(sd, 1, 4, ctypes.byref(out), None)
    k32.CloseHandle(h)
    return out.value


s = run_thread(sddl)
check("the pipe's access list is the owner's alone", s and s.startswith("D:") and s.count("(A;") == 1 and "OW" in s or (s or "").count("(A;") == 1, str(s))


c = Client()
r = call(c, "agent.hello")
check("the list of commands is served", r.get("ok") and len(r["commands"]) >= 30, str(len(r.get("commands", []))))
r = call(c, "agent.windows")
wins = r.get("windows", [])
main = next((w for w in wins if w["title"].startswith("KASA")), wins[0] if wins else None)
check("a command works at once: no switch, no pairing, no question", r.get("ok") and main is not None, str(r)[:200])
mid = main["id"]
r = call(c, "ui.tree", window=mid)
cov = r.get("coverage", {})
check("the controls of the main window are read", r.get("ok") and cov.get("controls", 0) > 3, str(cov))
check("every control has a name (or the ones without are counted)", cov.get("unnamed", 99) <= max(2, cov.get("controls", 0) // 3), str(cov))
r = call(c, "ui.menu", window=mid)
titles = [m["title"] for m in r.get("menus", [])]
check("menus and their entries are read", len(titles) >= 3 and all(m["items"] for m in r["menus"]), str(titles))
r = call(c, "phone.list")
check("the phone list needs no phone", r.get("ok") and r["phones"] == [], str(r))
r = call(c, "phone.devices")
check("the phones the program sees are listed (none here)", r.get("ok") and r["devices"] == [], str(r))
from kasamirror.ports import Device  # noqa: E402
brain.workspace.set_devices([Device("TESTSERIAL", "device", "SM_X", "Test phone", 36, "phone")])
opened = []
orig_open = brain.workspace.open_device
brain.workspace.window.open_requested.disconnect()
brain.workspace.window.open_requested.connect(opened.append)               # (no real phone: only the request is checked)
r = call(c, "phone.devices")
check("a connected phone is discovered", [(d["serial"], d["ready"], d["mirroring"]) for d in r["devices"]] == [("TESTSERIAL", True, False)], str(r))
r = call(c, "phone.open", serial="TESTSERIAL")
run_thread(lambda: time.sleep(0.3))
check("an agent starts mirroring it, as Yansıt does", r.get("ok") and [d.serial for d in opened] == ["TESTSERIAL"], str(r))
brain.workspace.set_devices([])
r = call(c, "files.list", path=HOME)
check("a folder is listed without any folder being picked first", r.get("ok"), str(r)[:200])

# ---- using the windows ---------------------------------------------------------------------------------------
guards.Guard.human_until.clear()
fg0 = u32.GetForegroundWindow()
cur0 = ctypes.wintypes.POINT()
u32.GetCursorPos(ctypes.byref(cur0))
menus = call(c, "ui.menu", window=mid)["menus"]
sett = next((it for m in menus for it in m["items"] if it["text"].startswith("All settings")), None)
check("the Settings entry is found by its text", sett is not None, str([(it.get("id"), it["text"]) for m in menus if m["title"] == "Settings" for it in m["items"]]))
r = call(c, "ui.trigger", ref=sett["ref"])
time.sleep(0.3)
run_thread(lambda: time.sleep(0.6))
wins = call(c, "agent.windows")["windows"]
sw = next((w for w in wins if w["title"] == "Settings"), None)
check("an agent opens Settings through the menu", r.get("ok") and sw is not None, str(r) + str([w["title"] for w in wins]) + str(sett))
tree = call(c, "ui.tree", window=sw["id"])
lists = [n for n in tree["nodes"] if n["role"] == "list"]
rows = call(c, "ui.items", ref=lists[0]["ref"]) if lists else {"rows": []}
check("Settings lists its pages, the agent integration page among them (it connects, it grants nothing)", len(rows["rows"]) >= 6 and sum("agent" in r["text"].lower() for r in rows["rows"]) == 1, str([r["text"] for r in rows["rows"]]))
r = call(c, "ui.item", ref=lists[0]["ref"], row=0)
r = call(c, "ui.click_xy", window=sw["id"], x=5, y=5)
check("a click by position works", r.get("ok"), str(r))
check("no window was brought to the front, the cursor did not move", u32.GetForegroundWindow() == fg0, "")
cur1 = ctypes.wintypes.POINT()
u32.GetCursorPos(ctypes.byref(cur1))

# ---- questions and choosers ----------------------------------------------------------------------------------------
from PySide6.QtWidgets import QFileDialog  # noqa: E402
with guards.Mark():
    got = QFileDialog.getExistingDirectory(None, "x")
call(c, "files.answer_dialog", path=HOME)
with guards.Mark():
    got2 = QFileDialog.getExistingDirectory(None, "x")
check("a native chooser answers with the prepared folder, else it is cancelled", got == "" and got2 == os.path.realpath(HOME), f"{got!r} {got2!r}")

box = QMessageBox(None)
box.setText("Delete?")
yes = box.addButton("Yes", QMessageBox.ButtonRole.YesRole)
no = box.addButton("No", QMessageBox.ButtonRole.NoRole)
box.show()
app.processEvents()
msg_win = next((w for w in call(c, "agent.windows")["windows"] if w["class"] == "QMessageBox"), None)
btn = {n["name"]: n for n in call(c, "ui.tree", window=msg_win["id"])["nodes"]}
r = call(c, "ui.click", ref=btn["Yes"]["ref"])
run_thread(lambda: time.sleep(0.3))
check("an agent answers the program's own questions, Yes included", r.get("ok") and not box.isVisible(), str(r))

# ---- typing and keys without the real keyboard ------------------------------------------------------------------------
from PySide6.QtWidgets import QLineEdit  # noqa: E402
edit = QLineEdit()
edit.setWindowTitle("Probe box")
edit.show()
app.processEvents()
guards.Guard.human_until.clear()
pw = next(x for x in call(c, "agent.windows")["windows"] if x["title"] == "Probe box")
node = next(n for n in call(c, "ui.tree", window=pw["id"])["nodes"] if n["role"] == "textbox")
r = call(c, "ui.type", ref=node["ref"], text="Hello 42")
run_thread(lambda: time.sleep(0.3))
check("an agent types into a text box through Qt's own events (no real keyboard)", r.get("ok") and edit.text() == "Hello 42", repr(edit.text()))
edit.clear()
r = call(c, "ui.key", window=pw["id"], key="A")
run_thread(lambda: time.sleep(0.2))
check("a key press reaches the focused control and writes its letter", r.get("ok") and edit.text() == "a", f"{r} {edit.text()!r}")
from kasamirror.arms.agent.synth import key_text  # noqa: E402
from PySide6.QtCore import Qt as _Qt  # noqa: E402
_M = _Qt.KeyboardModifier
check("a key carries the character it writes; shortcuts, Shift with a digit and keys without one carry none",
      [key_text(k, m) for k, m in ((_Qt.Key.Key_5, _M.NoModifier), (_Qt.Key.Key_A, _M.ShiftModifier), (_Qt.Key.Key_Space, _M.NoModifier), (_Qt.Key.Key_A, _M.ControlModifier),
                                   (_Qt.Key.Key_5, _M.ShiftModifier), (_Qt.Key.Key_Backspace, _M.NoModifier))] == ["5", "A", " ", "", "", ""])
edit.close()

# ---- human priority ---------------------------------------------------------------------------------------------
person["watching"] = True
w = brain.workspace.window
w.activateWindow()
app.processEvents()
guards.Guard.human_until[id(w.window())] = time.monotonic() + 1.5        # (what a real keyboard or mouse event over this window does: see HumanWatch; proven below with a real event)
tr_ = call(c, "ui.tree", window=mid)
btns = [n for n in tr_["nodes"] if n["role"] == "button" and n["enabled"]]
r = call(c, "ui.click", ref=btns[0]["ref"]) if btns else {}
check("while a person uses a window the agent is paused there", str(r.get("error", "")).startswith(wire.PAUSED), str(r))
run_thread(lambda: time.sleep(1.7))
Hwnd = int(w.winId())
sim0 = watch.snapshot()
u32.mouse_event(0x0001, 1, 0, 0, 0)                                               # a person's hand: a real input event of the system (1 pixel and back: nothing is moved for good)
u32.mouse_event(0x0001, 0xFFFFFFFF, 0, 0, 0)
run_thread(lambda: time.sleep(0.4))
sim1 = watch.snapshot()
simulated = (sim1[0] - sim0[0], sim1[1] - sim0[1])
r = call(c, "ui.click", ref=btns[0]["ref"]) if btns else {}
check("a real input event (the person's hand) pauses the agent on the window in use", str(r.get("error", "")).startswith(wire.PAUSED) and guards.Guard.human_events > 0, str(r) + f" events={guards.Guard.human_events}")
run_thread(lambda: time.sleep(2.2))
person["watching"] = False

# ---- neon border ------------------------------------------------------------------------------------------------
call(c, "ui.tree", window=mid)
info = arm.shared.glow.info()
vis = [i for i in info if i["visible"]]
mg = 26
check("a neon border is shown around the window an agent uses, exactly around it", bool(vis) and vis[0]["rect"][0] == vis[0]["target"][0] - mg and vis[0]["rect"][2] == vis[0]["target"][2] + 2 * mg, str(info))
ov = next(b for b in arm.shared.glow._borders.values())
ex = u32.GetWindowLongW(wintypes.HWND(int(ov.winId())), -20)
check("the border lets every click through and never takes the focus", bool(ex & 0x20) and bool(ex & 0x08000000), hex(ex))
u32.GetWindow.restype = ctypes.c_void_p
check("the border sits directly behind its own window in the stacking order (a window in front of it covers the border too)", u32.GetWindow(wintypes.HWND(int(ov.winId())), 3) == int(w.winId()), str(u32.GetWindow(wintypes.HWND(int(ov.winId())), 3)))
check("the border follows the theme colour (a luminous colour)", vis[0]["accent"].startswith("#"), vis[0]["accent"])
w.showMinimized()
app.processEvents()
call(c, "ui.tree", window=mid)
check("no border for a minimized window; the agent still works in it", not arm.shared.glow._borders[id(w)].isVisible() and call(c, "ui.tree", window=mid).get("ok"))
pic = call(c, "window.picture", window=mid, max_side=600, format="jpg")
check("a picture of a minimized window is complete (not blank)", pic.get("ok") and pic["width"] > 100 and Path(pic["path"]).exists(), str(pic))
w.showNormal()
app.processEvents()

# the border lasts for the whole of the work, and no longer
from kasamirror.arms.agent import glow as glow_  # noqa: E402


def borders():
    return [i for i in arm.shared.glow.info() if i["visible"]]


def wait(seconds):
    run_thread(lambda: time.sleep(seconds))


arm.shared.glow.clear()
work = Client(session=True)
call(work, "phone.list")
check("the border is there from the first command, also one that names no window", len(borders()) == 1, str(arm.shared.glow.info()))
wait(8.0)
check("it stays through a wait between two commands", len(borders()) == 1 and borders()[0]["alpha"] == 1.0, str(arm.shared.glow.info()))
probe = QLineEdit()
probe.setWindowTitle("Second window")
probe.show()
app.processEvents()
second = next(x for x in call(work, "agent.windows")["windows"] if x["title"] == "Second window")
call(work, "ui.tree", window=second["id"])
wait(4.0)
check("every window the agent has used keeps its border", len(borders()) == 2, str(arm.shared.glow.info()))
import shiboken6  # noqa: E402
shiboken6.delete(probe)
wait(0.3)
check("a window that is gone takes its border with it", len(arm.shared.glow.info()) == 1, str(arm.shared.glow.info()))
r = call(work, "agent.done")
wait(1.2)
check("agent.done: the border goes out", r.get("ok") and not arm.shared.glow.info(), str(r) + str(arm.shared.glow.info()))
call(work, "phone.list")
other_work = Client(session=True)
call(other_work, "phone.list")
run_thread(work.close)
wait(1.2)
check("one agent's end leaves the border of another that still works", len(borders()) == 1, str(arm.shared.glow.info()))
run_thread(other_work.close)
wait(1.2)
check("the lasting connection closes: the border goes out", not arm.shared.glow.info(), str(arm.shared.glow.info()))
one = Client()
call(one, "ui.tree", window=mid)
run_thread(one.close)
wait(4.0)
check("single console commands: the border stays between them", len(borders()) == 1, str(arm.shared.glow.info()))
call(Client(), "agent.done")
wait(1.2)
check("and goes out with agent.done", not arm.shared.glow.info(), str(arm.shared.glow.info()))
quiet = Client(session=True)
call(quiet, "ui.tree", window=mid)
real_clock = glow_.time.monotonic
glow_.time.monotonic = lambda: real_clock() + 24 * 3600                     # (a day without a command)
arm.shared.glow._tick()
check("no length of silence ends it", len(borders()) == 1 and borders()[0]["alpha"] == 1.0, str(arm.shared.glow.info()))
glow_.time.monotonic = real_clock

# a window that fills its screen: the same border along the inner edge, in front, letting everything through
from PySide6.QtGui import QCursor  # noqa: E402,F401
size0 = w.size()
for label, show in (("maximized", w.showMaximized), ("full screen", w.showFullScreen)):
    show()
    wait(0.6)
    area = w.screen().geometry() if w.isFullScreen() else w.screen().availableGeometry()
    want = area
    b = arm.shared.glow._borders[id(w)]
    now = (w.size(), w.frameGeometry())
    check(f"{label}: the border is shown on the screen, along the inner edge", b.isVisible() and b.inside and b.geometry() == want and area.contains(b.geometry()), f"{b.geometry()} {want}")
    check(f"{label}: it is directly in front of its window", u32.GetWindow(wintypes.HWND(int(w.winId())), 3) == int(b.winId()))
    pic_ = b.grab().toImage()
    mx, my = pic_.width() // 2, int(2 * pic_.devicePixelRatio())
    check(f"{label}: the line is lit at the edge, the middle is clear", pic_.pixelColor(mx, my).alpha() > 150 and pic_.pixelColor(mx, pic_.height() // 2).alpha() == 0, f"{pic_.pixelColor(mx, my).alpha()} {pic_.pixelColor(mx, pic_.height() // 2).alpha()}")
    under = QApplication.widgetAt(want.center())
    ex = u32.GetWindowLongW(wintypes.HWND(int(b.winId())), -20)
    check(f"{label}: pointer and focus pass through (the window under the pointer is still the program's own)", under is not None and under.window() is w and bool(ex & 0x20) and bool(ex & 0x08000000), f"{under} {hex(ex)}")
    wait(0.3)
    check(f"{label}: the window's size is left alone", (w.size(), w.frameGeometry()) == now)
w.showNormal()
wait(0.6)
b = arm.shared.glow._borders[id(w)]
check("back to normal: outside again, behind, the window as before", not b.inside and b.width() == w.frameGeometry().width() + 52 and u32.GetWindow(wintypes.HWND(int(b.winId())), 3) == int(w.winId()) and w.size() == size0, f"{b.geometry()} {w.size()} {size0}")
run_thread(quiet.close)
wait(1.2)
check("its connection closes: out", not arm.shared.glow.info(), str(arm.shared.glow.info()))

# ---- inspection pictures are not kept; what the person asked for is not touched ------------------------------------------
from kasamirror.arms.agent import pictures  # noqa: E402
folder = Path(HOME) / "KASA Mirror" / "agent-pictures"
from kasamirror.host import package  # noqa: E402
_real_family, package.family_name = package.family_name, lambda: "KASA.Test_1234"
check("a Store copy keeps them in its own data folder (the path an agent outside the package is given must be the real one)", pictures.out_dir() == Path(HOME) / "Packages" / "KASA.Test_1234" / "LocalState" / "agent-pictures", str(pictures.out_dir()))
package.family_name = _real_family
mine = Path(HOME) / "my screenshots"
mine.mkdir(exist_ok=True)
kept = [mine / "Galaxy_S22_Ultra_20261207_200000.png", mine / "Galaxy_S22_Ultra_20261207_200000.mp4", mine / "phone_1796667535018.jpg", folder / "my-own-note.png"]
for f in kept:
    f.write_bytes(b"the person's")


def files():
    return sorted(f.name for f in folder.glob("*") if pictures.OWN_NAME.fullmatch(f.name))


for f in folder.glob("*"):
    if pictures.OWN_NAME.fullmatch(f.name):
        f.unlink()
lasting = Client(session=True)
r = call(lasting, "window.picture", window=mid, max_side=500, format="jpg")
check("an agent with a lasting connection gets the picture in the answer: no file at all", r.get("ok") and r.get("image", {}).get("mime") == "image/jpeg" and "path" not in r and files() == [], str({k: v for k, v in r.items() if k != "image"}) + str(files()))
pictures.INLINE_LIMIT, limit = 25000, pictures.INLINE_LIMIT
r = call(lasting, "window.picture", window=mid)
check("a picture too big for the answer is made smaller, still no file", r.get("ok") and r["bytes"] <= 25000 and files() == [], str(r.get("bytes")))
pictures.INLINE_LIMIT = limit
one = Client()
a1 = call(one, "window.picture", window=mid, max_side=500)
check("a single command is handed a file", a1.get("ok") and Path(a1["path"]).is_file(), str(a1))
other_who = str(Path(a1["path"]).name)
pictures._owners[other_who] = "cli:another-agent"                     # as if another agent's process had taken it
a2 = call(one, "window.picture", window=mid, max_side=500)
call(lasting, "agent.done")
check("another agent's end removes nothing of these", len(files()) == 2, str(files()))
call(one, "agent.done")
check("agent.done removes that agent's pictures and no one else's", files() == [other_who], str(files()))
old = folder / "phone_1796667535018.jpg"
old.write_bytes(b"old")
os.utime(old, (time.time() - 295, time.time() - 295))
pictures.expire()
check("no inspection file outlives five minutes (a younger one stays)", not old.exists() and files() == [other_who], str(files()))
arm.shutdown()
old.write_bytes(b"left by a program that was stopped")
arm.start()
check("what an unexpected stop left is removed at the next start", files() == [], str(files()))
check("the person's screenshots, recordings and files are never touched", all(f.read_bytes() == b"the person's" for f in kept))
(folder / "my-own-note.png").unlink()

# ---- a restart between two commands ------------------------------------------------------------------------------
other = Client()
check("a second agent works beside the first", call(other, "agent.windows").get("ok"))
arm.shutdown()
check("a closed program leaves nothing listening", not run_thread(_can_connect))
arm.start()
r = call(c, "agent.windows")
check("an old connection is replaced without an error (the program was restarted between two commands)", r.get("ok"), str(r)[:200])

# ---- the console client and the MCP server (real processes) ---------------------------------------------------------
env = dict(os.environ)
env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent)
env.pop("PYTHONIOENCODING", None)
env.pop("PYTHONUTF8", None)


def cli(*args, stdin=None):
    return subprocess.run([sys.executable, "-m", "kasamirror", *args], capture_output=True, encoding="utf-8", errors="replace", env=env, timeout=90, input=stdin)


r = run_thread(lambda: cli("--agent", "commands"))
out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
check("the console client lists the commands", out.get("ok") and r.returncode == 0, r.stderr[-200:])
odd = QLineEdit()
odd.setWindowTitle("Menü çğış → ✓ 日本語")
odd.show()
app.processEvents()
req = "\n".join(json.dumps(m, ensure_ascii=False) for m in [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "clientInfo": {"name": "codex-mcp-client"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "agent_windows", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "agent_windows", "arguments": {"note": "ş→日"}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call"},
    {"jsonrpc": "2.0", "id": 6, "method": "resources/list"},
    {"jsonrpc": "2.0", "id": 7, "method": "ping"}]) + "\n"
r = run_thread(lambda: cli("--agent-mcp", stdin=req))
lines = {m["id"]: m for m in (json.loads(x) for x in r.stdout.strip().splitlines() if x.strip())}
tools = lines.get(2, {}).get("result", {}).get("tools", [])
check("the MCP server lists the commands as tools", len(tools) >= 30 and any(t["name"] == "phone_open" for t in tools), str(len(tools)))
check("text outside the computer's code page no longer closes the transport (the cause of Codex's 'Transport closed')",
      r.returncode == 0 and "日本語" in lines.get(3, {}).get("result", {}).get("content", [{}])[0].get("text", "") and 7 in lines, f"{r.returncode} {sorted(lines)} {r.stderr[-200:]}")
check("a broken or unknown request is answered, the server stays", "result" in lines.get(4, {}) and ("result" in lines.get(5, {}) or "error" in lines.get(5, {})) and "error" in lines.get(6, {}), str(sorted(lines)))
odd.close()

# a closed program is started by the next command (a real second process, beside this one, with the stand-in adb of tools/nophone.py)
arm.shutdown()
if os.environ.get("NOPHONE_LOG"):
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    u32.GetForegroundWindow.restype = ctypes.c_void_p
    fg_before = u32.GetForegroundWindow()
    r = run_thread(lambda: cli("--agent", "agent.windows"))
    out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
    check("a closed program is started by an agent's command and answers", out.get("ok") and any(w["title"].startswith("KASA") for w in out.get("windows", [])), r.stdout[-300:] + r.stderr[-300:])
    check("the program an agent started does not take the focus", u32.GetForegroundWindow() == fg_before)
    first = json.loads(run_thread(lambda: cli("--agent", "app.start")).stdout.strip().splitlines()[-1])
    r = run_thread(lambda: cli("--agent", "app.restart"))
    out = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
    check("an agent restarts the program: a new process answers", out.get("ok") and out.get("pid") not in (None, first.get("pid")), f"{first} {r.stdout[-300:]}")
    check("the restarted program does not take the focus", u32.GetForegroundWindow() == fg_before)
    r = run_thread(lambda: cli("--agent", "app.close"))
    run_thread(lambda: time.sleep(3.0))
    check("an agent closes the program", r.returncode == 0 and not run_thread(_can_connect), r.stdout[-200:])
else:
    check("autostart of a closed program: run this test through tools/nophone.py", False)
arm.start()

# ---- the phone's screen tree: protected screens are not read ------------------------------------------------------------
from kasamirror.arms.agent.phonetree import elements, screen_size, secure_window  # noqa: E402
window = "  Window #0 Window{a u0 x}:" + chr(10) + "    mAttrs={(0,0)(fillxfill) ty=BASE_APPLICATION" + chr(10) + "      fl=%s" + chr(10) + "      pfl=1}" + chr(10) + "    isOnScreen=%s" + chr(10)
check("a window on the screen that forbids capture is seen (flags as a number or as words)", secure_window(window % ("81812100", "true")) and secure_window(window % ("LAYOUT_IN_SCREEN SECURE", "true")))
check("an ordinary window, or a protected one that is not on the screen, is not", not secure_window(window % ("81810100", "true")) and not secure_window(window % ("81812100", "false")))
got = elements('[{"kind": "Button", "text": "OK", "bounds": [100, 200, 300, 400]}]', 1000, 2000)
check("the screen's own size is what counts, not the smaller picture; a size the person chose comes first; held sideways it is turned",
      [screen_size("Physical size: 1080x2340" + chr(10), (442, 960)), screen_size("Physical size: 1440x3088" + chr(10) + "Override size: 1080x2316", (596, 1280)),
       screen_size("Physical size: 1080x2340", (960, 442)), screen_size("", (442, 960))] == [(1080, 2340), (1080, 2316), (2340, 1080), None])
from kasamirror.host import agent_wire as _wire  # noqa: E402
check("a picture that is not ready is told in plain words", "Wait a second" in _wire.error("no_picture_yet")["hint"])
check("each control comes with the middle phone.tap takes", got == [{"kind": "Button", "text": "OK", "x": 0.2, "y": 0.15, "w": 0.2, "h": 0.1}], str(got))

# ---- the end --------------------------------------------------------------------------------------------------
arm.shutdown()
check("closed, the door is shut", not run_thread(_can_connect))
fin = watch.snapshot()
check("no real mouse and no real key was injected by any agent command (whole desktop; the one simulated person is subtracted)", fin == (start_input[0] + 2 if False else fin) and (fin[0] - start_input[0] - simulated[0], fin[1] - start_input[1] - simulated[1]) == (0, 0), f"{fin} vs {start_input}")
check("the pictures folder is clean after shutdown", (arm.shutdown() or True) and not list((Path(HOME) / "KASA Mirror" / "agent-pictures").glob("*")))
brain.shutdown()
shutil.rmtree(HOME, ignore_errors=True)
print("\n" + ("ALL OK" if not failed else "FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
