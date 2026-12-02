# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One phone, one entry: a phone that is connected by cable AND on Wi-Fi shows up in adb twice. This file decides when two adb connections are really the same phone,
and which one the program uses.

Trust rules (a wrong merge would let one phone's screen or keys go to another, so doubt always means "keep them apart"):
  * Two connections are the same phone only when BOTH tell the same serial number AND the same Android ID, each asked over that very connection.
    A name, a model, an address or the order on the list never decides.
  * A serial number that many cheap phones and emulators share ("0123456789ABCDEF", "unknown", all one character, too short) is not an identity.
  * Different models never merge. Two cables with the same identity are not merged (something is wrong: they are shown as they are).
  * Only phones that are ready ("device") merge; one that is offline or waits for permission stays as it is.
Which one is used: a phone that is already open keeps the connection it is open on (its tab must not jump); otherwise the cable (USB first), else the Wi-Fi one."""
from __future__ import annotations

import dataclasses
import re

from ...ports import Device, hardware_serial, wifi_serial

_GENERIC = {"", "unknown", "null", "0123456789abcdef", "1234567890", "1234567890abcdef", "abcdef0123456789", "emulator", "android"}


def trusted_key(serialno: str, android_id: str) -> str:
    """The identity two connections must share, or "" when this phone cannot be told apart safely."""
    sn = (serialno or "").strip().lower()
    aid = (android_id or "").strip().lower()
    if len(sn) < 6 or sn in _GENERIC or len(set(sn)) == 1 or not aid or aid in _GENERIC or len(set(aid)) == 1:
        return ""
    return f"{sn}|{aid}"


def merge(devices: list[Device], keys: dict[str, str], busy: frozenset | set = frozenset()) -> list[Device]:
    """The list with each phone once. `keys` maps an adb serial to its trusted_key (missing or "" = unknown); `busy` are the serials a tab is open on."""
    groups: dict[str, list[Device]] = {}
    for d in devices:
        key = keys.get(d.serial, "") if d.online else ""
        if key:
            groups.setdefault(key, []).append(d)
    drop: set[str] = set()
    chosen: dict[str, Device] = {}
    for members in groups.values():
        if len(members) < 2:
            continue
        cables = [m for m in members if not wifi_serial(m.serial)]
        if len(cables) > 1 or len({m.model for m in members}) > 1:
            continue                                                  # ambiguous or different phones: never merged
        open_ones = [m for m in members if m.serial in busy]
        if len(open_ones) > 1:
            continue
        pick = open_ones[0] if open_ones else (cables[0] if cables else sorted(members, key=lambda m: m.serial)[0])
        others = tuple(sorted(m.serial for m in members if m is not pick))
        chosen[pick.serial] = dataclasses.replace(pick, via=others)
        drop.update(m.serial for m in members if m is not pick)
    out = []
    for d in devices:
        if d.serial in drop:
            continue
        out.append(chosen.get(d.serial, d))
    return out


_HOST = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3}):\d{1,5}$")


def _host(serial: str) -> str:
    m = _HOST.match(serial)
    return m.group(1) if m else ""


_SERVICE = re.compile(r"^(?P<name>\S+)\s+_adb-tls-connect\._tcp\s+(?P<host>\d{1,3}(?:\.\d{1,3}){3}):\d{1,5}$")


def service_hosts(text: str) -> dict[str, str]:
    """adb's mDNS list ("<service name>  _adb-tls-connect._tcp  <ip>:<port>") as {the connection name adb gives that phone: its address}. This is how a phone that adb
    names by its SERVICE (no address in the name) is tied to an old "<ip>:<port>" entry of the same address."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        m = _SERVICE.match(line.strip())
        if m:
            found[f"{m['name']}._adb-tls-connect._tcp"] = m["host"]
    return found


def stale_offline(devices: list[Device], asked: dict[str, str], hosts: dict[str, str] | None = None) -> set[str]:
    """The Wi-Fi entries to hide: a wireless connection that is not ready while the SAME phone is ready on another wireless connection (adb keeps the old
    name of a reconnected phone as "offline" for a moment, so the phone showed up on two cards). Hiding a card that cannot be used is harmless; this never
    joins two ready connections (merge does that, by trusted identity). The same phone is recognised by the same address (an old "<ip>:<port>" and a new one;
    for a ready connection adb names by its service the address comes from `hosts`, adb's own mDNS list: the port of a phone changes every time wireless debugging
    is switched on), or by the serial number inside adb's service name matching the serial the ready connection itself reported (`asked`: serial -> ro.serialno)."""
    ready = [d for d in devices if d.online]
    drop: set[str] = set()
    for d in devices:
        if d.online or not wifi_serial(d.serial):
            continue
        host = _host(d.serial)
        hw = hardware_serial(d.serial).lower() if hardware_serial(d.serial) != d.serial else ""
        for o in ready:
            if not wifi_serial(o.serial) or (d.model and o.model and d.model != o.model):
                continue
            if host and (_host(o.serial) == host or (hosts or {}).get(o.serial) == host):
                drop.add(d.serial)
                break
            if hw and len(hw) >= 6 and hw not in _GENERIC and len(set(hw)) > 1 and hw in (hardware_serial(o.serial).lower(), asked.get(o.serial, "").lower()):
                drop.add(d.serial)
                break
    return drop


def needs_serial(devices: list[Device]) -> list[str]:
    """The ready Wi-Fi connections whose own serial number is worth asking: only when an offline service-name entry could be theirs (nobody pays for this otherwise)."""
    hidden = [d for d in devices if not d.online and wifi_serial(d.serial) and hardware_serial(d.serial) != d.serial]
    return [d.serial for d in devices if d.online and wifi_serial(d.serial) and hardware_serial(d.serial) == d.serial] if hidden else []


def needs_host(devices: list[Device]) -> list[str]:
    """The ready Wi-Fi connections adb names by service (no address in the name) whose address is worth looking up: only when an offline "<ip>:<port>" entry could be theirs."""
    stale = [d for d in devices if not d.online and _host(d.serial)]
    return [d.serial for d in devices if d.online and wifi_serial(d.serial) and not _host(d.serial)] if stale else []
