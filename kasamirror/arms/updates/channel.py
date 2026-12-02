# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where this copy of the program came from: the Microsoft Store (a packaged app, which the Store itself updates) or the Setup from GitHub Releases."""
from __future__ import annotations

from ...host import package


def install_channel() -> str:
    """"store" when the program runs as a packaged (Store) app, otherwise "github"."""
    return "store" if package.packaged() else "github"
