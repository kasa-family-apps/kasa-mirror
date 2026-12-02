# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Starting the phone helper (arms/link/server_launcher.py), without phones:  python tools/launchertest.py
The file on the phone is checked by the command that starts it; it is sent only when it is missing or different, and then started; the session secret never stands on a command
line; the forwarded port is removed whatever fails. The checking command itself runs in a real shell here against a real file. adb and the connection are replaced in memory."""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-lau-")
from kasamirror.arms.link import server_launcher as L  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import texts  # noqa: E402

texts.install(lambda key, **values: f"{key} {values}")
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


JAR = L.server_jar()
DIGEST = hashlib.sha256(JAR.read_bytes()).hexdigest()


class Keep(io.StringIO):
    def close(self):
        pass


class Phone:
    """What the phone holds (a digest or None) and everything it is asked."""

    def __init__(self, holds, push_works=True, starts=True):
        self.holds, self.push_works, self.starts = holds, push_works, starts
        self.commands, self.runs, self.secrets, self.ports = [], [], [], set()

    def popen(self, args, serial=None, stdin=False):
        command = args[-1]
        self.commands.append(command)
        checked = command.startswith("case ")
        ok = self.starts and (not checked or (self.holds or "") + " " in command and self.holds is not None)
        out = "KM_STALE\n" if checked and not ok and self.starts else ("KM_READY x\n" if ok else "Error: no\n")
        phone = self

        class Proc:
            stdout = io.StringIO(out)
            stdin = Keep()

            def poll(self):
                return None if ok else 1

            def terminate(self):
                pass

        proc = Proc()
        phone.secrets.append(proc.stdin)
        return proc

    def run(self, args, serial=None, timeout=20):
        self.runs.append(tuple(args))
        if args[0] == "push":
            if self.push_works:
                self.holds = DIGEST
            return subprocess.CompletedProcess(args, 0 if self.push_works else 1, "", "" if self.push_works else "no space")
        if args[:2] == ["forward", "--remove"]:
            self.ports.discard(args[2])
        else:
            port = 40000 + len(self.runs)
            self.ports.add(f"tcp:{port}")
            return subprocess.CompletedProcess(args, 0, f"{port}\n", "")
        return subprocess.CompletedProcess(args, 0, "", "")


class Sock:
    def settimeout(self, *_):
        pass

    def setsockopt(self, *_):
        pass

    def shutdown(self, *_):
        pass

    def close(self):
        pass


real = (adb.popen, adb.run, L.socket.create_connection, L.authenticate, L.read_exact)
tokens = []
L.socket.create_connection = lambda *a, **k: Sock()
L.authenticate = lambda sock, token, name: tokens.append(token)
L.read_exact = lambda sock, n: b"\0" * n


def attempt(phone):
    import collections
    adb.popen, adb.run = phone.popen, phone.run
    server = L.launch("S", 0, 16_000_000, 60, collections.deque(maxlen=50))
    return server


phone = Phone(DIGEST)
server = attempt(phone)
check("the phone already holds this program's file: started at once, nothing sent", len(phone.commands) == 1 and not any(r[0] == "push" for r in phone.runs) and server.port is not None, str(phone.runs))
secret = phone.secrets[0].getvalue().strip()
check("the secret goes over the standard input only, and is the one the connection proves", len(secret) == 64 and secret not in phone.commands[0] and bytes.fromhex(secret) == tokens[-1])
L.shutdown(server, "S")
check("closing removes the forwarded port", phone.ports == set(), str(phone.ports))
for label, holds in (("no file yet", None), ("another version's file", "0" * 64)):
    phone = Phone(holds)
    server = attempt(phone)
    check(f"{label}: sent, then started, with a new secret", len(phone.commands) == 2 and sum(r[0] == "push" for r in phone.runs) == 1 and phone.commands[1].startswith("CLASSPATH=")
          and phone.secrets[0].getvalue() != phone.secrets[1].getvalue() and phone.ports == {f"tcp:{server.port}"}, str((phone.commands[1:], phone.ports)))
    L.shutdown(server, "S")
for label, phone in (("the file cannot be sent", Phone(None, push_works=False)), ("the helper does not start", Phone(DIGEST, starts=False))):
    try:
        attempt(phone)
        failed = ""
    except RuntimeError as e:
        failed = str(e)
    check(f"{label}: an error is said and no forwarded port is left", bool(failed) and phone.ports == set(), f"{failed[:60]} {phone.ports}")
adb.popen, adb.run, L.socket.create_connection, L.authenticate, L.read_exact = real

# ---- the checking command in a real shell, with the phone's start replaced by an echo
git_exec = Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()) if os.name == "nt" else None
shell = next(p for parent in git_exec.parents if (p := parent / "bin/bash.exe").is_file()) if git_exec else shutil.which("sh")
folder = Path(tempfile.mkdtemp(prefix="kasa-lau-sh-"))
(folder / "helper.jar").write_bytes(JAR.read_bytes())


def in_shell(digest):
    command = L.launch_command(["socket=km_x"], digest).replace(L.REMOTE_JAR, "helper.jar").replace("exec app_process", "echo STARTED")
    return subprocess.run([shell, "-c", command], cwd=folder, capture_output=True, text=True).stdout.strip()


good, bad = in_shell(DIGEST), in_shell("f" * 64)
(folder / "helper.jar").write_bytes(JAR.read_bytes() + b"x")
changed = in_shell(DIGEST)
(folder / "helper.jar").unlink()
missing = in_shell(DIGEST)
check("the shell starts it only for exactly this file", good.startswith("STARTED") and bad == changed == missing == "KM_STALE", f"{good[:30]!r} {bad} {changed} {missing}")
shutil.rmtree(folder, ignore_errors=True)
print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
