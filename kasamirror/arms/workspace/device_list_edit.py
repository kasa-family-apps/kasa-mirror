# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Phones the user took off the device list by hand (CIHAZ-LISTESI-YONETIMI-01): the × of a card in Settings > Bağlantı.

Taking a phone off the list is NOT forgetting it: the pairing, the saved name and every other phone are untouched; only the card is hidden. A hidden phone comes back
only when it truly reconnects:
  * removed while it was ready: it stays hidden while it stays ready; once it has been away (not listed, or not ready) and is ready again, it is shown;
  * removed while it was offline: it stays hidden (a scan does not bring it back) until it is ready.
Yenile (the owner's decision of 28.11, replacing the first rule): it shows the devices that really are there again: a phone taken off the list that is ready now (reachable) comes back,
the cards of connections that are dead or not valid any more (a Wi-Fi entry that is not ready, an offline entry of a phone that is ready on another connection) are cleared, a phone is
never listed twice. Pairings and saved names are not touched (this module does not even know them); no connection, mirroring, sound or recording is touched (nothing here reaches them).

A leftover wireless connection (owner decision 29.11): adb keeps listing a Wi-Fi connection that has ended as "offline", also after the program is started again, so a card taken away
came back at every start. Such a connection is a card only if it was ready at some time while this program has been running (the phone that drops while in use keeps its card and
the Wi-Fi advice); one that was offline from the start is not shown, and is shown again as soon as it is ready. Cable connections are not affected.

This module only keeps those rules (no Qt, no adb); the workspace hides what it says and closes the phone's view."""
from __future__ import annotations

from ...ports import wifi_serial


class SeenConnections:
    """Which connections have been ready during this run (kept in memory only)."""

    def __init__(self):
        self._ready: set[str] = set()

    def filter(self, devices: list) -> list:
        """The list without the Wi-Fi connections that are offline and were never ready while the program has been running."""
        for d in devices:
            if d.online:
                self._ready.add(d.serial)
                self._ready.update(d.via)                   # the other connection of a phone shown as one card was ready too
        return [d for d in devices if not (d.state == "offline" and wifi_serial(d.serial) and d.serial not in self._ready)]


class DismissedDevices:
    def __init__(self):
        self._away: dict[str, bool] = {}          # serial -> has the phone been away (not listed / not ready) since it was taken off the list

    def dismiss(self, device) -> None:
        self._away[device.serial] = not device.usable

    def is_dismissed(self, serial: str) -> bool:
        return serial in self._away

    def refresh(self, devices: list) -> None:
        """Yenile: what is ready again comes back, what is dead or double is cleared (and stays away until it truly reconnects)."""
        for d in devices:
            if d.usable:
                self._away.pop(d.serial, None)                      # taken off by hand, but reachable: back
        for d in invalid_entries(devices):
            self._away[d.serial] = True

    def filter(self, devices: list) -> list:
        """The list the user sees: the phones that are not taken off, after a phone that really reconnected has been let back; never the same phone twice."""
        devices = unique(devices)
        present = {d.serial: d for d in devices}
        for serial in list(self._away):
            d = present.get(serial)
            if d is None or not d.usable:
                self._away[serial] = True
            elif self._away[serial]:                          # it was away and is ready again: it truly reconnected
                del self._away[serial]
        return [d for d in devices if d.serial not in self._away]


def unique(devices: list) -> list:
    """One card per connection name, however often the devices arm reported it."""
    seen, out = set(), []
    for d in devices:
        if d.serial not in seen:
            seen.add(d.serial)
            out.append(d)
    return out


def invalid_entries(devices: list) -> list:
    """The cards of connections that are dead or not valid: a Wi-Fi entry that is not ready (a connection that ended or went stale: it cannot be used or authorised), and an entry that
    is not ready of a phone (same model and name) that is ready on another connection (the same phone, listed twice). A phone on a cable that is offline or waiting for permission is
    NOT invalid: it is a real device with something to do (it is shown with its state)."""
    ready = [d for d in devices if d.usable]
    out = []
    for d in unique(devices):
        if d.usable:
            continue
        twin = any(r.serial != d.serial and r.model and r.model == d.model and (r.name or "") == (d.name or "") for r in ready)
        if wifi_serial(d.serial) or twin:
            out.append(d)
    return out
