# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Which of the 15 languages matches the language Windows shows its own screens in."""
from __future__ import annotations

import sys

from .catalog import BASE, CODES


def match(tag: str) -> str | None:
    """Map a language tag ("tr-TR", "pt-PT", "zh-Hant-TW", "in") to one of the 15 codes, or None when unsupported.
    Portuguese of any region uses the one Portuguese we have (Brazilian); Traditional Chinese is not Simplified."""
    parts = tag.replace("_", "-").lower().split("-")
    base, rest = parts[0], parts[1:]
    if base == "in":
        base = "id"
    if base == "zh":
        if "hant" in rest or any(r in ("tw", "hk", "mo") for r in rest):
            return None
        return "zh-Hans"
    if base == "pt":
        return "pt-BR"
    return base if base in CODES else None


def windows_languages() -> list[str]:
    """The user's preferred display languages from Windows, best first (empty when they cannot be read)."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        count, size = ctypes.c_ulong(0), ctypes.c_ulong(0)
        flags = 0x8                                   # MUI_LANGUAGE_NAME
        fn = ctypes.windll.kernel32.GetUserPreferredUILanguages
        if not fn(flags, ctypes.byref(count), None, ctypes.byref(size)) or not size.value:
            return []
        buf = ctypes.create_unicode_buffer(size.value)
        if not fn(flags, ctypes.byref(count), buf, ctypes.byref(size)):
            return []
        return [s for s in "".join(buf).split("\0") if s]
    except Exception:
        return []


def detect(preferred: list[str] | None = None) -> str:
    """The first Windows display language we support, else English."""
    for tag in (windows_languages() if preferred is None else preferred):
        code = match(tag)
        if code:
            return code
    return BASE
