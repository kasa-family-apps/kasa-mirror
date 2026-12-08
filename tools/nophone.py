# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Runs the tests that need no phone, with adb replaced by a stand-in that can reach nothing:  python tools/nophone.py [test name ...]

Why: a test must never touch a real phone by accident (a connected phone would otherwise answer the program's own adb). Here KASA_MIRROR_ADB points to a stand-in that
records the call it was given in a log and fails; nothing else on the computer is changed and the real adb server is neither used nor stopped. The program finds adb
through KASA_MIRROR_ADB first, so every adb call the code under test makes lands on the stand-in. The report shows how many calls were refused and which commands they were.

Tests that need a phone (they take a serial number, or say so in their first lines) are never started: they are listed as NOT RUN.
Without names it runs the whole phone-free list below, one test per process, with a time limit each. `--ci` runs the shorter list the GitHub build uses (CI_GATE).
The exit code is 1 when any test failed, so a build that runs it stops there."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PHONE_FREE = ["architecture_check", "agenttest", "integrationstest", "agentfilestest", "agentlooktest", "adbsecuritytest", "adbintegrationtest", "opensslfreetest", "winhttptest", "instancetest", "ownerfixtest", "languagetest", "licensetest", "installercheck", "updatetest", "capturetruthtest", "capturefeedbacktest", "recnoticetest", "fileviewtest", "largetexttest", "setuplangtest", "keistest", "wirelesstest", "workflowtest", "privacypagetest",
              "privacytest", "engravetest", "headerlogotest", "readabilitytest", "layouttest", "a11ytest", "titlebartest", "statustest", "multiviewtest", "looktest", "themetest",
              "recordertest", "multibuttontest", "snipregiontest", "ffmpegtest", "audiodefaulttest", "stilltest", "rotationrestoretest", "rotationreplytest", "adbconsenttest", "gltest", "placestest", "awaketest", "storedatatest", "transferlooktest", "settingstest", "resettest", "connectiontest", "menupolishtest", "menuwindowtest", "menusynctest", "adbsynctest", "contrastaudit", "iconstest", "tearofftest", "devicelisttest", "trackertest", "texturetest", "launchertest", "devicescreentest", "magnettest", "windowfittest", "textsizetest", "transfermenutest"]
NEEDS_PHONE = ["agentphonetest", "clipboardtest", "securitytest", "multitest", "controltest", "viewtest", "menutest", "polishtest", "inputtest", "rectest", "rotatetest", "sniptest", "shortcuttest", "synctest", "statustest_serial",
               "qualitytest", "scrollhinttest", "transfertest", "transferuitest", "transferdroptest", "twophonetest", "uiselftest", "multirealtest", "autoqualitytest", "duotest",
               "pipetest", "avtest", "swipecheck", "wheelcheck", "colorcheck", "depcheck", "hwtest"]
# what the GitHub build runs before it accepts a Setup: deterministic, no phone, no dependence on this PC's fonts or display (the layout and picture tests stay on a developer's PC)
CI_GATE = ["architecture_check", "languagetest", "licensetest", "installercheck", "updatetest", "capturetruthtest", "wirelesstest", "privacypagetest", "engravetest", "recordertest", "ffmpegtest", "workflowtest"]
TIME_LIMIT = 280


def stand_in(folder: Path) -> tuple[Path, Path]:
    """The stand-in adb (a .cmd file) and its log; every call is appended to the log and answered with an error."""
    log = folder / "adb-calls.log"
    cmd = folder / "adb.cmd"
    cmd.write_text('@echo off\r\n>>"%NOPHONE_LOG%" echo %*\r\necho nophone: adb is not available in this test run 1>&2\r\nexit /b 1\r\n', encoding="ascii")
    return cmd, log


def main(argv: list[str]) -> int:
    names = CI_GATE if "--ci" in argv else ([n for n in argv if not n.startswith("--")] or PHONE_FREE)
    folder = Path(tempfile.mkdtemp(prefix="kasa_nophone_"))
    cmd, log = stand_in(folder)
    env = dict(os.environ, KASA_MIRROR_ADB=str(cmd), NOPHONE_LOG=str(log), PYTHONIOENCODING="utf-8")
    refused = [n for n in names if n in NEEDS_PHONE]
    results = []
    for name in [n for n in names if n not in NEEDS_PHONE]:
        path = ROOT / "tools" / f"{name}.py"
        if not path.is_file():
            results.append((name, "MISSING", 0.0, ""))
            continue
        t0 = time.time()
        try:
            done = subprocess.run([sys.executable, str(path)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIME_LIMIT)
            tail = (done.stdout.strip().splitlines() or [""])[-1][:110]
            ok = done.returncode == 0
            results.append((name, "PASS" if ok else "FAIL", time.time() - t0, tail))
        except subprocess.TimeoutExpired:
            results.append((name, "TIMEOUT", time.time() - t0, ""))
    for name, state, secs, tail in results:
        print(f"{state:8} {name:24} {secs:5.0f}s  {tail}")
    for name in refused:
        print(f"NOT RUN  {name:24}  needs a real phone: never started here")
    calls = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
    kinds = sorted({(c.split() or [""])[0] for c in calls})
    print(f"adb calls refused by the stand-in: {len(calls)}  commands: {kinds}")
    print("A phone cannot have been reached: every adb call of the code under test went to the stand-in.")
    return 0 if all(s == "PASS" for _, s, _, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
