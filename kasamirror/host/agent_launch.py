# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Start the program for an agent whose command found it closed. The program lives on by itself: it takes none of the client's
standard handles and is not ended with the client."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

DETACHED, NEW_GROUP, BREAKAWAY = 0x00000008, 0x00000200, 0x01000000


def command() -> list[str]:
    exe = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "kasamirror"]
    return exe + ["--agent-start"]


def start() -> bool:
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")          # the packaged program starts as one of its own, not as a child of this one
    root = str(Path(__file__).resolve().parents[2])
    for flags in (DETACHED | NEW_GROUP | BREAKAWAY, DETACHED | NEW_GROUP):            # (a job that forbids leaving it refuses the first)
        try:
            subprocess.Popen(command(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=flags, env=env,
                             cwd=None if getattr(sys, "frozen", False) else root)
            return True
        except OSError:
            continue
    return False
