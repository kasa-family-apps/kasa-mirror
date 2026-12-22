# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Giving back what earlier versions changed. Before keep-active, "keep the phone's screen on" set the phone's own screen timeout to the largest value Android accepts (or, still earlier, to
an hour) and noted the earlier value under the phone's own serial number. This version changes no setting; it only gives those noted values back, once, when the phone is reachable.

Only a value that is still one of ours is undone: if the timeout is anything else, the user changed it since, and it is left alone (the note is dropped). A phone that is out of reach keeps
its note for the next time it connects. The phone is told by its own serial number, so a note made over a cable is honoured over Wi-Fi too, and another phone answering on the same
address is never given the first one's value. One phone is looked after by one connection at a time; giving back is one adb command that looks, writes and reports on the phone."""
from __future__ import annotations

import shlex
import threading

from PySide6.QtCore import QSettings

from ...host import adb, device_prefs, userdata
from ...ports import hardware_serial

FOREVER_MS = 2_147_483_647                      # the largest value Android's setting takes: what the previous version set
EARLIER_MS = 3_600_000                          # the value a still earlier version set
PENDING = "stay_awake_restore"                  # device_prefs: the timeout (ms) this program still owes the phone, "" when nothing is owed
LEGACY_WANTED = "stay_awake"                    # device_prefs: what an earlier version noted for one phone as its wish (counts only while the Settings switch was never used)
QUESTION = "settings get system screen_off_timeout; getprop ro.serialno"
SET = "settings put system screen_off_timeout"


def number(text: str) -> int | None:
    try:
        value = int(text.strip())
    except ValueError:
        return None
    return value if value > 0 else None


def give_back_command(phone: str, value: int) -> str:
    """In one go on the phone: only if it is the phone `phone` and its timeout is still one a previous version set, put `value` back; report the timeout before and after
    and the phone's serial number (three lines)."""
    return (f'p=$(getprop ro.serialno); b=$(settings get system screen_off_timeout); if [ "$p" = {shlex.quote(phone)} ]; then case $b in {FOREVER_MS}|{EARLIER_MS}) {SET} {int(value)};; esac; fi; '
            f'echo "$b"; settings get system screen_off_timeout; echo "$p"')


def run_adb(serial: str, command: str) -> str:
    try:
        return adb.run(["shell", command], serial, timeout=8).stdout.strip()
    except Exception:
        return ""


def anything_owed() -> bool:
    """False when no phone can be owed anything (then no phone is asked anything at all)."""
    s = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
    return any(k.endswith("/" + PENDING) and str(s.value(k, "")) for k in s.allKeys())


class Restorer:
    def __init__(self, run=run_adb):
        self._run = run                                         # (serial, shell command) -> what it printed, "" on failure
        self._notes = threading.Lock()
        self._lock = threading.Lock()
        self._phone_locks: dict[str, threading.Lock] = {}

    def _lock_of(self, phone: str) -> threading.Lock:
        with self._lock:
            return self._phone_locks.setdefault(phone, threading.Lock())

    @staticmethod
    def owed(phone: str) -> int | None:
        return number(device_prefs.get(phone, PENDING, ""))

    def _drop(self, phone: str) -> None:
        with self._notes:                                       # phones answer at the same time: the settings file is written by one at a time
            device_prefs.put(phone, PENDING, "")

    def give_back(self, serial: str) -> None:
        """This connection's phone gets back what a previous version changed on it. Nothing happens when nothing is owed to it or it does not answer."""
        reply = self._run(serial, QUESTION).split()
        current = number(reply[0]) if reply else None
        if current is None:
            return                                              # out of reach: the note stays for the next connection
        phone = reply[1] if len(reply) > 1 else hardware_serial(serial)
        with self._lock_of(phone):
            owed = self.owed(phone)
            if not owed:
                return
            if current not in (FOREVER_MS, EARLIER_MS):
                self._drop(phone)                               # not ours any more: the user's value stays
                return
            lines = self._run(serial, give_back_command(phone, owed)).split()
            if len(lines) < 3 or number(lines[0]) is None or lines[2] != phone:
                return                                          # no answer, or another phone answered: the note stays
            if number(lines[0]) not in (FOREVER_MS, EARLIER_MS) or number(lines[1]) == owed:
                self._drop(phone)                               # given back, or found to be the user's value
