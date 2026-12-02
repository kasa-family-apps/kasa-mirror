# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Locations of files shipped inside the package."""
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def asset(name: str) -> Path:
    return ASSETS / name
