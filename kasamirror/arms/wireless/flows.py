# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The pairing and connecting steps, as plain functions that take adb's commands as arguments (so every case can be tested with made-up answers, no phone needed).

Pairing with the QR code (what Android Studio does): the program shows the code; the phone that scans it starts a pairing service named like the code asked
(`studio-<random>`); the program finds THAT service by its exact name, and runs `adb pair <address>` with the code's password. Pairing with the six-digit code: the user types
the code the phone shows, for the address the phone shows (or the one found on the network). After pairing, the phone connects by its own `_adb-tls-connect` service;
adb connects to a phone it knows by itself, and the program helps with `adb connect` for that phone's address when it was paired here.

Nothing here uses `adb tcpip`; nothing is written to a file or a log; a failed or cancelled step leaves the phone as it was."""
from __future__ import annotations

import re
import subprocess
import threading
import time
from dataclasses import dataclass

from ...host import adb as _adb
from . import mdns
from .payload import Pairing, valid_code

_GUID = re.compile(r"guid=adb-(?P<serial>.+)-[A-Za-z0-9]{6}\b")


@dataclass(frozen=True)
class Outcome:
    kind: str            # see KINDS
    serial: str = ""     # the phone's own serial number when pairing told it (used to recognise the phone later), never shown in full
    address: str = ""    # the phone's wireless-debugging address when it was found


KINDS = ("paired", "connected", "wrong_code", "unreachable", "timeout", "expired", "cancelled", "no_mdns", "not_paired", "ambiguous", "bad_code", "bad_address", "failed", "adb_missing")


def classify_pair(text: str) -> Outcome:
    """The meaning of what `adb pair` printed."""
    low = text.lower()
    if "successfully paired" in low:
        m = _GUID.search(text)
        return Outcome("paired", m.group("serial") if m else "")
    if "wrong password" in low or "wrong code" in low:
        return Outcome("wrong_code")
    if "protocol fault" in low or "unable to start pairing client" in low or "connection refused" in low or "unable to connect" in low or "timed out" in low:
        return Outcome("unreachable")
    return Outcome("failed")


def classify_connect(text: str) -> str:
    """"connected" | "not_paired" | "unreachable" | "failed" for what `adb connect` printed."""
    low = text.lower()
    if "connected to" in low and "failed" not in low and "cannot" not in low:      # "connected to x" and "already connected to x"
        return "connected"
    if "failed to authenticate" in low or "unauthorized" in low or "protocol fault" in low or "certificate" in low:
        return "not_paired"
    if "cannot connect" in low or "no connection could be made" in low or "timed out" in low or "refused" in low or "unreachable" in low or "10060" in low or "10061" in low:
        return "unreachable"
    return "failed"


def pair_with_code(address: str, code: str, cancel: threading.Event | None = None, pair=None) -> Outcome:
    """The six-digit pairing code way. `address` is what the phone shows (or the network found); `pair` replaces adb's pair for tests."""
    if not valid_code(code):
        return Outcome("bad_code")
    parsed = mdns.parse_address(address)
    if parsed is None:
        return Outcome("bad_address")
    return _run_pair(f"{parsed[0]}:{parsed[1]}", code, cancel, pair)


def _run_pair(address: str, code: str, cancel, pair) -> Outcome:
    pair = pair or _adb.pair
    try:
        result = classify_pair(pair(address, code, cancel))
    except _adb.PairCancelled:
        return Outcome("cancelled")
    except subprocess.TimeoutExpired:
        return Outcome("timeout")
    except (_adb.AdbNotFound, FileNotFoundError):
        return Outcome("adb_missing")
    except OSError:
        return Outcome("failed")
    return Outcome(result.kind, result.serial, address)


def pair_with_qr(pairing: Pairing, cancel: threading.Event, timeout: float = 120, poll: float = 1.0, services=None, pair=None, on_found=None, clock=time.monotonic) -> Outcome:
    """Wait for the phone that scanned `pairing`'s code to show up on the network, then pair with it. Gives up after `timeout` seconds ("expired") or when `cancel` is set."""
    if services is None:
        services = _adb.mdns_services
        try:
            if not _adb.mdns_available():
                return Outcome("no_mdns")
        except (_adb.AdbNotFound, FileNotFoundError):
            return Outcome("adb_missing")
    deadline = clock() + timeout
    crowded = False                                            # more than one device answered with this code's exact name at some moment
    while not cancel.is_set():
        if clock() >= deadline:
            pairing.forget()
            return Outcome("ambiguous" if crowded else "expired")
        try:
            listed = mdns.parse_services(services())
        except (_adb.AdbNotFound, FileNotFoundError):
            return Outcome("adb_missing")
        except (subprocess.TimeoutExpired, OSError):
            listed = []
        mine = [s for s in listed if s.kind == "pairing" and s.name == pairing.service]          # the exact name this code asked for: no other phone is ever paired
        if len(mine) > 1:                                      # the name is the proof of WHICH phone scanned: two answers mean one of them is not that phone, so nothing is paired
            crowded = True
            cancel.wait(poll)
            continue
        if mine:
            if on_found is not None:
                on_found()
            result = _run_pair(mine[0].address, pairing.password(), cancel, pair)
            pairing.forget()
            return result
        cancel.wait(poll)
    pairing.forget()
    return Outcome("cancelled")


def connect_to(address: str, connect=None) -> Outcome:
    """`adb connect` to a wireless-debugging address of a phone that is already paired (the user chose it, or it is a phone paired here that came back)."""
    parsed = mdns.parse_address(address)
    if parsed is None:
        return Outcome("bad_address")
    connect = connect or _adb.connect
    try:
        kind = classify_connect(connect(f"{parsed[0]}:{parsed[1]}"))
    except subprocess.TimeoutExpired:
        return Outcome("timeout", address=address)
    except (_adb.AdbNotFound, FileNotFoundError):
        return Outcome("adb_missing")
    except OSError:
        return Outcome("failed")
    return Outcome(kind, address=address)


def connect_after_pairing(result: Outcome, services=None, connect=None, wait: float = 12, poll: float = 1.0, cancel: threading.Event | None = None, clock=time.monotonic) -> Outcome:
    """After a successful pairing: find the phone's connect service (same address, or the phone's own serial) and connect. adb often connects by itself; whatever the
    result, the phone shows up in the device list when it is connected, so a missing connect service is not an error."""
    services = services or _adb.mdns_services
    deadline = clock() + wait
    host = result.address.rpartition(":")[0]
    while clock() < deadline and not (cancel is not None and cancel.is_set()):
        try:
            listed = mdns.parse_services(services())
        except Exception:
            listed = []
        hit = [s for s in listed if s.kind == "connect" and ((result.serial and s.hardware_serial == result.serial) or s.host == host)]
        if hit:
            r = connect_to(hit[0].address, connect)
            return Outcome("connected" if r.kind == "connected" else "paired", result.serial, hit[0].address)
        (cancel.wait(poll) if cancel is not None else time.sleep(poll))
    return Outcome("paired", result.serial, result.address)
