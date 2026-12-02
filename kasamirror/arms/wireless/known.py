# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Phones paired through this program, and the quiet reconnecting of exactly those.

What is remembered: a short fingerprint of each phone's serial number (never the serial, never a pairing code or password, never an address) and, once such a phone has been connected,
the name it reported (shown on the network list). It only lets the program
reconnect a phone that was paired here when it comes back on the network; a phone on the network that was not paired here is never contacted by the program on its own.
The reconnecting is gentle: one try, then 20 seconds, 1 minute, 5 minutes, 15 minutes between tries for the same phone, and it asks nothing while no phone has been paired here."""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QSettings

from ...host import userdata
from .mdns import Service

DELAYS = (0, 20, 60, 300, 900)


def fingerprint(serial: str) -> str:
    return hashlib.sha256(serial.strip().lower().encode("utf-8")).hexdigest()[:16]


def _s() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def known() -> set[str]:
    raw = str(_s().value("wireless/paired_here", ""))
    return {x for x in raw.split(",") if x}


def remember(serial: str) -> None:
    if not serial.strip():
        return
    s = _s()
    s.setValue("wireless/paired_here", ",".join(sorted(known() | {fingerprint(serial)})))
    s.sync()


def clean_name(name: str) -> str:
    """A device name as plain text: no control characters, one line, not longer than 60."""
    return " ".join("".join(c for c in str(name) if c.isprintable()).split())[:60]


def remember_name(serial: str, name: str) -> bool:
    """Keep the name of a phone that was paired here, as the connected phone itself reported it. A phone that was not paired here is not noted. True when something changed."""
    name = clean_name(name)
    key = fingerprint(serial)
    if not name or not serial.strip() or key not in known():
        return False
    s = _s()
    if str(s.value(f"wireless/name_{key}", "")) == name:
        return False
    s.setValue(f"wireless/name_{key}", name)
    s.sync()
    return True


def name_of(serial: str) -> str:
    """The remembered name of the paired phone with this serial number, "" when there is none."""
    key = fingerprint(serial)
    return str(_s().value(f"wireless/name_{key}", "")) if serial.strip() and key in known() else ""


def forget_all() -> None:
    s = _s()
    for key in known():
        s.remove(f"wireless/name_{key}")
    s.remove("wireless/paired_here")
    s.sync()


class Retry:
    """When a phone may be tried again."""

    def __init__(self):
        self._fails: dict[str, int] = {}
        self._next: dict[str, float] = {}

    def due(self, name: str, now: float) -> bool:
        return now >= self._next.get(name, 0.0)

    def failed(self, name: str, now: float) -> None:
        n = self._fails.get(name, 0)
        self._fails[name] = n + 1
        self._next[name] = now + DELAYS[min(n + 1, len(DELAYS) - 1)]

    def worked(self, name: str) -> None:
        self._fails.pop(name, None)
        self._next.pop(name, None)

    def keep_only(self, names: set[str]) -> None:
        """A phone that left the network starts again from the beginning when it comes back."""
        for name in [n for n in self._next if n not in names]:
            self._next.pop(name, None)
            self._fails.pop(name, None)


def candidates(listed: list[Service], paired_here: set[str]) -> list[Service]:
    """The phones on the network with Wireless debugging on that were paired here (by fingerprint of the serial they announce)."""
    return [s for s in listed if s.kind == "connect" and s.hardware_serial and fingerprint(s.hardware_serial) in paired_here]


def reconnect_step(listed: list[Service], connected_serials: set[str], paired_here: set[str], retry: Retry, now: float, connect) -> list[str]:
    """One round: for each phone on the network with Wireless debugging on that was paired here and is not connected, try `connect(address, serial, name)` when it is due
    (`serial` is the serial the phone announced, `name` its service name: the caller checks that what answered really is that phone).
    Returns the addresses tried. `connected_serials` are the (hardware) serial numbers of the phones adb already has, by any connection: a phone that is on a cable is not also
    connected by Wi-Fi behind the user's back."""
    present = {s.name for s in listed if s.kind == "connect"}
    retry.keep_only(present)
    tried = []
    mine = {c.lower() for c in connected_serials}
    for svc in listed:
        if svc.kind != "connect" or not svc.hardware_serial:
            continue
        if fingerprint(svc.hardware_serial) not in paired_here or svc.hardware_serial.lower() in mine:
            continue
        if not retry.due(svc.name, now):
            continue
        tried.append(svc.address)
        if connect(svc.address, svc.hardware_serial, svc.name):
            retry.worked(svc.name)
        else:
            retry.failed(svc.name, now)
    return tried
