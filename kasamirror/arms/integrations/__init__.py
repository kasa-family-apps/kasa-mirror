# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Integrations arm: making KASA Mirror known to the agent programs on this computer. Its control centre is IntegrationsArm; the files are its suckers, each with one job:

  agents    the one list of agent programs (how to notice one, where it keeps its servers, how it writes one). A new agent is one entry there
  configs   reading and changing those files without touching anything else in them
  guide     the words: the local help file and the skill file

An agent program's settings are changed only when the person presses Connect or Disconnect. Disconnect takes out KASA Mirror's own server entries, however they were added, and
nothing else; the uninstaller takes out only what this arm added itself.
This is not permission management: it grants and limits nothing, it only tells an agent program where KASA Mirror is."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ...host import userdata
from . import agents, configs, guide

NOT_FOUND, OFF, ON, OTHER, UNREADABLE = "not_found", "off", "on", "other", "unreadable"


class IntegrationsArm:
    def __init__(self, home: Path | None = None, command: list[str] | None = None):
        self._home = home
        self._command = command

    def command(self) -> list[str]:
        return self._command or guide.mcp_command()

    def _folder(self) -> Path:
        return userdata.data_dir() / "agent-help"

    def _record(self) -> dict:
        try:
            return json.loads((self._folder() / "agent-links.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _keep(self, record: dict) -> None:
        configs.write(self._folder() / "agent-links.json", json.dumps(record, indent=2, ensure_ascii=False))

    def write_help(self) -> None:
        """The help file an agent that looks around finds (written at every start: it names this installation's own command)."""
        try:
            configs.write(self._folder() / "KASA-MIRROR.md", guide.help_text(self.command()))
        except OSError:
            pass

    # ---- the list ---------------------------------------------------------------------------------------------
    def status(self, agent: agents.Agent) -> str:
        env = agents.Env(self._home)
        if not agent.installed(env):
            return NOT_FOUND
        try:
            entries = configs.servers(agent, agent.config(env))
        except configs.Unreadable:
            return UNREADABLE
        if any(configs.same_program(cmd, self.command()) for cmd in entries.values()):
            return ON
        return OTHER if agent.entry in entries else OFF

    def list(self) -> list[dict]:
        env = agents.Env(self._home)
        return [{"id": a.id, "name": a.title, "state": self.status(a), "verified": a.verified, "restart": a.restart} for a in agents.AGENTS]

    # ---- connect and remove -----------------------------------------------------------------------------------
    def connect(self, agent_id: str) -> str:
        agent = agents.get(agent_id)
        env = agents.Env(self._home)
        state = self.status(agent)
        if state in (ON, OTHER, UNREADABLE, NOT_FOUND):
            return state
        path = agent.config(env)
        configs.add(agent, path, agent.entry, self.command())
        done = {"name": agent.entry, "file": str(path)}
        record = self._record()
        skill = agent.skill(env)
        if skill is not None:                                     # several programs read the same skill folder: each of them notes the one file, the last to go takes it
            shared = next((r for r in record.values() if r.get("skill") == str(skill)), None)
            if not skill.exists():
                text = guide.skill_text(self.command())
                configs.write(skill, text)
                done["skill"], done["skill_hash"] = str(skill), hashlib.sha256(text.encode("utf-8")).hexdigest()
            elif shared is not None:
                done["skill"], done["skill_hash"] = str(skill), shared["skill_hash"]
        record[agent.id] = done
        self._keep(record)
        return self.status(agent)

    def disconnect(self, agent_id: str, only: str | None = None) -> str:
        """Take KASA Mirror's server out of that program's file (`only`: just the entry of that name). Everything else in the file stays."""
        agent = agents.get(agent_id)
        env = agents.Env(self._home)
        record = self._record()
        done = record.get(agent.id, {})
        path = agent.config(env) if only is None else Path(done["file"])
        try:
            names = [n for n, cmd in configs.servers(agent, path).items() if configs.same_program(cmd, self.command()) and only in (None, n)]
            for name in names:
                configs.remove(agent, path, name)
            if names and any(n in configs.servers(agent, path) for n in names):
                raise OSError("the entry is written in a way that cannot be taken out alone")
        except configs.Unreadable:
            return UNREADABLE
        record.pop(agent.id, None)
        self._keep(record)
        self._drop_skill(agent, env, done)
        return self.status(agent)

    def _drop_skill(self, agent: agents.Agent, env: agents.Env, done: dict) -> None:
        """The skill file this arm wrote goes with the last connected program that reads it; one the person changed stays."""
        skill = agent.skill(env)
        if skill is None or not skill.is_file() or any(a.skill(env) == skill and self.status(a) == ON for a in agents.AGENTS):
            return
        try:
            text = skill.read_text(encoding="utf-8")
            if text.replace("\r\n", "\n") == guide.skill_text(self.command()) or hashlib.sha256(text.encode("utf-8")).hexdigest() == done.get("skill_hash"):
                skill.unlink()
                skill.parent.rmdir()                           # only when empty
        except OSError:
            pass

    def disconnect_all(self) -> None:
        """The program is being removed: what it added to agent programs goes with it (entries somebody else made stay)."""
        for agent_id, done in list(self._record().items()):
            try:
                self.disconnect(agent_id, only=done["name"])
            except (OSError, KeyError, configs.Unreadable):
                pass


def help_text() -> str:
    return guide.help_text(guide.mcp_command())


__all__ = ["IntegrationsArm", "help_text", "NOT_FOUND", "OFF", "ON", "ON_BY_HAND", "OTHER", "UNREADABLE"]
