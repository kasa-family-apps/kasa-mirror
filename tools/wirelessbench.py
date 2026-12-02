# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Cost of the wireless feature, measured the same way before and after:  python tools/wirelessbench.py <source folder> [seconds] [scenario]
No phone is involved: adb is replaced inside the process by a function that answers with made-up text and counts every call. It measures, for one source folder:
start-up time of the real brain, working set of memory and processor time while the program idles with the device watching (and, where it exists, the wireless arm)
running, the number of adb calls per minute, and the number of threads. Run it on two folders (for example `git archive` of the commit before the feature and the current
one) in the same conditions and compare.   scenario: "none" (no phone paired here) | "paired" (a phone was paired here but is not on the network)"""
from __future__ import annotations

import ctypes
import json
import os
import sys
import tempfile
import threading
import time
from ctypes import wintypes

root = sys.argv[1]
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
scenario = sys.argv[3] if len(sys.argv) > 3 else "none"
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
os.environ["KASA_MIRROR_ADB"] = "nul"
sys.path.insert(0, root)
sys.path.insert(0, os.path.join(root, "tools"))


class _PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def working_set_mb() -> float:
    k32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PMC), wintypes.DWORD]
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(pmc)
    psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    return pmc.WorkingSetSize / 1048576


t0 = time.perf_counter()
from _rig import Rig  # noqa: E402
from kasamirror.host import adb  # noqa: E402

rig = Rig()
startup = time.perf_counter() - t0
brain = rig.brain

calls: list[str] = []


class _Done:
    def __init__(self, out=""):
        self.stdout, self.stderr, self.returncode = out, "", 0


def fake_run(args, serial=None, timeout=20):
    calls.append(args[0])
    if args[0] == "devices":
        return _Done("List of devices attached\n")
    return _Done("")


adb.run = fake_run
adb.find_adb = lambda env=None: "nul"
if scenario == "paired" and hasattr(brain, "wireless"):
    from kasamirror.arms.wireless import known
    known.remember("SERIAL12345")

brain.devices.start()
if hasattr(brain, "wireless"):
    brain.wireless.start()
base_threads = threading.active_count()
ws0 = working_set_mb()
cpu0 = time.process_time()
wall0 = time.perf_counter()
while time.perf_counter() - wall0 < seconds:
    rig.app.processEvents()
    time.sleep(0.02)
wall = time.perf_counter() - wall0
cpu = time.process_time() - cpu0
print(json.dumps({"root": os.path.basename(root.rstrip("/\\")), "scenario": scenario, "startup_s": round(startup, 2), "working_set_mb": round(working_set_mb(), 1),
                  "working_set_growth_mb": round(working_set_mb() - ws0, 2), "idle_cpu_percent_of_one_core": round(100 * cpu / wall, 2), "threads": base_threads,
                  "adb_calls_per_minute": round(len(calls) * 60 / wall, 1), "adb_call_kinds": sorted(set(calls)), "has_wireless_arm": hasattr(brain, "wireless")}), flush=True)
brain.shutdown()
os._exit(0)
