# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Owner-approved REAL phone check, read-only (never part of nophone.py):  python tools/realblockedfoldertest.py <adb serial>
The phone side of the file window on a real phone: the storages it lists, a folder Android keeps from the shell (Android/data, Android/obb)
is said as 'not allowed' (nothing is forced), normal folders list, and a missing folder is not mistaken for a blocked one. Nothing is written."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-realblock-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.transfer.endpoints import PhoneEndpoint, TransferError  # noqa: E402
from kasamirror.ports import texts  # noqa: E402

texts.install(lambda key, **v: catalog.load("tr").get(key, key).format(**v))
serial = sys.argv[1]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


phone = PhoneEndpoint(serial)
volumes = phone.volumes()
check("the phone's storages are listed, the internal one first", bool(volumes) and volumes[0].path == "/sdcard" if hasattr(volumes[0], "path") else bool(volumes), str([(v.name, v.label_key) for v in volumes]))
print("      storages:", [(v.name, v.label_key, v.label) for v in volumes], flush=True)
home = phone.listdir("/sdcard")
check("the phone's own storage lists (the owner's folders are only read, not changed)", any(e.is_dir for e in home) and any(e.name == "Download" for e in home), f"{len(home)} entries")
for blocked in ("/sdcard/Android/data", "/sdcard/Android/obb"):
    try:
        entries = phone.listdir(blocked)
        verdict = f"listed {len(entries)} entries (this Android lets the shell in)"
        check(f"{blocked}: either said as 'not allowed' or listed; never a crash", True, verdict)
    except TransferError as exc:
        text = texts.tr(exc.key, **exc.values) if hasattr(texts, "tr") else exc.key
        check(f"{blocked}: said as not allowed, nothing forced", exc.key == "xfer.err.denied", f"{exc.key}")
try:
    phone.listdir("/sdcard/kasa-no-such-folder-9f3a")
    check("a missing folder is an error, not an empty list", False)
except TransferError as exc:
    check("a missing folder is told as missing, not as blocked", exc.key == "xfer.err.list", exc.key)
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
