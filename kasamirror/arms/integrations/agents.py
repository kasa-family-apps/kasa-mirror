# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The one list of agent programs. Each entry says how to notice the program, which file holds its MCP servers and in which shape, and where it reads skills from.
`verified` is True only where the written entry was checked against the real program (07.12.2026: Claude Code, Codex 'mcp list', OpenCode 2.4.5 'mcp add' wrote the same
shape); for the others the shape follows the program's documentation and has not been tried on this computer.

`restart` says whether the program must be started again before a change takes effect. It is False only where it was seen to take effect by itself (OpenCode 2.4.5, 07.12.2026:
its running service started and stopped our server within a second of the file changing). Where that is not shown it stays True."""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path


class Env:
    """The person's folders (a test gives a throw-away home; then no program on this computer's PATH counts either)."""
    def __init__(self, home: Path | None = None):
        self.test = home is not None
        self.home = home or Path.home()
        self.appdata = self.home / "AppData" / "Roaming" if self.test else Path(os.environ.get("APPDATA", str(self.home / "AppData" / "Roaming")))
        self.local = self.home / "AppData" / "Local" if self.test else Path(os.environ.get("LOCALAPPDATA", str(self.home / "AppData" / "Local")))

    def variable(self, name: str, default: Path) -> Path:
        value = "" if self.test else os.environ.get(name, "")
        return Path(value) if value else default

    def on_path(self, program: str) -> bool:
        return not self.test and shutil.which(program) is not None


@dataclass(frozen=True)
class Agent:
    id: str
    title: str
    entry: str                       # the name our server gets there
    shape: str                       # "claude" | "codex" | "opencode" | "copilot" | "plain" | "vscode"
    config: object                   # Env -> Path
    traces: object                   # Env -> the paths that show the program is here
    program: str                     # its command, when it has one
    skill_folder: str                # the skills folder under the home that it reads ("" none)
    verified: bool = False
    restart: bool = True

    def installed(self, env: Env) -> bool:
        return any(p.exists() for p in self.traces(env)) or env.on_path(self.program)

    def skill(self, env: Env) -> Path | None:
        return env.home / Path(self.skill_folder) / "kasa-mirror" / "SKILL.md" if self.skill_folder else None


def _claude_file(e: Env) -> Path:
    folder = e.variable("CLAUDE_CONFIG_DIR", e.home)
    return folder / ".claude.json"


def _codex_home(e: Env) -> Path:
    return e.variable("CODEX_HOME", e.home / ".codex")


def _opencode_folder(e: Env) -> Path:
    return e.variable("XDG_CONFIG_HOME", e.home / ".config") / "opencode"


def _opencode_file(e: Env) -> Path:
    folder = _opencode_folder(e)
    jsonc = folder / "opencode.jsonc"
    return jsonc if jsonc.exists() and not (folder / "opencode.json").exists() else folder / "opencode.json"


AGENTS = (
    Agent("codex", "Codex", "kasa_mirror", "codex", lambda e: _codex_home(e) / "config.toml", lambda e: [_codex_home(e)], "codex", ".agents/skills", True),
    Agent("claude", "Claude Code", "kasa-mirror", "claude", _claude_file, lambda e: [_claude_file(e), e.home / ".claude"], "claude", ".claude/skills", True),
    Agent("opencode", "OpenCode", "kasa-mirror", "opencode", _opencode_file, lambda e: [_opencode_folder(e), e.appdata / "ai.opencode.desktop"], "opencode", ".agents/skills", True, restart=False),
    Agent("copilot", "GitHub Copilot CLI", "kasa-mirror", "copilot", lambda e: e.variable("COPILOT_HOME", e.home / ".copilot") / "mcp-config.json",
          lambda e: [e.variable("COPILOT_HOME", e.home / ".copilot")], "copilot", ".agents/skills"),
    Agent("gemini", "Gemini CLI", "kasa-mirror", "plain", lambda e: e.home / ".gemini" / "settings.json", lambda e: [e.home / ".gemini"], "gemini", ".agents/skills"),
    Agent("cursor", "Cursor", "kasa-mirror", "plain", lambda e: e.home / ".cursor" / "mcp.json", lambda e: [e.home / ".cursor"], "cursor", ".agents/skills"),
    Agent("vscode", "Visual Studio Code", "kasa-mirror", "vscode", lambda e: e.appdata / "Code" / "User" / "mcp.json", lambda e: [e.appdata / "Code" / "User"], "code", ".agents/skills"),
)


def get(agent_id: str) -> Agent:
    return next(a for a in AGENTS if a.id == agent_id)
