# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Wireless arm: Android 11+ wireless debugging, the encrypted way only (KABLOSUZ-YANSITMA-01). Its control centre is WirelessArm; the files are its suckers, each with
one job:

  qrcode    a small QR Code encoder of our own (no library)
  payload   the pairing text `WIFI:T:ADB;S:...;P:...;;` and its fresh, one-time secrets
  mdns      what the phones on the local network announce (`adb mdns services`), and which addresses are acceptable
  flows     the pairing and connecting steps (QR, six-digit code, connect), testable with made-up adb answers
  known     which phones were paired here (a short fingerprint only) and the gentle reconnecting of exactly those
  panel     the three sections (QR code / pairing code / phones on this network) shown inside Settings > Bağlantı

The arm never starts a mirror: a connected phone is only listed, like a phone on a cable, and is shown when the user presses Mirror. It uses no `adb tcpip`, no cloud or relay
server, installs nothing on the phone, never stops the adb server, and keeps no pairing secret anywhere."""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, Signal

from ...host import adb
from ...ports import hardware_serial
from . import flows, known, mdns
from .panel import WirelessPanel

ROUND_SECONDS = 10                     # the reconnect look at the network (only when a phone was paired here)
IDLE_SECONDS = 300                     # while no phone was paired here the thread only wakes now and then (or at once when one is paired)


class WirelessArm(QObject):
    adb_needed = Signal()                # the user wanted a wireless connection and there is no usable adb: the brain offers the preparation window

    def __init__(self):
        super().__init__()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._retry = known.Retry()
        self._wake = threading.Event()
        self._devices: list = []                              # the latest device list (to learn the names of phones paired here)

    def panel(self) -> WirelessPanel:
        """The wireless sections for the Settings window (a new one for the window that asks; a phone paired in it is remembered here)."""
        panel = WirelessPanel()
        panel.paired.connect(self._paired_here)
        panel.adb_needed.connect(self.adb_needed)
        return panel

    def start(self):
        """Begin the quiet reconnecting of phones paired here (it asks nothing of the network while no phone was paired here)."""
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="wifi-reconnect", daemon=True)
            self._thread.start()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def set_devices(self, devices: list):
        """The connected phones changed: the names of the ones paired here are noted, as they themselves reported them over the connection that already exists. Nothing is
        contacted for this. (A connection adb names by address alone carries no serial number and is not used for a name.)"""
        self._devices = list(devices)
        self._learn()

    def _learn(self):
        if not known.known():
            return
        for device in self._devices:
            if not device.online or not (device.name or device.model):
                continue
            for adb_serial in (device.serial, *device.via):
                if known.remember_name(hardware_serial(adb_serial), device.name or device.model):
                    break

    def _paired_here(self, serial: str):
        known.remember(serial)
        self._learn()
        self._wake.set()                                      # the quiet reconnecting starts looking for this phone now

    def _loop(self):
        while not self._stop.is_set():
            self._wake.wait(ROUND_SECONDS if known.known() else IDLE_SECONDS)
            self._wake.clear()
            if self._stop.is_set():
                break
            try:
                self.round()
            except Exception:
                pass                                          # no adb, no network: nothing to do, try again later

    def round(self, now: float | None = None) -> list[str]:
        """One reconnect round (also used by the tests)."""
        paired = known.known()
        if not paired:
            return []
        listed = mdns.parse_services(adb.mdns_services())
        if not known.candidates(listed, paired):
            self._retry.keep_only(set())                      # nothing of ours on the network: no other question is asked (one local list per round, no device list)
            return []
        have = {hardware_serial(d.serial) for d in adb.list_devices() if d.online}
        return known.reconnect_step(listed, have, paired, self._retry, time.monotonic() if now is None else now, self._connect_checked)

    @staticmethod
    def _connect_checked(address: str, serial: str, name: str = "") -> bool:
        """Connect, then make sure that what answered really is the phone that was announced (its own serial number, asked over that very connection). A look-alike that
        announced someone else's name is disconnected at once and counts as a failure (the tries then get further and further apart)."""
        if flows.connect_to(address).kind != "connected":
            return False
        answered = ""
        for adb_serial in (address, f"{name}._adb-tls-connect._tcp" if name else ""):        # adb names the connection by address or by the service name
            if adb_serial and not answered:
                answered = adb.identity(adb_serial)[0].strip().lower()
        if answered and answered == serial.strip().lower():
            return True
        adb.disconnect(address)
        return False


__all__ = ["WirelessArm"]
