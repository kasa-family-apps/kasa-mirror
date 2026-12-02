# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Watches for phones being plugged in or removed."""
from __future__ import annotations

import dataclasses
import threading
import time

from PySide6.QtCore import QObject, Signal

from ...host import adb
from ...ports import wifi_serial
from . import capability, identity
from .change_watch import ChangeWatch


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

    def start(self):
        self._thread.start()
        self._watch.start()

    def stop(self):
        self._stop.set()
        self._watch.stop()
        self._wake.set()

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

    def _loop(self):
        last = None
        while not self._stop.is_set():
            self._wake.clear()                           # whatever happens from here on is read in the next turn
            try:
                if self._force:
                    try:
                        adb.reconnect_offline()          # Yenile: a link that went dead is tried again (ready phones are not touched)
                    except Exception:
                        pass
                devices = self._with_facts(adb.list_devices())
                devices = self._one_entry_per_phone(devices)
                devices = self._without_stale(devices)
                if devices != last or self._force:
                    self._force = False
                    last = devices
                    self.changed.emit(devices)
            except Exception as e:  # adb missing or server restarting
                self.failed.emit(str(e))
            self._wake.wait(self._interval)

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
