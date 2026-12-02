# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One running instance, with Windows' own mutex and event (no Qt network library, no socket). Real processes, no phone.  Run: python tools/instancetest.py"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
failed = []


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""))
    if not ok:
        failed.append(label)


OWNER = r'''
import sys, time
from PySide6.QtCore import QCoreApplication, QTimer
sys.path.insert(0, sys.argv[1])
from kasamirror.brain.instance_guard import InstanceGuard
app = QCoreApplication([])
g = InstanceGuard()
print("first" if not g.hand_over_to_running_instance() else "second", flush=True)
count = []
g.listen(lambda: count.append(1))
QTimer.singleShot(int(sys.argv[2]) * 1000, app.quit)
app.exec()
print("shown", len(count), flush=True)
'''
ASKER = r'''
import sys
sys.path.insert(0, sys.argv[1])
from kasamirror.brain.instance_guard import InstanceGuard
print("reached" if InstanceGuard().hand_over_to_running_instance() else "alone", flush=True)
'''
env = dict(os.environ, KASA_MIRROR_INSTANCE_SUFFIX=f"-test{os.getpid()}", PYTHONUTF8="1")
owner = subprocess.Popen([sys.executable, "-c", OWNER, str(ROOT), "16"], stdout=subprocess.PIPE, text=True, env=env)
first = owner.stdout.readline().strip()
check("the first launch becomes the owner", first == "first", first)
time.sleep(0.5)
answers = [subprocess.run([sys.executable, "-c", ASKER, str(ROOT)], capture_output=True, text=True, env=env, timeout=30).stdout.strip() for _ in range(3)]
check("a second, third and fourth launch each reach the running one and would not open a window", answers == ["reached"] * 3, str(answers))
rest = owner.communicate(timeout=30)[0]
check("the running instance was asked to come forward every time (3 signals)", "shown 3" in rest, rest.strip())
after = subprocess.run([sys.executable, "-c", ASKER, str(ROOT)], capture_output=True, text=True, env=env, timeout=30).stdout.strip()
check("after the first one has ended nothing is left behind: a new launch is the first again", after == "alone", after)
# --- launches at the very same moment: exactly one may win, however many start together (the loser must always find what it needs to signal) ---
RACER = r'''
import sys, time
from PySide6.QtCore import QCoreApplication, QTimer
sys.path.insert(0, sys.argv[1])
from kasamirror.brain.instance_guard import InstanceGuard
t = float(sys.argv[2])
while time.time() < t:
    pass
app = QCoreApplication([])
g = InstanceGuard()
second = g.hand_over_to_running_instance()
print("second" if second else "first", flush=True)
if second:
    sys.exit(0)
count = []
g.listen(lambda: count.append(1))
QTimer.singleShot(4000, app.quit)
app.exec()
print("shown", len(count), flush=True)
'''
bad_rounds = []
for rnd in range(5):
    env_r = dict(env, KASA_MIRROR_INSTANCE_SUFFIX=f"-race{os.getpid()}-{rnd}")
    t0 = time.time() + 4.0                                        # interpreters and Qt are loaded by then; everybody spins until the same instant
    procs = [subprocess.Popen([sys.executable, "-c", RACER, str(ROOT), repr(t0)], stdout=subprocess.PIPE, text=True, env=env_r) for _ in range(8)]
    outs = [p.communicate(timeout=60)[0] for p in procs]
    firsts = sum(1 for o in outs if o.startswith("first"))
    seconds = sum(1 for o in outs if o.startswith("second"))
    owner_shown = [int(o.split("shown")[1]) for o in outs if o.startswith("first") and "shown" in o]
    if not (firsts == 1 and seconds == 7 and owner_shown and owner_shown[0] >= 1):
        bad_rounds.append((rnd, firsts, seconds, owner_shown))
check("8 launches at the same instant, 5 times: exactly one wins, seven are refused, the winner is told to come forward", not bad_rounds, str(bad_rounds))

# --- a signal that cannot be delivered must not let a second program open, and must not crash ---
SQUAT = r'''
import ctypes, sys, time
k = ctypes.WinDLL("kernel32", use_last_error=True); k.CreateMutexW.restype = ctypes.c_void_p
h = k.CreateMutexW(None, False, "Local\\KASA.Mirror.single-instance" + sys.argv[1])
print("held", bool(h), flush=True)
time.sleep(float(sys.argv[2]))
'''
suffix = f"-squat{os.getpid()}"
squatter = subprocess.Popen([sys.executable, "-c", SQUAT, suffix, "6"], stdout=subprocess.PIPE, text=True)
squatter.stdout.readline()
r = subprocess.run([sys.executable, "-c", ASKER, str(ROOT)], capture_output=True, text=True, env=dict(env, KASA_MIRROR_INSTANCE_SUFFIX=suffix), timeout=30)
check("the name is held but no event or process number exists (signal impossible): the second launch is still refused, without an error", r.stdout.strip() == "reached" and r.returncode == 0 and "Traceback" not in r.stderr, r.stdout.strip() + r.stderr.strip()[-120:])
squatter.kill()

# --- an owner that was killed leaves nothing that keeps the next launch out ---
env_k = dict(env, KASA_MIRROR_INSTANCE_SUFFIX=f"-kill{os.getpid()}")
dead = subprocess.Popen([sys.executable, "-c", OWNER, str(ROOT), "30"], stdout=subprocess.PIPE, text=True, env=env_k)
dead.stdout.readline()
dead.kill(); dead.wait()
time.sleep(0.3)
again = subprocess.run([sys.executable, "-c", ASKER, str(ROOT)], capture_output=True, text=True, env=env_k, timeout=30).stdout.strip()
check("after the running instance was killed the next launch is the first again", again == "alone", again)

# --- the focus is granted to the running instance only, and the names are in the user's own session ---
GRANT = r'''
import os, sys
sys.path.insert(0, sys.argv[1])
from kasamirror.host import windows
granted = []
windows.allow_foreground_for = lambda pid: granted.append(pid)
print(windows.signal_instance("KASA.Mirror.single-instance" + os.environ["KASA_MIRROR_INSTANCE_SUFFIX"]), granted, flush=True)
'''
env_g = dict(env, KASA_MIRROR_INSTANCE_SUFFIX=f"-grant{os.getpid()}")
holder = subprocess.Popen([sys.executable, "-c", OWNER, str(ROOT), "8"], stdout=subprocess.PIPE, text=True, env=env_g)
holder.stdout.readline()
g = subprocess.run([sys.executable, "-c", GRANT, str(ROOT)], capture_output=True, text=True, env=env_g, timeout=30).stdout.strip()
check("the second launch lets exactly the running instance's own process take the focus", g == f"True [{holder.pid}]", f"{g} (owner pid {holder.pid})")
holder.communicate(timeout=30)
src = (ROOT / "kasamirror" / "host" / "windows.py").read_text(encoding="utf-8")
check("no call lets every process take the focus (no ASFW_ANY), and the names are session-local ('Local\'), never 'Global\'",
      "AllowSetForegroundWindow(0xFFFFFFFF)" not in src and "AllowSetForegroundWindow(-1)" not in src and 'base = "Local\\\\" + name' in src and "Global" not in src)
check("no part of the program imports Qt's network library any more",
      not any("QtNetwork" in p.read_text(encoding="utf-8") for p in (ROOT / "kasamirror").rglob("*.py")))
print("ALL OK" if not failed else f"{len(failed)} FAILED: {failed}")
sys.exit(1 if failed else 0)
