# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The file transfer engine on real phones, with made-up files only:  python tools/transfertest.py <serialA> <serialB>
PC -> phone A, phone A -> PC, phone A -> phone B; small and big files, several files and a folder, the same name twice (replace / keep both / skip),
a cancel, a lost connection, and the check that nothing half-written or temporary is left behind. Everything lives in a test folder that is removed at the end."""
import hashlib
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QCoreApplication  # noqa: E402

from kasamirror.arms.transfer.endpoints import PC, PcEndpoint, PhoneEndpoint  # noqa: E402
from kasamirror.arms.transfer.engine import KEEP_BOTH, REPLACE, SKIP, TransferJob  # noqa: E402
from kasamirror.host import adb  # noqa: E402

app = QCoreApplication([])
A, B = sys.argv[1], sys.argv[2]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""))
    if not ok:
        fails.append(name)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(src, dst, paths, folder, choice=None, for_all=True, cancel_at=None, hook=None):
    job = TransferJob(src, dst, paths, folder)
    seen = {"progress": [], "asked": [], "out": None}
    job.progress.connect(lambda p: (seen["progress"].append(p), cancel_at and p["done"] >= cancel_at and job.cancel(), hook and hook(job, p)))
    job.conflict.connect(lambda name: (seen["asked"].append(name), job.answer(choice or SKIP, for_all)))
    job.finished.connect(lambda o: seen.__setitem__("out", o))
    job.start()
    t = time.time()
    while seen["out"] is None and time.time() - t < 600:
        app.processEvents()
        time.sleep(0.02)
    return seen


pc = PcEndpoint()
phones = {A: PhoneEndpoint(A), B: PhoneEndpoint(B)}
root = Path(tempfile.mkdtemp(prefix="kasa_xfer_"))
rd = f"/sdcard/Download/kasa_xfer_test_{os.getpid()}"
made = []
try:
    src = root / "src"
    (src / "folder" / "inner").mkdir(parents=True)
    (src / "empty").mkdir()
    small = src / "small file (é ü).txt"
    small.write_bytes(b"hello kasa\n" * 50)
    zero = src / "zero.bin"
    zero.write_bytes(b"")
    mid = src / "folder" / "mid.bin"
    mid.write_bytes(os.urandom(5 * 1024 * 1024 + 123))
    (src / "folder" / "inner" / "x.zip").write_bytes(os.urandom(300_000))
    big = src / "big.bin"
    with open(big, "wb") as f:
        for _ in range(150):
            f.write(os.urandom(1 << 20))
    sha = {p.name: digest(p) for p in (small, zero, mid, big)}

    # ---- PC -> phone A: several files and a folder, the empty ones too
    items = [str(small), str(zero), str(src / "folder"), str(src / "empty"), str(big)]
    r = run(pc, phones[A], items, rd)
    o = r["out"]
    check("PC -> phone: everything arrived, no failure", o.done == 5 and not o.failed and not o.cancelled, f"{o.done} files, {o.failed}")
    check("PC -> phone: the empty folder was made too", phones[A].is_dir(rd + "/empty"))
    check("PC -> phone: the files are what they were (SHA-256 on the phone)", phones[A].sha256(rd + "/big.bin") == sha["big.bin"] and phones[A].sha256(rd + "/folder/mid.bin") == sha["mid.bin"] and phones[A].sha256(rd + "/small file (é ü).txt") == sha["small file (é ü).txt"])
    check("PC -> phone: the empty file is there with size 0", phones[A].exists(rd + "/zero.bin") and phones[A].size(rd + "/zero.bin") == 0)
    last = r["progress"][-1] if r["progress"] else {}
    mbps = o.bytes / max(o.seconds, 0.01) / 1e6
    print(f"      speed PC -> phone: {mbps:.1f} MB/s ({o.bytes / 1e6:.0f} MB in {o.seconds:.1f} s)")
    check("progress carries size, speed and time left", any(p["speed"] > 0 for p in r["progress"]) and any(p["eta"] >= 0 for p in r["progress"]), str(last)[:120])
    left = [e.name for e in phones[A].listdir(rd) if e.name.endswith(".kasa-part")]
    check("no temporary file is left on the phone", not left, str(left))

    # ---- same names: ask, never silently replace
    marker = phones[A].sha256(rd + "/small file (é ü).txt")
    small.write_bytes(b"changed content\n")
    r = run(pc, phones[A], [str(small)], rd, choice=SKIP)
    check("same name: the user is asked and 'skip' leaves the old file", r["asked"] == ["small file (é ü).txt"] and phones[A].sha256(rd + "/small file (é ü).txt") == marker and r["out"].skipped == 1)
    r = run(pc, phones[A], [str(small)], rd, choice=KEEP_BOTH)
    check("same name: 'keep both' writes a second name, the old one is untouched", phones[A].exists(rd + "/small file (é ü) (2).txt") and phones[A].sha256(rd + "/small file (é ü).txt") == marker)
    r = run(pc, phones[A], [str(small)], rd, choice=REPLACE)
    check("same name: 'replace' only after the choice", phones[A].sha256(rd + "/small file (é ü).txt") == digest(small) != marker)

    # ---- phone A -> PC
    back = root / "back"
    back.mkdir()
    r = run(phones[A], pc, [rd + "/big.bin", rd + "/folder"], str(back))
    o = r["out"]
    check("phone -> PC: done, no failure", o.done == 3 and not o.failed, f"{o.done} {o.failed}")
    check("phone -> PC: the files are what they were", digest(back / "big.bin") == sha["big.bin"] and digest(back / "folder" / "mid.bin") == sha["mid.bin"])
    print(f"      speed phone -> PC: {o.bytes / max(o.seconds, 0.01) / 1e6:.1f} MB/s")
    check("phone -> PC: the source is still on the phone (never deleted)", phones[A].exists(rd + "/big.bin"))
    check("phone -> PC: no temporary file left", not [p for p in back.rglob("*") if p.name.endswith(".kasa-part")])

    # ---- phone A -> phone B
    rb = f"/sdcard/Download/kasa_xfer_test_b_{os.getpid()}"
    r = run(phones[A], phones[B], [rd + "/folder", rd + "/big.bin"], rb)
    o = r["out"]
    check("phone -> phone: done, no failure", o.done == 3 and not o.failed, f"{o.done} {o.failed}")
    check("phone -> phone: same content on the other phone", phones[B].sha256(rb + "/big.bin") == sha["big.bin"] and phones[B].sha256(rb + "/folder/mid.bin") == sha["mid.bin"])
    print(f"      speed phone -> phone: {o.bytes / max(o.seconds, 0.01) / 1e6:.1f} MB/s")

    # ---- cancel in the middle of the big file
    r = run(pc, phones[A], [str(big)], rd + "/cancel", cancel_at=20 * 1024 * 1024)
    check("cancel: the job ends as cancelled", r["out"].cancelled and r["out"].done == 0)
    time.sleep(1)
    names = [e.name for e in phones[A].listdir(rd + "/cancel")] if phones[A].exists(rd + "/cancel") else []
    check("cancel: no half file and no temporary file on the phone", names == [], str(names))
    r = run(phones[A], pc, [rd + "/big.bin"], str(back / "c2"), cancel_at=20 * 1024 * 1024)
    check("cancel (phone -> PC): ended, nothing left on the PC", r["out"].cancelled and not list((back / "c2").glob("*")) if (back / "c2").exists() else r["out"].cancelled)

    # ---- not enough room (a made-up size: the check is done before anything is written)
    class Tiny(PcEndpoint):
        def free_space(self, path):
            return 1000
    r = run(pc, Tiny(), [str(big)], str(back / "tiny"))
    check("no room: refused before writing, nothing created", r["out"].no_space and not (back / "tiny").exists() or (r["out"].no_space and not list((back / "tiny").glob("*"))))

    # ---- the connection is lost in the middle (adb killed)
    def pull_the_plug(job, p):
        if p["done"] > 15 * 1024 * 1024 and not getattr(pull_the_plug, "done", False):
            pull_the_plug.done = True
            writer = job._current[1]
            if hasattr(writer, "_w"):                # adb's file protocol: this copy's own connection to the adb server is cut (the phone and the adb server are not harmed)
                import socket
                writer._w._sock.shutdown(socket.SHUT_RDWR)
            else:
                writer._p.kill()                     # the raw-stream way: this copy's adb process
    r = run(pc, phones[A], [str(big)], rd + "/lost", hook=pull_the_plug)
    o = r["out"]
    check("connection lost: the job stops with a clear failure", bool(o.failed) and o.done == 0, str(o.failed)[:120])
    time.sleep(1.5)
    names = [e.name for e in phones[A].listdir(rd + "/lost")] if phones[A].exists(rd + "/lost") else []
    check("connection lost: a half file is not offered under the real name", "big.bin" not in names, str(names))
finally:
    for ph, path in ((A, rd), (B, f"/sdcard/Download/kasa_xfer_test_b_{os.getpid()}")):
        try:
            adb.run(["shell", f"rm -rf '{path}'"], ph, timeout=30)
        except Exception:
            pass
    shutil.rmtree(root, ignore_errors=True)
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
