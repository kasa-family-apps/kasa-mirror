# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeping every connected phone's screen on while the Settings switch "Telefon ekranını uyanık tut" is on, mirrored or not, cable or Wi-Fi.

The way: a signal "the phone is in use" to the phone's own power service every few seconds (awake_signal), the call Android's own input path makes; the screen's inactivity timer starts
again each time. No setting of the phone is changed (not the screen timeout, not a developer option), no wake lock is held and nothing is left on the phone: the signals come from this program
only, so they end at once when the connection is cut, the program closes or crashes, or the switch goes off, and the phone goes on with its own timeout. A screen turned off by hand (power
button) or darkened by this program stays as it is: a signal does not wake a sleeping screen.

Earlier versions set the phone's screen timeout instead and noted the earlier value; awake_restore gives those back (once, when the phone is reachable, and only while the value is still the
one that version set). This control centre only decides who is looked after: every connected phone with the switch on, one signal thread each, so no phone waits for another. A user who
never turns the switch on and owes no phone anything pays nothing: no adb command, no helper on any phone."""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, QSettings, Signal

from ...host import device_prefs, userdata
from ...ports import Device, hardware_serial, tr
from .awake_restore import LEGACY_WANTED, Restorer, anything_owed, run_adb
from .awake_signal import PhoneSignal

GLOBAL_KEY = "connection/stay_awake"            # the Settings switch
SKIPPED_KINDS = ("tv", "car", "watch")          # screens whose timeout is not the user's "phone screen"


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


class AwakeKeeper(QObject):
    message = Signal(str, int)                  # text for the status line and how long to show it (ms)

    def __init__(self, run=run_adb, helper=None, session=None):
        super().__init__()
        self._restorer = Restorer(run)
        self._helper = helper or (lambda serial: None)      # serial -> the open connection of a mirrored phone (keep_active), or None
        self._session = session                             # serial -> a picture-less session of a phone that is not mirrored (the link arm makes them; the brain passes it)
        self._online: set[str] = set()                      # the connected phones (guarded by _lock)
        self._signals: dict[str, PhoneSignal] = {}
        self._jobs: list[threading.Thread] = []
        self._lock = threading.Lock()

    # ---- what the program tells it --------------------------------------------------------------------------------------

    @staticmethod
    def wanted() -> bool:
        return bool(global_wanted())

    def set_devices(self, devices: list[Device]):
        """The list of phones changed: a phone that connected is given back what an earlier version changed on it, and kept on when that is wanted; one that went is let go."""
        now = {d.serial for d in devices if d.online and d.kind not in SKIPPED_KINDS}
        with self._lock:
            new, gone, self._online = now - self._online, self._online - now, now
        for serial in sorted(gone):
            self._stop_signal(serial)
        if new and anything_owed():
            for serial in sorted(new):
                self._job(self._restorer.give_back, serial)
        for serial in sorted(now):
            self._look_after(serial)

    def set_enabled(self, on: bool):
        """The Settings switch: kept at once, and every connected phone follows."""
        set_global(on)
        for serial in self._connected():
            if on:
                self._look_after(serial)
        if not on:
            self._stop_signals()

    def wait(self, timeout: float = 5.0) -> bool:
        """Wait until the work asked for so far (giving back what an earlier version changed) is done."""
        end = time.monotonic() + timeout
        for job in list(self._jobs):
            job.join(max(0.0, end - time.monotonic()))
        return not any(job.is_alive() for job in self._jobs)

    def shutdown(self, timeout: float = 6.0):
        """The program is closing: the signals end (the phones' own timeouts are in force at once), and a phone still owed an earlier version's value gets it now while it is reachable."""
        self._stop_signals()
        if anything_owed():
            for serial in self._connected():
                self._job(self._restorer.give_back, serial)
            self.wait(timeout)

    # ---- the work -----------------------------------------------------------------------------------------------------

    def _connected(self) -> list[str]:
        with self._lock:
            return sorted(self._online)

    def _job(self, fn, serial: str):
        job = threading.Thread(target=self._guarded, args=(fn, serial), name=f"kasa-awake-job-{serial}", daemon=True)
        with self._lock:
            self._jobs = [j for j in self._jobs if j.is_alive()] + [job]
        job.start()

    @staticmethod
    def _guarded(fn, serial: str):
        try:
            fn(serial)
        except Exception:
            pass                                    # a phone that went away mid-question: its note stays for next time

    def _is_wanted(self, serial: str) -> bool:
        chosen = global_wanted()
        if chosen is None:
            return device_prefs.get(hardware_serial(serial), LEGACY_WANTED, "") == "1"       # what an earlier version noted, counts only while the switch was never used
        return chosen

    def _look_after(self, serial: str):
        """A signal thread for this phone when it is wanted and there is none running."""
        if not self._is_wanted(serial):
            return
        with self._lock:
            running = self._signals.get(serial)
            if running is not None and running.is_alive():
                return
            signal = PhoneSignal(serial, self._helper, self._session, lambda s=serial: self._still_wanted(s), lambda: self.message.emit(tr("awake.failed"), 8000))
            self._signals[serial] = signal
        signal.start()

    def _still_wanted(self, serial: str) -> bool:
        with self._lock:
            connected = serial in self._online
        return connected and self._is_wanted(serial)

    def _stop_signal(self, serial: str):
        with self._lock:
            signal = self._signals.pop(serial, None)
        if signal is not None:
            signal.stop()

    def _stop_signals(self):
        with self._lock:
            signals, self._signals = list(self._signals.values()), {}
        for signal in signals:
            signal.stop()
        end = time.monotonic() + 3
        for signal in signals:
            signal.join(max(0.0, end - time.monotonic()))
