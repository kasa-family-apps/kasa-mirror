# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Watches for phones being plugged in or removed.

Start-up order (USB-ILK-ALGILAMA-01): the adb server is made ready FROM ONE PLACE first (a bare look at its port; `adb start-server` only when nobody listens), and only then do
the two readers start (the regular list and `track-devices`). Two clients that find no server both start one, one dies on the busy port and, while it dies, may hold a phone's
USB interface. A failed question is never an empty list: the list the user sees is kept and the question is asked again soon (quick retries, then the normal pace)."""
from __future__ import annotations

import dataclasses
import threading
import time

from PySide6.QtCore import QObject, Signal

from ...host import adb
from ...ports import wifi_serial
from . import capability, identity
from .change_watch import ChangeWatch


START_STEPS = (0.3, 0.6, 1.2)                      # seconds between the first four tries to make the server ready (three gaps)
WAIT_STEPS = (2.0, 4.0, 8.0, 10.0)                 # after four failed tries the server is waited for at these growing gaps (the last repeats): the readers are NOT started meanwhile
RETRY_STEPS = (0.4, 0.8, 1.6)                      # seconds before asking again after a failed question (then the normal interval)
RESTART_GAP = 20.0                                 # a server that is gone is started again no oftener than this
HOST_RETRY = 10.0                                  # seconds between two looks for the address of a ready connection that was not in the mDNS list


class DeviceTracker(QObject):
    changed = Signal(list)       # list[adb.Device]
    failed = Signal(str)

    def __init__(self, interval: float = 1.5, parent=None):
        super().__init__(parent)
        self._interval = interval
        self._stop = threading.Event()
        self._wake = threading.Event()               # Yenile: read now instead of waiting for the next turn
        self._force = False                          # ... and report even when nothing changed
        self._names: dict[str, str] = {}
        self._facts: dict[str, dict] = {}
        self._asked: dict[str, float] = {}           # serial -> when its facts were last asked for
        self._asking: set[str] = set()               # being asked right now, each on a thread of its own: no phone waits for another
        self._answers: dict[str, tuple] = {}         # what those threads brought back, taken in by the loop
        self._watch = ChangeWatch(self._wake_up)
        self._keys: dict[str, str] = {}              # serial -> trusted identity (see identity.py), asked only when a phone could be on two connections
        self._hw: dict[str, str] = {}                # ready connection -> the serial number it reports (asked only to recognise a stale entry of the same phone)
        self._host_of: dict[str, str] = {}           # ready connection named by service -> its address (adb's mDNS list), asked only to recognise a stale "<ip>:<port>" entry
        self._host_tried: dict[str, float] = {}      # when that was last asked and not found (not asked again every second)
        self._busy: frozenset = frozenset()          # serials a tab is open on: such a connection is kept (the tab must not jump to the other one)
        self._thread = threading.Thread(target=self._loop, name="device-tracker", daemon=True)
        self._retry_now = threading.Event()          # Yenile (or stop) ends the wait for the server at once
        self._failure = ""                           # the last failure that was reported (reported again only when it changes)
        self._server_started = -1e9                  # when the loop last started a server that was gone

    def start(self):
        """Returns at once: the server is made ready on a thread of its own (the window is never kept waiting), then the readers start."""
        threading.Thread(target=self._bootstrap, name="device-start", daemon=True).start()

    def _bootstrap(self):
        """The readers start ONLY when the adb server is ready. Four quick tries, then the server is waited for at growing gaps (2, 4, 8, then every 10 s) for as long as it takes: never a
        fast loop, and never readers that would start a server of their own."""
        failed = 0
        while not self._stop.is_set():
            try:
                if adb.start_server():                   # (a server that already runs is only looked at)
                    break
                self._report("adb server is not ready")
            except Exception as e:                       # no adb file, no permission: said once, tried again
                self._report(str(e))
            gap = START_STEPS[failed] if failed < len(START_STEPS) else WAIT_STEPS[min(failed - len(START_STEPS), len(WAIT_STEPS) - 1)]
            failed += 1
            self._retry_now.wait(gap)
            self._retry_now.clear()
        if self._stop.is_set():
            return
        self._failure = ""
        self._thread.start()
        self._watch.start()

    def _report(self, text: str):
        if text != self._failure:
            self._failure = text
            self.failed.emit(text)

    def stop(self):
        self._stop.set()
        self._watch.stop()
        self._wake.set()
        self._retry_now.set()

    def _wake_up(self):
        self._wake.set()

    def set_busy(self, serials):
        self._busy = frozenset(serials)

    def refresh(self):
        """The device list and the states are read again at once and reported even if unchanged. Nothing is reconnected: no adb server restart, no connection is touched; what
        was not found before is looked for again (the network names are asked again)."""
        self._host_tried.clear()
        self._force = True
        self._wake.set()
        self._retry_now.set()                            # (also ends the wait for a server that was not ready)

    def _loop(self):
        last = None
        failures = 0
        while not self._stop.is_set():
            self._wake.clear()                           # whatever happens from here on is read in the next turn
            delay = self._interval
            try:
                if self._force:
                    try:
                        adb.reconnect_offline()          # Yenile: a link that went dead is tried again (ready phones are not touched)
                    except Exception:
                        pass
                devices = self._with_facts(adb.list_devices())
                devices = self._one_entry_per_phone(devices)
                devices = self._without_stale(devices)
                failures, self._failure = 0, ""
                if devices != last or self._force:
                    self._force = False
                    last = devices
                    self.changed.emit(devices)
            except Exception as e:  # adb missing, server not reachable, a question that failed: the list the user sees stays as it is
                failures += 1
                self._report(str(e))
                self._start_gone_server(failures)
                delay = min(self._interval, RETRY_STEPS[min(failures - 1, len(RETRY_STEPS) - 1)])
            self._wake.wait(delay)

    def _start_gone_server(self, failures: int):
        """Two failed questions in a row and nobody listens any more (the server died or was never there): start it again, from here only, and no oftener than RESTART_GAP.
        A server that listens is never touched."""
        if failures < 2 or time.monotonic() - self._server_started < RESTART_GAP:
            return
        try:
            if not adb.server_listening():
                self._server_started = time.monotonic()
                adb.start_server()
        except Exception:
            pass

    def _with_facts(self, listed):
        """Each connection with what is known about its phone. A ready phone that was not asked yet is asked on a thread of its own and is on the list meanwhile as
        "preparing" (its card shows at once and cannot be opened yet); with a Wi-Fi connection beside another ready one it appears only with its answers, because only
        then can it be told whether the two are one phone."""
        for serial in list(self._answers):
            name, facts = self._answers.pop(serial)
            self._facts[serial] = facts
            if name:
                self._names[serial] = name
            self._asking.discard(serial)
        online = [d.serial for d in listed if d.online]
        may_be_twice = len(online) >= 2 and any(wifi_serial(s) for s in online)
        devices = []
        for d in listed:
            if d.online:
                self._ask(d.serial)
                if d.serial not in self._facts:
                    if not may_be_twice:
                        devices.append(dataclasses.replace(d, state="preparing"))
                    continue
            devices.append(dataclasses.replace(d, name=self._names.get(d.serial, ""), **self._facts.get(d.serial, {})))
        return devices

    def _ask(self, serial: str):
        """Ask until the phone has answered, never twice at a time and not more often than the list is read."""
        if serial in self._asking or self._facts.get(serial, {}).get("api_level") or time.monotonic() - self._asked.get(serial, -1e9) < self._interval:
            return
        self._asked[serial] = time.monotonic()
        self._asking.add(serial)

        def work():
            try:
                answer = capability.describe(serial)
            except Exception:                                  # no adb at this moment: asked again later
                answer = ("", {})
            self._answers[serial] = answer
            self._wake.set()

        threading.Thread(target=work, name=f"facts-{serial}", daemon=True).start()

    def _one_entry_per_phone(self, devices):
        """USB and Wi-Fi of one phone are one entry. The identity is asked only when it can matter: a wireless connection is present and at least two phones are ready
        (a computer with one phone, or only cables, pays nothing for this)."""
        online = [d for d in devices if d.online]
        for serial in [s for s in self._keys if not any(d.serial == s for d in online)]:
            del self._keys[serial]                                        # a connection that went away is asked again when it comes back
        if len(online) < 2 or not any(wifi_serial(d.serial) for d in online):
            return devices
        for d in online:
            if d.serial not in self._keys:
                self._keys[d.serial] = identity.trusted_key(*adb.identity(d.serial))
        return identity.merge(devices, self._keys, self._busy)

    def _without_stale(self, devices):
        """A reconnected phone's old, not-ready Wi-Fi entry is not a second phone: it is hidden while the phone is ready on another connection."""
        for serial in [s for s in self._hw if not any(d.serial == s and d.online for d in devices)]:
            del self._hw[serial]
        for serial in identity.needs_serial(devices):
            if serial not in self._hw:
                self._hw[serial] = adb.identity(serial)[0]
        for serial in [s for s in self._host_of if not any(d.serial == s and d.online for d in devices)]:
            del self._host_of[serial]
            self._host_tried.pop(serial, None)
        need = [s for s in identity.needs_host(devices) if s not in self._host_of and time.monotonic() - self._host_tried.get(s, -99.0) >= HOST_RETRY]
        if need:
            try:
                hosts = identity.service_hosts(adb.mdns_services())
            except Exception:                                              # no mDNS in this adb: nothing to learn
                hosts = {}
            for serial in need:
                if serial in hosts:
                    self._host_of[serial] = hosts[serial]
                else:
                    self._host_tried[serial] = time.monotonic()
        drop = identity.stale_offline(devices, self._hw, self._host_of)
        return [d for d in devices if d.serial not in drop] if drop else devices
