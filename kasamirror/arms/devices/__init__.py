# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Devices arm: which phones are connected, and the adb that talks to them. Its control centre is
DevicesArm; the files are its suckers, each with one job:

  tracker             watches phones being plugged in or removed (and connecting over Wi-Fi)
  change_watch        hears from adb the moment that list changes, so the tracker reads at once
  capability          asks a phone, in one command, its name and what it can do
  identity            decides when a cable and a Wi-Fi connection are one phone (trusted identity only)
  adb_download        fetches Google's platform-tools (adb) from Google, with the licence and a checksum
  adb_setup_dialog    the small window that offers the download when no usable adb is on the computer
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ...host import adb
from .tracker import DeviceTracker


def installer_step(argv: list[str]) -> int:
    """`KASA Mirror.exe --adb-setup [--check | --accept] [--result FILE]`: the step Setup runs after it copied the files, with no window. A compatible, trusted adb that is already on the
    computer is never downloaded again. Without --accept (the user skipped the step in Setup) nothing is downloaded. The download is the very same one the program offers later
    (Google only, size, SHA-1, Google LLC signature, safe unpacking, a way back). Exit code: 0 = an adb is ready, 2 = skipped, 3 = could not be downloaded, 4 = (with --check) none is usable."""
    from . import adb_download

    result = argv[argv.index("--result") + 1] if "--result" in argv and argv.index("--result") + 1 < len(argv) else ""
    if "--check" in argv:                                           # Setup asks only whether a compatible, trusted adb is usable (nothing is downloaded or changed)
        code, text = (0, "present") if adb.find_adb() is not None else (4, "none")
    elif adb.find_adb() is not None:
        code, text = 0, "present"
    elif "--accept" not in argv:
        code, text = 2, "skipped"
    else:
        try:
            adb_download.install(adb_download.fetch_catalogue())
            code, text = 0, "installed"
        except adb_download.FetchError as error:
            code, text = 3, f"failed: {error}"
    if result:
        try:
            with open(result, "w", encoding="utf-8") as out:
                out.write(text + "\n")
        except OSError:
            pass
    return code


class DevicesArm(QObject):
    devices_changed = Signal(list)       # list[ports.Device]
    problem = Signal(str)                # adb missing, server restarting, ...

    def __init__(self):
        super().__init__()
        self._tracker = DeviceTracker()
        self._tracker.changed.connect(self.devices_changed)
        self._tracker.failed.connect(self.problem)

    def ensure_adb(self, parent=None) -> bool:
        """True when adb is available; otherwise offers the download (licence first). Returns the result."""
        if adb.find_adb() is None:
            from .adb_setup_dialog import AdbSetupDialog      # only a computer without a usable adb needs the window and the download: not loaded at every start
            AdbSetupDialog(parent).exec()
        return adb.find_adb() is not None

    def start(self):
        self._tracker.start()

    def stop(self):
        self._tracker.stop()

    def refresh(self):
        """Yenile: read the devices and their states again now (no connection is restarted)."""
        self._tracker.refresh()

    def set_busy(self, serials):
        """The serials a tab is open on: a phone open on Wi-Fi stays on Wi-Fi even when its cable is plugged in (the tab must not jump)."""
        self._tracker.set_busy(serials)


__all__ = ["DevicesArm", "installer_step"]
