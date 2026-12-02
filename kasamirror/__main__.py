# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
from __future__ import annotations

import sys

from .brain import Brain, run_adb_setup


def main():
    if "--adb-setup" in sys.argv:                      # Setup's own step: no window, no brain
        sys.exit(run_adb_setup(sys.argv))
    sys.exit(Brain(sys.argv, single_instance="--new-instance" not in sys.argv).run())


if __name__ == "__main__":
    main()
