# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The console client of the agent door:  `KASA Mirror.exe --agent <command> [json arguments]`  (or `python -m kasamirror --agent ...`).

  --agent commands             the list of commands
  --agent <command> [json]     run one command
  --agent-mcp                  an MCP server (standard input/output) over the same commands

Nothing is asked: a command works while the program runs, and a closed program is started first. The answer is one JSON line on standard output; the exit code is 0 for success,
1 for a refused or failed command, 2 when the program cannot be reached."""
from __future__ import annotations

import ctypes
import json
import os
import re
import sys
import time
from ctypes import wintypes

from .host import agent_launch, agent_wire as wire

START_WAIT = 30.0                # a closed program is given this long to open its door


def streams():
    """Standard input and output as UTF-8, whatever the computer's own code page is (also for a program built without a console window)."""
    if sys.stdout is not None and sys.stdin is not None:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        return sys.stdin, sys.stdout
    import msvcrt
    k32 = ctypes.windll.kernel32
    k32.AttachConsole(-1)
    fin = os.fdopen(msvcrt.open_osfhandle(k32.GetStdHandle(-10), os.O_RDONLY), "r", encoding="utf-8", errors="replace")
    fout = os.fdopen(msvcrt.open_osfhandle(k32.GetStdHandle(-11), os.O_WRONLY), "w", encoding="utf-8", errors="replace", newline="\n")
    return fin, fout


def _wait_for_exit(pid: int, seconds: float) -> bool:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k32.OpenProcess(0x00100000, False, pid)                  # SYNCHRONIZE: only to wait for its end
    if not h:
        return True
    try:
        return k32.WaitForSingleObject(h, int(seconds * 1000)) == 0
    finally:
        k32.CloseHandle(h)


class Client:
    def __init__(self, session: bool = False):
        self._pipe, self._n = None, 0
        self._session = session                  # one lasting connection for a whole piece of work (the MCP server): its end is the end of the work

    def _connect(self) -> bool:
        for _ in range(4):
            try:
                self._pipe = open(wire.pipe_name(), "r+b", buffering=0)
                return True
            except OSError:
                time.sleep(0.05)
        return False

    def _open(self):
        if self._connect():
            return
        if agent_launch.start():
            end = time.monotonic() + START_WAIT
            while time.monotonic() < end:
                time.sleep(0.2)
                if self._connect():
                    return
        raise ConnectionError("not_reachable")

    def close(self):
        if self._pipe is not None:
            try:
                self._pipe.close()
            except OSError:
                pass
            self._pipe = None

    def call(self, cmd: str, args: dict | None = None, timeout: float = 20) -> dict:
        if cmd == "agent.done" and self._pipe is None and not self._connect():
            return {"ok": True, "done": True}                      # nothing runs, so nothing is lit: a closed program is not started to hear this
        res = self._send(cmd, args, timeout)
        if cmd == "app.restart" and res.get("ok"):                 # the program closes; start it again once that process has ended
            self.close()
            if not _wait_for_exit(int(res["pid"]), START_WAIT):
                return wire.error("still_running", detail="KASA Mirror has not closed yet; it may be asking a question (agent.windows).")
            return self._send("app.start", None, timeout)
        return res

    def _send(self, cmd: str, args: dict | None, timeout: float) -> dict:
        self._n += 1
        data = wire.encode({"id": self._n, "cmd": cmd, "args": args or {}, "timeout": timeout, "session": self._session, "who": os.getppid()})
        for again in (True, False):
            if self._pipe is None:
                self._open()
            try:
                self._pipe.write(data)
            except (OSError, ValueError):                            # an old connection (the program was closed and opened): nothing was delivered, so send it on a new one
                self.close()
                if again:
                    continue
                return wire.error("connection_closed")
            break
        buf = bytearray()
        try:
            while b"\n" not in buf:
                chunk = self._pipe.read(65536)
                if not chunk:
                    raise OSError("closed")
                buf += chunk
            return json.loads(bytes(buf).decode("utf-8"))
        except (OSError, ValueError):                                # the program ended the connection while answering (stopped, turned off, closed); the next call connects anew
            self.close()
            return wire.error("connection_closed")


def json_argument(given: str, line: str) -> dict:
    """The JSON of a command. PowerShell hands a program's quotes over unprotected and Windows then takes them away ({serial: x}); the command line as it was written still has them."""
    try:
        return json.loads(given)
    except ValueError:
        tail = re.search(r'--agent"?\s+"?[\w.]+"?\s+(.+?)\s*$', line, re.S)
        if tail is None:
            raise
        text = tail.group(1)
        if text.startswith('"') and text.endswith('"'):            # an argument with a space in it was put in quotes as a whole
            text = text[1:-1]
        return json.loads(text)


def command_line() -> str:
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCommandLineW.restype = ctypes.c_wchar_p
    return k32.GetCommandLineW()


def not_reachable(reason: str) -> dict:
    return {"ok": False, "error": reason, "hint": "KASA Mirror could not be reached or started. " + wire.ASK}


def cli(argv: list[str]) -> int:
    _fin, out = streams()
    args = argv[argv.index("--agent") + 1:]
    code = 1
    if not args:
        res = {"ok": False, "error": wire.BAD_REQUEST, "usage": "--agent commands | <command> [json]"}
    else:
        c = Client()
        try:
            res = c.call("agent.hello") if args[0] == "commands" else c.call(args[0], json_argument(args[1], command_line()) if len(args) > 1 else {})
            code = 0 if res.get("ok") else 1
        except ConnectionError as e:
            res, code = not_reachable(str(e)), 2
        except ValueError:
            res = wire.error(wire.BAD_REQUEST)
    out.write(json.dumps(res, ensure_ascii=False) + "\n")
    out.flush()
    return code
