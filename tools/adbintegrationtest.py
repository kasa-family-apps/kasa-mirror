# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Which adb the program runs, and Setup's ADB step (ADB-KURULUM-ENTEGRASYON-01), without a phone and without a network:  python tools/adbintegrationtest.py
  * an adb found on the computer is run only when it is compatible (protocol >= 1.0.41) and trusted (valid Google LLC signature, checked by Windows before it is run); the
    developer's own KASA_MIRROR_ADB is taken as it is; another project's bundle (scrcpy) is never taken; nothing of any adb is changed, started as a server or killed
  * the step Setup runs after copying the files: an adb that is already usable is never downloaded again; without --accept nothing is downloaded; with it the program's own
    download runs; a failure gives exit code 3 and never raises; the result file says what happened
  * the real command line (`python -m kasamirror --adb-setup`) runs with no window"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kasamirror.arms import devices  # noqa: E402
from kasamirror.arms.devices import adb_download as dl  # noqa: E402
from kasamirror.host import adb, authenticode  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


tmp = Path(tempfile.mkdtemp(prefix="kasa-adbint-"))


def make(folder, content=b"MZ-fake"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "adb.exe").write_bytes(content)
    return folder / "adb.exe"


versions = {}                          # file name -> what `adb version` "reports"
signers = {}                           # file name -> publisher, or None for unsigned
runs = []


def fake_probe(path):
    runs.append(str(path))
    return versions.get(str(path).lower())


def fake_require(path, publisher, revocation=True):
    assert revocation is False, "an adb that is already on the computer is checked without an online revocation lookup"
    who = signers.get(str(path).lower())
    if who is None:
        raise authenticode.AuthenticodeError("no signature")
    if who != publisher:
        raise authenticode.AuthenticodeError(f"signed by {who}")


adb.probe = fake_probe
authenticode.require_signed_by = fake_require
env = {"LOCALAPPDATA": str(tmp / "local"), "PATH": ""}


def register(path, version, signer):
    versions[str(path).lower()] = version
    signers[str(path).lower()] = signer


own = make(tmp / "local" / "KASA Mirror" / "platform-tools")
sdk = make(tmp / "local" / "Android" / "Sdk" / "platform-tools")
register(sdk, (1, 0, 41), "Google LLC")
adb._usable.clear()
check("a compatible, trusted adb of an installed Android SDK is found and used (nothing is downloaded)", adb.find_adb(env) == str(sdk))
register(own, (1, 0, 41), "Google LLC")
adb._usable.clear()
check("the copy KASA Mirror downloaded earlier comes first", adb.find_adb(env) == str(own))
register(own, (1, 0, 40), "Google LLC")
adb._usable.clear()
check("a copy that is too old (protocol 1.0.40) is not used; the next compatible one is", adb.find_adb(env) == str(sdk))
register(own, (1, 0, 41), None)
adb._usable.clear()
check("a copy without a valid signature is not run as the program's adb", adb.find_adb(env) == str(sdk))
register(own, (1, 0, 41), "Somebody Else Ltd")
adb._usable.clear()
check("a validly signed copy of ANOTHER publisher is not trusted either", adb.find_adb(env) == str(sdk))
register(sdk, None, "Google LLC")
adb._usable.clear()
check("a file that does not run as an adb (no version answer) is skipped; with nothing usable the answer is None", adb.find_adb(env) is None)
check("running `adb version` is all that was done to a candidate (no server, no other command): the probe is the only call", all(r.lower().endswith("adb.exe") for r in runs))

path_dir = tmp / "bin"
scrcpy_dir = tmp / "scrcpy-win64"
make(path_dir)
make(scrcpy_dir)
register(path_dir / "adb.exe", (1, 0, 41), "Google LLC")
register(scrcpy_dir / "adb.exe", (1, 0, 41), "Google LLC")
register(sdk, None, "Google LLC")
adb._usable.clear()
check("an adb found through PATH is used when it passes; another project's bundle (scrcpy) never is",
      adb.find_adb({**env, "PATH": f"{scrcpy_dir};{path_dir}"}) == str(path_dir / "adb.exe") and adb.find_adb({**env, "PATH": str(scrcpy_dir)}) is None)
dev = make(tmp / "dev")
check("the developer's own KASA_MIRROR_ADB is taken as it is (the stand-in of the phone-free runs relies on it)", adb.find_adb({**env, "KASA_MIRROR_ADB": str(dev)}) == str(dev))
register(sdk, (1, 0, 41), "Google LLC")
adb._usable.clear()
adb.find_adb(env)
n = len(runs)
adb.find_adb(env)
adb.find_adb(env)
check("the verdict for the same files is remembered while the program runs (no second probe)", len(runs) == n, f"{len(runs) - n} probes")
sdk.write_bytes(b"MZ-changed-and-longer")
adb.find_adb(env)
check("a changed file is judged again (and only that one)", len(runs) == n + 1, f"{len(runs) - n} probes")

# ---- Setup's step
dl_calls = {"catalogue": 0, "install": 0}
state = {"fail": False}


def fake_catalogue(timeout=30):
    dl_calls["catalogue"] += 1
    return dl.PlatformTools("37.0.1", "https://dl.google.com/android/repository/platform-tools_r37.0.1-win.zip", 8_000_000, "0" * 40, "")


def fake_install(info, folder=None, progress=None, verify=None):
    dl_calls["install"] += 1
    if state["fail"]:
        raise dl.FetchError("the connection was cut")
    return Path("adb.exe")


dl.fetch_catalogue = fake_catalogue
dl.install = fake_install
found = {"path": None}
adb.find_adb = lambda env=None: found["path"]
result = tmp / "result.txt"
found["path"] = "C:/something/adb.exe"
code = devices.installer_step(["x", "--adb-setup", "--accept", "--result", str(result)])
check("an adb that is already usable: nothing is downloaded again, exit 0, result 'present'", code == 0 and dl_calls == {"catalogue": 0, "install": 0} and result.read_text().strip() == "present", str(dl_calls))
found["path"] = None
code = devices.installer_step(["x", "--adb-setup", "--result", str(result)])
check("no adb and the user skipped the step (no --accept): nothing is downloaded, exit 2, result 'skipped'", code == 2 and dl_calls == {"catalogue": 0, "install": 0} and result.read_text().strip() == "skipped")
code = devices.installer_step(["x", "--adb-setup", "--accept", "--result", str(result)])
check("no adb and accepted: the program's own download runs once, exit 0, result 'installed'", code == 0 and dl_calls == {"catalogue": 1, "install": 1} and result.read_text().strip() == "installed", str(dl_calls))
found["path"] = "C:/something/adb.exe"
code = devices.installer_step(["x", "--adb-setup", "--check", "--result", str(result)])
check("Setup's question (--check) with a usable adb: exit 0, 'present', nothing is downloaded", code == 0 and result.read_text().strip() == "present" and dl_calls == {"catalogue": 1, "install": 1}, str(dl_calls))
found["path"] = None
code = devices.installer_step(["x", "--adb-setup", "--check", "--accept", "--result", str(result)])
check("Setup's question with no usable adb (none, damaged, too old, not Google's): exit 4, 'none', and even with --accept nothing is downloaded by a question", code == 4 and result.read_text().strip() == "none" and dl_calls == {"catalogue": 1, "install": 1}, str(dl_calls))
state["fail"] = True
code = devices.installer_step(["x", "--adb-setup", "--accept", "--result", str(result)])
check("the connection is cut: exit 3, the reason in the result file, nothing raised", code == 3 and result.read_text().startswith("failed: ") and "cut" in result.read_text())
state["fail"] = False
code = devices.installer_step(["x", "--adb-setup", "--accept"])
check("without a result file it still works", code == 0)

# ---- the real command line, in a child process, with the phone-free stand-in as adb: no window, no network, exit 0 'present'
stand_in = tmp / "adb.cmd"
stand_in.write_text("@echo off\r\nexit /b 1\r\n", encoding="ascii")
child_env = dict(os.environ, KASA_MIRROR_ADB=str(stand_in), PYTHONIOENCODING="utf-8", LOCALAPPDATA=str(tmp / "child-local"))
result2 = tmp / "result2.txt"
run = subprocess.run([sys.executable, "-m", "kasamirror", "--adb-setup", "--accept", "--result", str(result2)], cwd=ROOT, env=child_env, capture_output=True, text=True, timeout=120)
check("`python -m kasamirror --adb-setup --accept` runs headless: exit 0, result 'present', no output, no window", run.returncode == 0 and result2.read_text().strip() == "present" and not run.stdout.strip(), f"{run.returncode} {run.stderr[-200:]}")
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
