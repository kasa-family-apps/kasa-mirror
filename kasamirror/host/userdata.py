# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where KASA Mirror keeps its own per-user data: settings, the downloaded adb, caches. A Setup copy uses %LOCALAPPDATA%\\KASA Mirror (its uninstaller deletes the app's own
files there); a Microsoft Store copy uses its own package data area, apart from it, which Windows removes with the app. Nothing is moved from one to the other."""
from __future__ import annotations

import os
from pathlib import Path

from . import package


def data_dir(env=None) -> Path:
    env = os.environ if env is None else env
    base = Path(env.get("LOCALAPPDATA", str(Path.home())))
    family = package.family_name()
    return base / "Packages" / family / "LocalState" if family else base / "KASA Mirror"


def settings_file() -> Path:
    return data_dir() / "settings.ini"
