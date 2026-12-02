# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Brain: the application's control centre (see brain.py). Single-instance protection is its only helper."""
from .brain import Brain, run_adb_setup

__all__ = ["Brain", "run_adb_setup"]
