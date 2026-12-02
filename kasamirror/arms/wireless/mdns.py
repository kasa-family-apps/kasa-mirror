# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the phones on the local network announce (mDNS), as adb reports it with `adb mdns services`:

    List of discovered mdns services
    adb-14141FDF600081-QXjCrW  _adb-tls-pairing._tcp  192.168.86.38:33861      (a phone showing its pairing screen)
    adb-14141FDF600081-TnSdi9  _adb-tls-connect._tcp  192.168.86.38:33015      (a phone with Wireless debugging on)
    adb-14141FDF600081         _adb._tcp              192.168.86.38:5555       (the old, unencrypted adb over TCP: never used by this program)
    studio-g@<xeYnap/          _adb-tls-pairing._tcp  192.168.86.39:55861      (a phone that scanned a pairing QR code: the name is the one the QR code asked for)

Only the encrypted services are used. An address that is not on a private network (or is this very computer) is never paired with or connected to."""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

PAIRING = "_adb-tls-pairing._tcp"
CONNECT = "_adb-tls-connect._tcp"
_KINDS = {PAIRING: "pairing", CONNECT: "connect", "_adb._tcp": "legacy"}
_CONNECT_NAME = re.compile(r"^adb-(?P<serial>.+)-(?P<suffix>[A-Za-z0-9]{6})$")


@dataclass(frozen=True)
class Service:
    name: str
    kind: str            # "pairing" | "connect" | "legacy"
    host: str
    port: int

    @property
    def address(self) -> str:
        return f"{self.host}:{self.port}"

    @property
    def hardware_serial(self) -> str:
        """For a connect service `adb-<serial>-<random>`: the phone's own serial number as it announces it ("" when the name is not of that shape)."""
        m = _CONNECT_NAME.match(self.name)
        return m.group("serial") if m and self.kind == "connect" else ""


def tail(text: str, n: int = 4) -> str:
    """The last letters or digits of a name announced on the network, for showing: only plain characters (a name from the network is never shown as it is)."""
    return "".join(c for c in text if c.isascii() and c.isalnum())[-n:]


def private_address(host: str) -> bool:
    """True for an address of a private or link-local network that is not this computer itself."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.version == 4 and (ip.is_private or ip.is_link_local) and not (ip.is_loopback or ip.is_unspecified or ip.is_multicast)


def parse_address(text: str) -> tuple[str, int] | None:
    """"192.168.0.5:37845" -> ("192.168.0.5", 37845); anything else (a name, a public address, a bad port) -> None."""
    host, _, port = text.strip().rpartition(":")
    if not port.isascii() or not port.isdigit() or not (1 <= int(port) <= 65535) or not private_address(host):
        return None
    return host, int(port)


MAX_SERVICES = 200                  # a network that floods the list cannot make the window or the reconnecting slow


def parse_services(output: str) -> list[Service]:
    """The services in the output of `adb mdns services` (lines that are not a service, and addresses outside the private networks, are left out; at most MAX_SERVICES)."""
    found: list[Service] = []
    for line in output.splitlines()[:MAX_SERVICES * 4]:
        if len(found) >= MAX_SERVICES:
            break
        parts = line.strip().rsplit(None, 2)
        if len(parts) != 3 or parts[1] not in _KINDS:
            continue
        address = parse_address(parts[2])
        if address is None:
            continue
        found.append(Service(parts[0], _KINDS[parts[1]], address[0], address[1]))
    return found
