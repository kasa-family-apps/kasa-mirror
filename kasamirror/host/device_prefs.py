# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Choices the user makes for one particular phone (for example the resolution), remembered between sessions in the application's own
settings file. The phone is identified by a short fingerprint of its serial number, never by the serial itself."""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QSettings

from ..ports import hardware_serial
from . import userdata


def _key(serial: str, name: str) -> str:
    return f"devices/{hashlib.sha256(hardware_serial(serial).encode('utf-8')).hexdigest()[:16]}/{name}"      # a phone has the same choices by cable and on Wi-Fi


def _settings() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def get(serial: str, name: str, default: str = "") -> str:
    return str(_settings().value(_key(serial, name), default))


def put(serial: str, name: str, value: str) -> bool:
    s = _settings()
    s.setValue(_key(serial, name), value)
    s.sync()
    return s.status() == QSettings.Status.NoError


def forget_all(name: str) -> None:
    """Remove one kind of choice (for example "audio") for every phone: each phone is back to the default of that choice. Nothing else of a phone is touched."""
    s = _settings()
    s.beginGroup("devices")
    for phone in s.childGroups():
        s.remove(f"{phone}/{name}")
    s.endGroup()
    s.sync()
