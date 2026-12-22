# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Putting an APK on one phone through adb and nothing else (APK-KURULUM-01). Three small jobs, each a plain function over the program's own adb helpers (so the stand-in adb of the
phone-free tests answers them): what version of the app the phone has, the installation itself, and opening the app afterwards.

The installation is always `adb install -r`: a newer or equal version is put over the old one and the app's data stays. Never `-d` (no downgrade), never an uninstall: an app that Android
refuses to update (another signature, an older version) is reported, not removed. Android's own checks and prompts (install over USB, unknown sources, Play Protect) are not touched."""
from __future__ import annotations

import re
import subprocess

from ...host import adb

INSTALL_TIMEOUT = 600.0           # a big app over a slow cable: ten minutes, then it is reported as not done
_FAILURE = re.compile(r"Failure \[([A-Z_0-9]+)")
_VERSION = re.compile(r"versionName=(\S+)")

# what Android says -> the translation key of the sentence the person reads
REASONS = {
    "INSTALL_FAILED_USER_RESTRICTED": "apk.err.restricted",
    "INSTALL_FAILED_VERSION_DOWNGRADE": "apk.err.downgrade",
    "INSTALL_FAILED_UPDATE_INCOMPATIBLE": "apk.err.signature",
    "INSTALL_FAILED_INCONSISTENT_CERTIFICATES": "apk.err.signature",
    "INSTALL_FAILED_INSUFFICIENT_STORAGE": "apk.err.storage",
    "INSTALL_FAILED_OLDER_SDK": "apk.err.sdk",
    "INSTALL_FAILED_NO_MATCHING_ABIS": "apk.err.abi",
    "INSTALL_FAILED_INVALID_APK": "apk.err.invalid",
    "INSTALL_PARSE_FAILED_NOT_APK": "apk.err.invalid",
    "INSTALL_PARSE_FAILED_BAD_MANIFEST": "apk.err.invalid",
    "INSTALL_PARSE_FAILED_NO_CERTIFICATES": "apk.err.invalid",
}


def installed_version(serial: str, package: str) -> str | None:
    """The version name the phone has of this package, "" when it is installed without one, None when it is not installed (or the phone did not answer)."""
    try:
        text = adb.shell_output(["dumpsys", "package", package], serial, 12)
    except Exception:                                                  # noqa: BLE001
        return None
    if f"Package [{package}]" not in text:
        return None
    found = _VERSION.search(text)
    return found.group(1) if found else ""


def install(serial: str, path: str) -> tuple[bool, str]:
    """(done, the code Android gave: "" for success, "INSTALL_FAILED_..." or "NO_ANSWER"/"TIMEOUT"). Runs until adb ends; call it from a worker thread."""
    try:
        run = adb.run(["install", "-r", path], serial, timeout=INSTALL_TIMEOUT)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    except (OSError, adb.AdbNotFound):
        return False, "NO_ANSWER"
    text = (run.stdout or "") + (run.stderr or "")
    if "Success" in text and run.returncode == 0:
        return True, ""
    failure = _FAILURE.search(text)
    if failure:
        return False, failure.group(1)
    return False, "NO_ANSWER" if not text.strip() else "UNKNOWN"


def open_app(serial: str, package: str) -> bool:
    """The app's launcher entry is started (the phone's own `monkey` with one launcher event: nothing else is sent to the app)."""
    try:
        run = adb.run(["shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"], serial, timeout=20)
    except (subprocess.TimeoutExpired, OSError, adb.AdbNotFound):
        return False
    return run.returncode == 0 and "Events injected: 1" in (run.stdout or "")
