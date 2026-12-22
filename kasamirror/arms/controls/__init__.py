# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Controls arm: the phone's own buttons and orientation. Its control centre is ControlsArm; the files are
its suckers, each with one job:

  navigation       back, home, recent apps, power, volume
  physical_screen  the phone's own screen dark while the mirroring goes on (FIZIKSEL-EKRAN-01)
  phone_rotation   portrait and landscape of the phone itself
  clipboard        the phone's clipboard text to this computer, when asked
  awake_keeper     no connected phone's screen switches off by itself while the Settings switch is on: a signal "in use" to the phone, no setting changed
  awake_signal     the signal thread of one phone (its interval follows the phone's own screen timeout)
  awake_restore    gives back what earlier versions changed (the phone's screen timeout), once, only while it is still the value they set
"""
from __future__ import annotations

import threading
from weakref import WeakValueDictionary

from ...host import device_prefs
from ...ports import Action, Device, PhoneLinkPort, hardware_serial
from .awake_keeper import AwakeKeeper
from .clipboard import PhoneClipboard
from .navigation import navigation_actions
from .physical_screen import PhysicalScreen
from .phone_rotation import PENDING, ConnectedRotationLink, PhoneRotation


class ControlsFeature:
    """The controls of one phone."""

    def __init__(self, link: PhoneLinkPort, rotation: PhoneRotation):
        self._link = link
        self.rotation = rotation
        self.clipboard = PhoneClipboard(link)
        self.screen = PhysicalScreen(link)
        self.message = self.clipboard.message
        self.screen.message.connect(self.message)

    def actions(self) -> list[Action]:
        return navigation_actions(self._link) + self.screen.actions() + self.rotation.actions() + self.clipboard.actions()

    def close(self) -> None:
        """This phone's tab or the program closes: what the controls changed on the phone is given back (rotation settings)."""
        self.rotation.close()


class ControlsArm:
    def __init__(self):
        self._online: set[str] = set()
        self._locks = WeakValueDictionary()
        self._attached = WeakValueDictionary()
        self._links = WeakValueDictionary()          # adb serial -> the open connection of a mirrored phone

    def _lock(self, serial: str):
        lock = self._locks.get(serial)
        if lock is None:
            lock = threading.Lock()
            self._locks[serial] = lock
        return lock

    def attach(self, link: PhoneLinkPort) -> ControlsFeature:
        key = hardware_serial(link.serial)
        self._links[link.serial] = link
        rotation = PhoneRotation(link, self._lock(key))
        self._attached[key] = rotation
        return ControlsFeature(link, rotation)

    def set_devices(self, devices: list[Device]):
        online = {hardware_serial(d.serial): d.serial for d in devices if d.online}
        arrived = online.keys() - self._online
        self._online = set(online)
        for key in arrived:
            attached = self._attached.get(key)
            if (attached is None or attached.is_closed()) and device_prefs.get(online[key], PENDING):
                PhoneRotation(ConnectedRotationLink(online[key]), self._lock(key))

    def awake_keeper(self, session) -> AwakeKeeper:
        """The one keeper of "keep the phones' screens on" (Settings > Bağlantı): it looks after every connected phone, mirrored or not; a mirrored one over its connection."""
        return AwakeKeeper(helper=self._mirrored, session=session)

    def _mirrored(self, serial: str):
        link = self._links.get(serial)
        return link if link is not None and hasattr(link, "keep_active") else None


__all__ = ["ControlsArm", "ControlsFeature", "AwakeKeeper"]
