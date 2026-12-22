# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The wire format between an agent's client and the program: one JSON object per line, answered by one JSON object per line. Error codes are fixed English words."""
from __future__ import annotations

import hashlib
import json
import os

MAX_MESSAGE = 1 << 20
PROTOCOL = 2

# error codes (the same words in every language: a program reads them)
BAD_REQUEST, TOO_BIG, UNKNOWN, TIMEOUT, ERROR = "bad_request", "message_too_large", "unknown_command", "timeout", "error"
# what a command could not find or get, raised as KeyError(code): the code itself is the answer's error
MISSING = ("no_picture_yet", "no_picture", "no_such_phone", "unknown_or_expired_ref", "tree_unavailable", "no_answer_from_phone", "apps_unavailable", "no_such_app", "app_did_not_start", "no_such_row")
OUT_OF_SCOPE, PAUSED, REFUSED = "out_of_scope", "paused_by_human", "not_allowed"


# How an agent is to treat KASA Mirror. One text: the MCP server, every failed answer, the help file and the skill file say the same.
GUIDE = ("If the person asked you to do something through KASA Mirror, do it with KASA Mirror (these tools, or its --agent commands). If something cannot be done that way, or KASA Mirror cannot "
         "be reached, say so and ask before using adb, desktop control or any other way. When they did not ask for KASA Mirror, use whatever you judge best, adb included. "
         "Never try to get around a protection of Android (a protected screen, a lock, a permission prompt).")
ASK = "If the person asked for KASA Mirror, do not switch to adb, desktop control or another way without asking them first."
HINTS = {"no_picture_yet": "The phone's picture is not ready at this moment (mirroring is starting, or its quality has just changed). Wait a second and send the command again.",
         "protected_screen": "Android protects this screen. Do not try to read or capture it another way; tell the person.",
         "paused_by_human": "The person is using this phone or window now. Wait a few seconds and try again."}


def pipe_name() -> str:
    """The pipe of this Windows user (fixed, so a client finds it; only the Windows user who runs the program can open it)."""
    who = os.environ.get("USERNAME", "user") + os.environ.get("KASA_MIRROR_AGENT_PIPE_TAG", "")          # (the tag only lets a test use a pipe of its own)
    return "\\\\.\\pipe\\kasamirror-agent-" + hashlib.sha256(who.encode("utf-8")).hexdigest()[:12]


def encode(obj: dict) -> bytes:
    return (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")


def error(code: str, rid=None, **more) -> dict:
    out = {"ok": False, "error": code}
    extra = HINTS.get(code.split(":")[0])
    out["hint"] = f"{extra} {ASK}" if extra else ASK
    if rid is not None:
        out["id"] = rid
    out.update(more)
    return out
