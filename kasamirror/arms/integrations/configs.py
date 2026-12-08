# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Reading and changing an agent program's file of MCP servers. Everything else in the file stays as it was; a file that cannot be read for certain (broken, or JSON with
comments) is not touched. Files are replaced in one step, so a half-written one never stays."""
from __future__ import annotations

import json
import os
import re
import tomllib
from pathlib import Path


class Unreadable(Exception):
    pass


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".kasa-new")
    temp.write_text(text, encoding="utf-8", newline="")
    os.replace(temp, path)


def _read(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8-sig")
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeDecodeError) as e:
        raise Unreadable(str(path)) from e


def _json(path: Path) -> dict:
    text = _read(path)
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except ValueError as e:
        raise Unreadable(str(path)) from e
    if not isinstance(data, dict):
        raise Unreadable(str(path))
    return data


def _toml(path: Path) -> dict:
    try:
        return tomllib.loads(_read(path))
    except tomllib.TOMLDecodeError as e:
        raise Unreadable(str(path)) from e


def _holder(shape: str, data: dict, make: bool = False) -> dict:
    """The mapping name -> server inside the file's data."""
    if shape == "vscode":
        keys = ["servers"]
    elif shape == "opencode":
        mcp = data.get("mcp")
        flat = isinstance(mcp, dict) and any(isinstance(v, dict) and "type" in v for k, v in mcp.items() if k != "servers")      # the older shape: servers directly under "mcp"
        keys = ["mcp"] if flat else ["mcp", "servers"]
    else:
        keys = ["mcpServers"]
    for key in keys:
        if key not in data:
            if not make:
                return {}
            data[key] = {}
        data = data[key]
        if not isinstance(data, dict):
            raise Unreadable(key)
    return data


def _command_of(server) -> list[str]:
    if not isinstance(server, dict):
        return []
    cmd = server.get("command")
    if isinstance(cmd, list):
        return [str(x) for x in cmd]
    return [str(cmd)] + [str(x) for x in server.get("args") or []] if cmd else []


def servers(agent, path: Path) -> dict[str, list[str]]:
    """name -> command line of every server the file lists."""
    if agent.shape == "codex":
        table = _toml(path).get("mcp_servers", {})
    else:
        table = _holder(agent.shape, _json(path))
    return {name: _command_of(server) for name, server in table.items()}


PROGRAMS = ("kasa mirror.exe", "kasamirror.exe", "kasamirror.cmd", "kasamirror")


def same_program(cmd: list[str], ours: list[str]) -> bool:
    """The entry starts KASA Mirror's MCP server: this installation's command, or KASA Mirror's own program or command by any other way to it."""
    def norm(x: str) -> str:
        return os.path.normcase(os.path.normpath(x)) if os.sep in x or "/" in x else x.lower()
    if not cmd:
        return False
    if norm(cmd[0]) == norm(ours[0]) and cmd[1:] == ours[1:]:
        return True
    return cmd[1:] == ["--agent-mcp"] and cmd[0].replace("/", "\\").rsplit("\\", 1)[-1].lower() in PROGRAMS


def _entry(shape: str, command: list[str]) -> dict:
    exe, args = command[0], command[1:]
    if shape == "opencode":
        return {"type": "local", "command": command}
    if shape == "claude":
        return {"type": "stdio", "command": exe, "args": args, "env": {}}
    if shape == "copilot":
        return {"type": "local", "command": exe, "args": args, "tools": ["*"]}          # "tools" is the list of the server's tools to offer; it approves nothing
    if shape == "vscode":
        return {"type": "stdio", "command": exe, "args": args}
    return {"command": exe, "args": args}


def _dump(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def add(agent, path: Path, name: str, command: list[str]) -> None:
    if agent.shape == "codex":
        text = _read(path)
        _toml(path)
        if text and not text.endswith("\n"):
            text += "\n"
        block = f"\n[mcp_servers.{name}]\ncommand = {json.dumps(command[0])}\nargs = {json.dumps(command[1:])}\n"          # (a JSON string is a valid TOML string)
        new = text + block
        tomllib.loads(new)
        write(path, new)
        return
    data = _json(path)
    _holder(agent.shape, data, make=True)[name] = _entry(agent.shape, command)
    write(path, _dump(data))


def remove(agent, path: Path, name: str) -> None:
    if agent.shape == "codex":
        text = _read(path)
        head = re.compile(r"""^\s*\[mcp_servers\.(["']?)%s\1(\.[^\]]*)?\]\s*(#.*)?$""" % re.escape(name))
        out, inside = [], False
        for line in text.splitlines(keepends=True):
            if line.lstrip().startswith("["):
                inside = bool(head.match(line.rstrip("\r\n")))
                if inside and out and not out[-1].strip():
                    out.pop()
            if not inside:
                out.append(line)
        new = "".join(out)
        tomllib.loads(new)
        write(path, new)
        return
    data = _json(path)
    table = _holder(agent.shape, data)
    if name in table:
        del table[name]
        write(path, _dump(data))
