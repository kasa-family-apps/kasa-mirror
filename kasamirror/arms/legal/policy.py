# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The privacy policy texts shipped with the application (Markdown files in assets/privacy, so they can be read offline).
English is the primary version; another language is shown only when its own file exists, otherwise English."""
from __future__ import annotations

from ...host.resources import asset

PRIMARY = "en"


def available() -> list[str]:
    """Language codes that have their own policy file."""
    folder = asset("privacy")
    return sorted(p.name.split(".")[1] for p in folder.glob("privacy.*.md")) if folder.is_dir() else []


def load(code: str) -> tuple[str, str]:
    """(Markdown text, the language code it is really written in): the language asked for, else English."""
    for wanted in (code, PRIMARY):
        path = asset("privacy") / f"privacy.{wanted}.md"
        if path.is_file():
            return path.read_text(encoding="utf-8"), wanted
    return "", PRIMARY
