# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The update check on the REAL clock and the REAL timers of the program (GUNCELLEME-BILDIRIMI-01), about five minutes:  python tools/updatetimingtest.py
Only the network is a stand-in (the query to GitHub is replaced by a function that counts its calls and answers "up to date", "newer version" or fails as told; nothing leaves the
computer). Settings go to a temporary folder. What is checked, in real time:
  1. the program starts with the switch on and no record: one check a little after the start (25 s), none before
  2. a daily time one minute ahead: when the clock passes it, the minute timer makes the check (once), and no more follow
  3. the program was closed over a scheduled time: the next start makes ONE check (the missed one), not several
  4. a failed check is not repeated at the next minute tick; it is allowed again at the next scheduled time (checked directly using the program's own `due`)
  5. the user's own "check now" always asks, also with the switch off and before the next scheduled time, and says what it found
  6. with the switch off the ticks do nothing
Sleep and hibernation of this computer are not part of it (NOT RUN: they need the computer to sleep)."""
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="updtiming_")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication  # noqa: E402

from kasamirror import __version__  # noqa: E402
from kasamirror.arms.updates import UpdatesArm, feed, memory  # noqa: E402

app = QApplication([])
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


calls = []
mode = {"answer": "current"}


def fake_fetch(address):
    calls.append(time.time())
    if mode["answer"] == "fail":
        raise OSError("no network (stand-in)")
    if mode["answer"] == "update":
        return {"tag_name": "v99.0.0", "html_url": "https://github.com/kasa-family-apps/kasa-mirror/releases/tag/v99.0.0", "prerelease": False, "draft": False}
    return {"tag_name": f"v{__version__}", "html_url": "https://github.com/kasa-family-apps/kasa-mirror/releases/tag/v" + __version__, "prerelease": False, "draft": False}


feed.fetch = fake_fetch
said = []
UpdatesArm._say = lambda self, text: said.append(text)
UpdatesArm._notice = lambda self, release: said.append("NEWS " + release.version)


def wait(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.05)


def next_minute_slot(plus=1):
    t = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=plus)
    return t.strftime("%H:%M"), t


# ---- 1 + 2: fresh start, then the scheduled minute passes
slot_text, slot_time = next_minute_slot(2)
memory.set_auto(True)
memory.set_schedule("daily", 0, slot_text)
arm = UpdatesArm()
t_start = time.time()
arm.start()
wait(20)
check("1. nothing is asked in the first 20 seconds after the start", len(calls) == 0, str(len(calls)))
wait(12)
check("1. the first check comes a little after the start (25 s) when there is no record (the last scheduled time has not been served)", len(calls) == 1 and 24 <= calls[0] - t_start <= 40, f"{len(calls)} call, after {calls[0] - t_start:.0f} s" if calls else "none")
ok_before, status_before, _v = memory.last_result()
check("... its result is kept (up to date) with the time", status_before == "current" and abs(ok_before - calls[0]) < 5, f"{status_before}")
wait(max(0, (slot_time - datetime.now()).total_seconds()) + 75)
check("2. when the clock passes the daily time the minute timer makes the check, once", len(calls) == 2, f"{len(calls)} calls; slot {slot_text}, now {datetime.now():%H:%M:%S}")
wait(70)
check("2. no further check follows in the next minute (the slot is served)", len(calls) == 2, str(len(calls)))
arm._timer.stop()

# ---- 3: closed over a scheduled time
memory._put(last_success=str((datetime.now() - timedelta(days=2)).timestamp()), last_attempt=str((datetime.now() - timedelta(days=2)).timestamp()))
slot_text2 = (datetime.now() - timedelta(hours=1)).strftime("%H:%M")
memory.set_schedule("daily", 0, slot_text2)
calls.clear()
arm2 = UpdatesArm()
arm2.start()
wait(35)
check("3. the program was closed over a scheduled time: the next start makes ONE check", len(calls) == 1, str(len(calls)))
wait(65)
check("3. and not another one at the next tick", len(calls) == 1, str(len(calls)))
arm2._timer.stop()

# ---- 4: a failed check
memory._put(last_success=str((datetime.now() - timedelta(days=2)).timestamp()), last_attempt="0")
calls.clear()
mode["answer"] = "fail"
arm3 = UpdatesArm()
arm3.start()
wait(35)
check("4. a failed check is made once and recorded as failed (never 'up to date')", len(calls) == 1 and memory.last_result()[1] == "failed", f"{len(calls)} {memory.last_result()}")
check("4. it is not shown as a success: the last success is still two days old", memory._float("last_success") < time.time() - 86400)
wait(65)
check("4. the next minute tick does not repeat it", len(calls) == 1, str(len(calls)))
attempt = memory._float("last_attempt")
slot = datetime.fromtimestamp(memory.latest_slot(attempt, *memory.schedule()))
next_slot = (slot + timedelta(days=1)).timestamp()
check("4. immediately before the next scheduled time the check is not due", not memory.due(next_slot - 1))
check("4. at the next scheduled time it is due again", memory.due(next_slot))
arm3._timer.stop()

# ---- 5: the user's own check
mode["answer"] = "update"
calls.clear()
said.clear()
memory.set_auto(False)
arm4 = UpdatesArm()
arm4.check_now()
wait(3)
check("5. 'check now' asks at once, with the switch off and before the next scheduled time", len(calls) == 1)
check("5. it says what it found (a newer version)", said and said[-1].startswith("NEWS 99.0.0"), str(said))
check("5. a successful manual check is recorded as the last result", memory.last_result()[1] == "update" and memory.last_result()[2] == "99.0.0")
mode["answer"] = "fail"
said.clear()
arm4.check_now()
wait(3)
check("5. a manual check that fails says so (never 'up to date')", said and "NEWS" not in said[-1] and memory.last_result()[1] == "failed", str(said))

# ---- 6: switch off
calls.clear()
memory._put(last_success="0", last_attempt="0")
arm5 = UpdatesArm()
arm5.start()
wait(70)
check("6. with the switch off the start and the ticks ask nothing", len(calls) == 0, str(len(calls)))
arm5._timer.stop()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
