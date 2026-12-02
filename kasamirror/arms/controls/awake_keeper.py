# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeping every connected phone's screen from switching off by itself while the Settings switch "Telefon ekranını uyanık tut" is on, mirrored or not, cable or Wi-Fi.

The one safe way Android offers that also works on a battery: the phone's own screen timeout is set to the largest value Android accepts (2147483647 ms, about 24.8 days
without a touch: no limit of this program's own, and any touch starts it again) and the earlier value is given back later. Nothing is bypassed: the lock screen and its timing
are not touched, the power button turns the screen off at once and nothing ever wakes it. "Stay awake while charging" is not used (it does nothing on a battery).

The earlier value is given back when the switch is turned off, when the program ends, and, when the phone was out of reach at that moment, the next time it connects. Only a
value this program set is undone: if the phone's timeout is no longer ours, the user changed it, and it is left as it is (and not set again until the switch is turned on again).
A phone that does not accept or keep the value is reported and left alone. The earlier value is noted by the phone's own serial number, so a note made over a cable is honoured
over Wi-Fi too. Each connection has a background thread of its own, so no phone waits for another; two connections of one phone never write at the same time. A mirrored phone is asked and
set by the program's helper over its open connection (milliseconds); otherwise, or when that does not answer or write, by `adb shell`, where giving a value back is one
command that looks, writes and reports on the phone. No helper is ever started for this. A user who never turns the switch on pays nothing."""
from __future__ import annotations

import queue
import shlex
import threading
import time

from PySide6.QtCore import QObject, QSettings, Signal

from ...host import adb, device_prefs, userdata
from ...ports import Device, hardware_serial, tr

GLOBAL_KEY = "connection/stay_awake"            # the Settings switch
LEGACY_WANTED = "stay_awake"                   # device_prefs: what an earlier version noted for one phone (counts only while the switch was never used)
PENDING = "stay_awake_restore"                  # device_prefs: the timeout (ms) this program owes the phone back, "" when nothing is owed
FOREVER_MS = 2_147_483_647                      # the largest value Android's setting takes
EARLIER_MS = 3_600_000                          # the value an earlier version set (still "ours" when a note says so)
QUESTION = "settings get system screen_off_timeout; getprop ro.serialno"
SET = "settings put system screen_off_timeout"
SKIPPED_KINDS = ("tv", "car", "watch")          # screens whose timeout is not the user's "phone screen"
_NOTES = threading.Lock()


def _settings() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def global_wanted() -> bool | None:
    """The Settings choice (True / False), or None while the user never used the switch."""
    value = _settings().value(GLOBAL_KEY, None)
    return None if value is None else str(value).lower() == "true"


def set_global(on: bool) -> None:
    s = _settings()
    s.setValue(GLOBAL_KEY, "true" if on else "false")
    s.sync()


def _anything_to_do() -> bool:
    """False when no phone can need anything: the switch is off or unused and nothing is noted (then no phone is asked anything at all)."""
    if global_wanted():
        return True
    s = _settings()
    return any((k.endswith("/" + PENDING) or (global_wanted() is None and k.endswith("/" + LEGACY_WANTED))) and str(s.value(k, "")) for k in s.allKeys())


def _number(text: str) -> int | None:
    try:
        value = int(text.strip())
    except ValueError:
        return None
    return value if value > 0 else None


def set_command(value: int) -> str:
    """Write the timeout and report it, in one go."""
    return f"{SET} {int(value)}; {QUESTION}"


def give_back_command(phone: str, value: int) -> str:
    """In one go on the phone: only if it is the phone `phone` and its timeout is still one this program set, put `value` back; report the timeout before and after
    and the phone's serial number (three lines)."""
    return (f'p=$(getprop ro.serialno); b=$(settings get system screen_off_timeout); if [ "$p" = {shlex.quote(phone)} ]; then case $b in {FOREVER_MS}|{EARLIER_MS}) {SET} {int(value)};; esac; fi; '
            f'echo "$b"; settings get system screen_off_timeout; echo "$p"')


def _run(serial: str, command: str) -> str:
    try:
        return adb.run(["shell", command], serial, timeout=8).stdout.strip()
    except Exception:
        return ""


class AwakeKeeper(QObject):
    message = Signal(str, int)                  # text for the status line and how long to show it (ms)

    def __init__(self, run=_run, helper=None):
        super().__init__()
        self._run = run                         # (serial, shell command) -> what it printed, "" on failure
        self._helper = helper or (lambda serial: None)      # serial -> the open connection of a mirrored phone (screen_timeout / set_screen_timeout), or None
        self._online: set[str] = set()          # the connected phones (guarded by _lock)
        self._lock = threading.Lock()
        self._jobs: dict[str, queue.Queue] = {}          # connection -> its work, in order, on a thread of its own
        self._phone_of: dict[str, str] = {}               # connection -> the serial number its phone last reported
        self._phone_locks: dict[str, threading.Lock] = {}    # one phone is changed by one connection at a time
        self._writes: dict[str, int] = {}                # phone -> how often this program changed it or its note

    # ---- what the program tells it --------------------------------------------------------------------------------------

    @staticmethod
    def wanted() -> bool:
        return bool(global_wanted())

    def set_devices(self, devices: list[Device]):
        """The list of phones changed: a phone that just connected is looked after."""
        now = {d.serial for d in devices if d.online and d.kind not in SKIPPED_KINDS}
        with self._lock:
            new, self._online = now - self._online, now
        if new and _anything_to_do():
            for serial in sorted(new):
                self._put_job(self._arrived, serial)

    def set_enabled(self, on: bool):
        """The Settings switch: kept at once, and every connected phone follows."""
        set_global(on)
        for serial in self._connected():
            self._put_job(self._apply if on else self._restore, serial, *((True,) if on else ()))

    def wait(self, timeout: float = 5.0) -> bool:
        """Wait until the work asked for so far is done (used when the program ends, and by the tests)."""
        end = time.monotonic() + timeout
        while self._unfinished() and time.monotonic() < end:
            time.sleep(0.01)
        return not self._unfinished()

    def shutdown(self, timeout: float = 6.0):
        """The program is closing: every connected phone gets its own timeout back now (the Settings choice is kept for the next start)."""
        if _anything_to_do():
            for serial in self._connected():
                self._put_job(self._restore, serial)
            self.wait(timeout)

    # ---- the work (a thread for each connection) -----------------------------------------------------------------------

    def _connected(self) -> list[str]:
        with self._lock:
            return sorted(self._online)

    def _unfinished(self) -> bool:
        with self._lock:
            return any(jobs.unfinished_tasks for jobs in self._jobs.values())

    def _put_job(self, fn, serial: str, *args):
        with self._lock:
            jobs = self._jobs.get(serial)
            new = jobs is None
            if new:
                jobs = self._jobs[serial] = queue.Queue()
            jobs.put((fn, (serial, *args)))
        if new:
            threading.Thread(target=self._loop, args=(jobs,), name=f"kasa-awake-{serial}", daemon=True).start()

    @staticmethod
    def _loop(jobs: queue.Queue):
        while True:
            fn, args = jobs.get()
            try:
                fn(*args)
            except Exception:
                pass                            # a phone that went away mid-question: its note stays for next time
            finally:
                jobs.task_done()

    def _ask(self, serial: str) -> tuple[int | None, str]:
        link = self._helper(serial)
        answer = link.screen_timeout() if link is not None else None
        if answer and answer[1]:
            self._phone_of[serial] = answer[1]
            return answer
        return self._read_reply(serial, self._run(serial, QUESTION))

    def _read_reply(self, serial: str, reply: str) -> tuple[int | None, str]:
        lines = reply.split()
        current = _number(lines[0]) if lines else None
        phone = lines[1] if len(lines) > 1 else hardware_serial(serial)
        if current is not None:
            self._phone_of[serial] = phone
        return current, phone

    def _write(self, serial: str, value: int) -> int | None:
        """Write the timeout; the value the phone reports afterwards (None: no answer)."""
        link = self._helper(serial)
        answer = link.set_screen_timeout(value) if link is not None else None
        if answer and answer[0] and answer[1] > 0:
            return answer[1]
        return self._read_reply(serial, self._run(serial, set_command(value)))[0]

    def _give_back_by_helper(self, serial: str, phone: str, owed: int) -> bool:
        """True when the open connection settled it: given back, or found to be no longer ours. False: the adb command is to try (nothing is forgotten)."""
        link = self._helper(serial)
        seen = link.screen_timeout() if link is not None else None
        if not seen or seen[1] != phone:
            return False
        if seen[0] in (FOREVER_MS, EARLIER_MS):
            answer = link.set_screen_timeout(owed, seen[0])                   # only if it is still the value just seen
            if not answer or not answer[0] or answer[1] != owed or answer[2] != phone:
                return False
        self._owe(phone, None)
        self._changed(phone)
        return True

    def _lock_of(self, phone: str) -> threading.Lock:
        with self._lock:
            return self._phone_locks.setdefault(phone, threading.Lock())

    def _changed(self, phone: str):
        with self._lock:
            self._writes[phone] = self._writes.get(phone, 0) + 1

    def _asked_alone(self, serial: str, work):
        """Ask the phone, then run `work(current, phone)` while no other connection changes this phone; asked again when one did since the question."""
        seen = dict(self._writes)
        current, phone = self._ask(serial)
        if current is None:
            return
        with self._lock_of(phone):
            if self._writes.get(phone) != seen.get(phone):
                current, again = self._ask(serial)
                if current is None or again != phone:
                    return
            work(current, phone)

    @staticmethod
    def _owed(phone: str) -> int | None:
        return _number(device_prefs.get(phone, PENDING, ""))

    @staticmethod
    def _owe(phone: str, value: int | None):
        with _NOTES:                                                # phones answer at the same time: the settings file is written by one at a time
            device_prefs.put(phone, PENDING, str(value) if value else "")

    def _arrived(self, serial: str):
        def work(current: int, phone: str):
            chosen = global_wanted()
            if chosen or (chosen is None and device_prefs.get(phone, LEGACY_WANTED, "") == "1"):
                self._apply_to(serial, current, phone, False)
            elif self._owed(phone):
                self._restore_to(serial, current, phone)

        self._asked_alone(serial, work)

    def _apply(self, serial: str, asked_now: bool):
        """`asked_now`: the user has just turned the switch on. Otherwise a phone that came (back) is looked after without overriding what the user changed on it."""
        self._asked_alone(serial, lambda current, phone: self._apply_to(serial, current, phone, asked_now))

    def _apply_to(self, serial: str, current: int, phone: str, asked_now: bool):
        owed = self._owed(phone)
        if owed:
            if current in (FOREVER_MS, EARLIER_MS):
                if current != FOREVER_MS:
                    self._write(serial, FOREVER_MS)
                    self._changed(phone)
                return                                             # ours, still in force: the earlier value stays noted
            self._owe(phone, None)                                  # the user has set their own value since
            self._changed(phone)
            if not asked_now:
                return
        if current >= FOREVER_MS:
            return                                                  # already never: nothing to change, nothing to give back
        self._owe(phone, current)                                   # the note first: whatever happens next, the earlier value is known
        self._changed(phone)
        after = self._write(serial, FOREVER_MS)
        if after != FOREVER_MS:
            if after is not None:
                if after != current:
                    self._write(serial, current)
                self._owe(phone, None)
                self.message.emit(tr("awake.failed"), 8000)

    def _restore(self, serial: str):
        phone = self._phone_of.get(serial)
        if phone is not None:
            with self._lock_of(phone):
                owed = self._owed(phone)
                if not owed:
                    return
                if self._give_back_by_helper(serial, phone, owed):
                    return
                lines = self._run(serial, give_back_command(phone, owed)).split()
                before = _number(lines[0]) if lines else None
                if len(lines) < 3 or before is None:
                    return                                          # out of reach: the note stays for the next connection
                if lines[2] == phone:
                    if before not in (FOREVER_MS, EARLIER_MS) or _number(lines[1]) == owed:
                        self._owe(phone, None)                      # not ours any more (the user's value stays), or given back
                        self._changed(phone)
                    return
            self._phone_of.pop(serial, None)                        # another phone answers on this connection now: ask it afresh
        self._asked_alone(serial, lambda current, found: self._restore_to(serial, current, found))

    def _restore_to(self, serial: str, current: int, phone: str):
        owed = self._owed(phone)
        if not owed:
            return
        if current not in (FOREVER_MS, EARLIER_MS):
            self._owe(phone, None)                                  # not ours any more: the user's value stays
            self._changed(phone)
            return
        if self._write(serial, owed) == owed:
            self._owe(phone, None)
            self._changed(phone)
