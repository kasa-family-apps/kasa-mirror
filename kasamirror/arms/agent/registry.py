# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The one list of commands an agent can give (the single source for the console client and the MCP server too). A command has a fixed English id, its kind (what it touches; the
kinds in READS change nothing, which the MCP server tells the agent), a one-line summary, the arguments it takes and the function that does it. The functions live in the suckers
and register themselves here."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

READS = ("read", "phone_view")                       # the kinds that change nothing


@dataclass(frozen=True)
class Command:
    name: str
    kind: str
    summary: str
    run: Callable[[Any, dict], dict]
    args: dict = field(default_factory=dict)           # argument name -> "string" | "integer" | "number" | "boolean" (a trailing ? means optional)
    gui: bool = True                                   # True: runs on the program's main thread; False: runs on the connection's own thread (long or blocking commands)


COMMANDS: dict[str, Command] = {}


def command(name: str, kind: str, summary: str, args: dict | None = None, gui: bool = True):
    def deco(fn):
        COMMANDS[name] = Command(name, kind, summary, fn, args or {}, gui)
        return fn
    return deco


def describe() -> list[dict]:
    """What a client may learn about the commands: id, whether it only reads, summary, arguments."""
    return [{"name": c.name, "reads": c.kind in READS, "summary": c.summary, "args": c.args} for c in sorted(COMMANDS.values(), key=lambda c: c.name)]
