# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The words that make KASA Mirror findable: the local help file, the skill file, and the command both name. The rule of conduct in them is the one in host.agent_wire."""
from __future__ import annotations

import sys
from pathlib import Path

from ...host import agent_wire as wire, package

EXAMPLES = (
    'KASA Mirror.exe --agent commands',
    'KASA Mirror.exe --agent phone.devices',
    'KASA Mirror.exe --agent phone.open {"serial": "SERIAL"}',
    'KASA Mirror.exe --agent phone.apps {"serial": "SERIAL", "query": "notes"}',
    'KASA Mirror.exe --agent phone.open_app {"serial": "SERIAL", "package": "PACKAGE"}',
    'KASA Mirror.exe --agent phone.tree {"serial": "SERIAL"}',
    'KASA Mirror.exe --agent phone.tap {"serial": "SERIAL", "x": 0.5, "y": 0.5}',
    'KASA Mirror.exe --agent phone.text {"serial": "SERIAL", "text": "hello"}',
    'KASA Mirror.exe --agent agent.done',
)


def mcp_command() -> list[str]:
    """How another program starts this installation's MCP server."""
    if package.packaged():                         # a Store copy cannot be started by its path (it changes with every version): its command alias is used
        import os
        return [str(Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WindowsApps" / "kasamirror.exe"), "--agent-mcp"]
    if getattr(sys, "frozen", False):
        return [sys.executable, "--agent-mcp"]
    return [sys.executable, "-m", "kasamirror", "--agent-mcp"]


def _body(command: list[str]) -> str:
    program = command[0]
    examples = "\n".join(f"    {e.replace('KASA Mirror.exe', 'kasamirror')}" for e in EXAMPLES)
    return f"""KASA Mirror shows and controls Android phones on this Windows computer. An agent can use all of it, without taking the person's mouse, keyboard or focus.

## How to treat it
{wire.GUIDE}

## Ways in
1. MCP server (best): command `{program}`, arguments `{' '.join(command[1:])}`.
2. Console commands: `kasamirror --agent <command> [json]` (one JSON answer per command). If `kasamirror` is not found, use `"{program}" --agent ...`.

A closed program is started by the first command. While you work, a glowing border shows the person which windows you use; call `agent_done` when you have finished.

## Examples (console)
{examples}

In PowerShell write the JSON in single quotes. Positions are 0..1 of the phone's screen. `phone.tree` gives the controls with the x/y `phone.tap` takes; where it is not
available, look with `phone.view`. Screenshots the person asks for: `phone.region` (saved where they set it, never delete them unasked).
"""


def help_text(command: list[str]) -> str:
    return "# KASA Mirror — for AI agents\n\n" + _body(command)


def skill_text(command: list[str]) -> str:
    return ("---\nname: kasa-mirror\ndescription: Use when the person asks to do something on an Android phone through KASA Mirror, in any language. "
            "Tells how to reach KASA Mirror's own tools instead of switching to adb or desktop control.\n---\n\n# KASA Mirror\n\n" + _body(command))
