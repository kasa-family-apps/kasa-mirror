# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Launcher of the MANYETIK-EFEKT-01 visual prototype (see tools/magnetfx/preview.py). Not part of the application."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from magnetfx.preview import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
