# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""An MCP server (standard input/output, JSON-RPC lines, no library) over the agent door. Its tools are the program's commands (the same list the program serves, so they are there
also while the program is closed). A tool call starts a closed program and connects again by itself after the connection was lost. Whatever
goes wrong with one request is answered as an error: the server itself stays."""
from __future__ import annotations

import base64
import json
from pathlib import Path

from .agent_client import Client, not_reachable, streams
from .host import agent_wire as wire

JSON_TYPE = {"string": "string", "integer": "integer", "number": "number", "boolean": "boolean"}


def _schema(args: dict) -> dict:
    props, required = {}, []
    for name, kind in args.items():
        optional = kind.endswith("?")
        props[name] = {"type": JSON_TYPE[kind.rstrip("?")]}
        if not optional:
            required.append(name)
    return {"type": "object", "properties": props, "required": required}


GUIDED = ("app.start", "phone.devices", "phone.open")        # where an agent begins: the rule is there too (not every client shows the server's instructions)


def _tools(commands: list) -> list:
    return [{"name": c["name"].replace(".", "_"), "description": c["summary"] + (" " + wire.GUIDE if c["name"] in GUIDED else ""), "inputSchema": _schema(c["args"]), "annotations": {"readOnlyHint": c["reads"]}} for c in commands]


INSTRUCTIONS = (wire.GUIDE + " While you work, KASA Mirror shows the person a glowing border around the windows you use. It stays until you say you have finished: "
                "after your last command, call agent_done. Pictures from phone_view, phone_screenshot and window_picture are only for you to look at and are not kept; "
                "when the person asks for a screenshot use phone_region, and for a recording the program's own record button: those are saved as the person set it up and you do not delete them unasked.")
IMAGE_LIMIT = 1_500_000          # a picture file bigger than this is only named (a full-size screenshot): the fast `phone_view` and `window_picture` are the ones to look at
MIME = {".png": "image/png", ".jpg": "image/jpeg"}


def _content(res: dict) -> list:
    """The text of the answer and the picture it brought: an inspection picture comes in the answer itself, a screenshot the person asked for is a file."""
    picture = res.pop("image", None)
    out = [{"type": "text", "text": json.dumps(res, ensure_ascii=False)[:20000]}]
    if picture:
        out.append({"type": "image", "data": picture["data"], "mimeType": picture["mime"]})
    path = res.get("path")
    if isinstance(path, str) and Path(path).suffix.lower() in MIME:
        try:
            data = Path(path).read_bytes()
        except OSError:
            data = b""
        if 0 < len(data) <= IMAGE_LIMIT:
            out.append({"type": "image", "data": base64.b64encode(data).decode("ascii"), "mimeType": MIME[Path(path).suffix.lower()]})
    return out


def _answer(c: Client, tools: list, names: dict, method: str, params: dict):
    """The result of one request, or None when the method is not one of ours."""
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2024-11-05"), "capabilities": {"tools": {}}, "serverInfo": {"name": "kasa-mirror", "version": "2"}, "instructions": INSTRUCTIONS}
    if method == "tools/list":
        return {"tools": tools}
    if method == "tools/call":
        tool = str(params.get("name", ""))
        try:
            res = c.call(names.get(tool, tool), params.get("arguments") or {})
        except ConnectionError as e:
            res = not_reachable(str(e))
        return {"content": _content(res), "isError": not res.get("ok")}
    if method == "ping":
        return {}
    return None


def serve(commands: list) -> int:
    """`commands`: the program's command descriptions, handed over by the caller (the brain knows the arm)."""
    fin, out = streams()
    c = Client(session=True)
    tools = _tools(commands)
    names = {t["name"]: t["name"].replace("_", ".", 1) for t in tools}
    for line in fin:
        try:
            m = json.loads(line)
            method, i = m.get("method"), m.get("id")
        except (ValueError, AttributeError):
            continue
        if i is None:                                       # a notification: nothing to answer
            continue
        msg = {"jsonrpc": "2.0", "id": i}
        try:
            result = _answer(c, tools, names, method, m.get("params") or {})
            if result is None:
                msg["error"] = {"code": -32601, "message": "method not found"}
            else:
                msg["result"] = result
        except Exception as e:                              # noqa: BLE001
            c.close()
            msg["error"] = {"code": -32603, "message": f"{type(e).__name__}: {e}"}
        out.write(json.dumps(msg, ensure_ascii=False) + "\n")
        out.flush()
    return 0
