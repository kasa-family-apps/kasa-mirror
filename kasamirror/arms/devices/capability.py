# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Asks a connected device what it can do, instead of assuming. Returns plain facts for ports.Device."""
from __future__ import annotations

import re

from ...host import adb

MIN_API = 29            # Android 10: the server is built with D8 --min-api 29 (server/build.ps1); mirroring uses the compositor path where Android has no mirror virtual display
KINDS = {"tablet": "tablet", "tv": "tv", "watch": "watch", "automotive": "car"}       # adb trait -> kind code ("phone" when none matches)


_PANEL = re.compile(r'DisplayDeviceInfo\{"[^"]*": uniqueId="local:[^"]*", (\d+) x (\d+),[^\n]*?density \d+, ([\d.]+) x ([\d.]+) dpi')
# Everything the card and the window need, asked in ONE command (each command of its own cost a full round trip to the phone). The long one stands last.
_ASK = ("settings get global device_name", "getprop ro.product.model", "getprop ro.build.version.sdk", "getprop ro.build.characteristics", "wm size", "dumpsys display")
_END = "KM_PART"                      # ends each answer
_SCRIPT = "; ".join(f"{command}; echo; echo {_END}" for command in _ASK)
_TIMEOUT = 16


def _answers(serial: str) -> list[str]:
    """The answers that arrived complete, in the order of _ASK (fewer when the phone stopped answering)."""
    pieces = adb.shell_output([_SCRIPT], serial, _TIMEOUT).split(_END)
    return [piece.strip() for piece in pieces[:-1]]


def panels(report: str) -> tuple:
    """The phone's built-in screens as ((width px, height px, x dpi, y dpi), ...), from what Android itself reports about the panel
    (dumpsys display). Empty when it does not say; the window then falls back to a comfortable size instead of claiming a real one."""
    return tuple((int(w), int(h), float(x), float(y)) for w, h, x, y in _PANEL.findall(report))


def describe(serial: str) -> tuple[str, dict]:
    """(the name the user gave the phone, falling back to the model, "" when it does not say; the facts of probe())."""
    got = _answers(serial)
    given = dict(zip(_ASK, got))
    name = next((value for value in (given.get(_ASK[0], ""), given.get(_ASK[1], "")) if value and value != "null"), "")
    unknown = {"api_level": 0, "kind": "", "unsupported": "", "notice": ""}     # could not ask: let the real connection decide
    if len(got) < 5:
        return name, unknown
    sdk, traits, size = got[2], got[3].lower(), got[4]
    try:
        api = int(sdk or 0)
    except ValueError:
        return name, unknown
    if api == 0:                                                       # the device did not answer: no verdict
        return name, unknown
    kind = next((label for key, label in KINDS.items() if key in traits.replace(",", " ").split()), "phone")
    reason = ""
    if api and api < MIN_API:
        reason = "dev.too_old"
    elif not re.search(r"\d+x\d+", size):
        reason = "dev.no_screen"
    elif kind == "watch":
        reason = "dev.watch"
    # No "not verified" note for a supported version: a device the program can mirror needs no explanation on its card. Real problems (too old, no screen,
    # a watch) are still said: they are the `unsupported` reason above.
    return name, {"api_level": api, "kind": kind, "unsupported": reason, "notice": "", "panels": panels(given.get(_ASK[5], ""))}


def probe(serial: str) -> dict:
    """{'api_level', 'kind', 'unsupported', 'notice', 'panels'}: unsupported is an empty string when the device can be mirrored; unsupported and
    notice are translation keys (the api level is their {api} value)."""
    return describe(serial)[1]
