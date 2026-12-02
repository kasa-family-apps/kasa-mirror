# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The pairing text of Android wireless debugging, and the one-time secrets in it.

Android's own format (the one Android Studio shows, see "Pair with QR code" in the ADB Wi-Fi design notes of the Android source tree):

    WIFI:T:ADB;S:<service name>;P:<password>;;

`T:ADB` tells the phone's camera that this is an ADB pairing code, `S:` is the name the phone must give its pairing service on the local network (so the program can tell
WHICH phone scanned the code), `P:` is the shared secret of the pairing. Both are made fresh for every attempt from the operating system's random source, are used once,
and are never written to a file, a log or a command line (the password is handed to `adb pair` through its standard input). The characters are letters and digits only,
so none of the WPA3 escape rules (a backslash before \\ ; , : ") can ever be needed."""
from __future__ import annotations

import secrets
import string

_ALPHABET = string.ascii_letters + string.digits
SERVICE_PREFIX = "studio-"            # Android's own convention: the phone looks for this prefix; the part after it is random
SERVICE_RANDOM = 10
PASSWORD_LENGTH = 12


class Pairing:
    """One pairing attempt: a fresh service name and a fresh password."""
    __slots__ = ("service", "_password")

    def __init__(self):
        self.service = SERVICE_PREFIX + "".join(secrets.choice(_ALPHABET) for _ in range(SERVICE_RANDOM))
        self._password = "".join(secrets.choice(_ALPHABET) for _ in range(PASSWORD_LENGTH))

    def text(self) -> str:
        """The text inside the QR code."""
        return f"WIFI:T:ADB;S:{self.service};P:{self._password};;"

    def password(self) -> str:
        """For `adb pair` (standard input) only."""
        return self._password

    def forget(self):
        self._password = ""

    def __repr__(self) -> str:            # a secret never reaches a log by accident
        return f"Pairing(service={self.service!r}, password=<hidden>)"

    __str__ = __repr__


def valid_code(code: str) -> bool:
    """The six-digit pairing code the phone shows (digits only, exactly six)."""
    return len(code) == 6 and code.isascii() and code.isdigit()
