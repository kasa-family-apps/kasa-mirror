# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The translation catalogues: one JSON file per language in locales/, keyed by translation key. English is the base
source and the fallback: a key a language lacks is shown in English (and reported by `missing`), never as a bare key
unless even English lacks it."""
from __future__ import annotations

import json
from pathlib import Path

from . import bidi

LOCALES = Path(__file__).resolve().parent / "locales"
BASE = "en"

# The 15 supported languages, in the order the language menu lists them.
CODES = ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id")
RTL = frozenset({"ar"})

_cache: dict[str, dict[str, str]] = {}


def load(code: str) -> dict[str, str]:
    if code not in _cache:
        path = LOCALES / f"{code}.json"
        _cache[code] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return _cache[code]


def lookup(code: str, key: str) -> str | None:
    """The text of `key` in `code`, else in English, else None."""
    return load(code).get(key) or load(BASE).get(key)


def translate(code: str, key: str, **values) -> str:
    text = lookup(code, key)
    if text is None:
        return key
    if code in RTL:                                  # mixed-direction safety: Latin/number pieces keep their own direction
        text = bidi.isolate_static(text)
        values = {k: bidi.isolate_value(v) for k, v in values.items()}
    if values:
        try:
            return text.format(**values)
        except (KeyError, IndexError, ValueError):
            return text
    return text


def missing(code: str) -> list[str]:
    """Keys English has and `code` does not (these show in English). Empty for English itself."""
    own = load(code)
    return [k for k in load(BASE) if not own.get(k)]
