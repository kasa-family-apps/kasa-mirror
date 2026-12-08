# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The program itself: start, close, restart. The client starts a closed program before any command, so `app.start` only has to answer; `app.restart` closes here and the client
starts the program again once this process has ended."""
from __future__ import annotations

import os

from . import guards, pictures
from .registry import command


@command("app.start", "ui", "Start KASA Mirror when it is closed (any other command does that too).")
def start(call, a):
    return {"running": True, "pid": os.getpid()}


@command("app.close", "ui", "Close KASA Mirror, as closing its main window does (a question it may ask is yours to answer).")
def close(call, a):
    guards.deferred(call.host.main_window().close)
    return {"closing": True, "pid": os.getpid()}


@command("app.restart", "ui", "Close KASA Mirror and start it again.")
def restart(call, a):
    return close(call, a)


@command("agent.done", "read", "Say that your work in KASA Mirror is finished: the glowing border that shows the person which windows you use goes out. Call it once, after your last command.")
def done(call, a):
    call.s.glow.done(call.owner)
    pictures.forget(call.who)
    return {"done": True}
