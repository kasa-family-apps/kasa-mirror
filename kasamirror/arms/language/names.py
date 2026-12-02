# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The names of the 15 languages, written in each of the 15 UI languages (names.json: UI language -> language -> name).
The language menu shows all of them in the current UI language (Turkish UI: "Japonca"; Japanese UI: "トルコ語")."""
from __future__ import annotations

import json
from pathlib import Path

from .catalog import BASE, CODES

_TABLE: dict[str, dict[str, str]] = json.loads((Path(__file__).resolve().parent / "names.json").read_text(encoding="utf-8"))


def table() -> dict[str, dict[str, str]]:
    return _TABLE


def name_of(code: str, ui: str) -> str:
    """The name of language `code` as written in UI language `ui`."""
    return _TABLE.get(ui, _TABLE[BASE]).get(code) or _TABLE[BASE][code]


def listing(ui: str) -> list[tuple[str, str]]:
    return [(code, name_of(code, ui)) for code in CODES]
