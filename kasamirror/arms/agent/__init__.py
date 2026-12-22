# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Agent arm (AJAN-KONTROL-01): lets an AI agent (Claude Code, Codex, any program that speaks the simple line protocol or MCP) use the whole program and the phones it shows,
like a person would, without taking the person's mouse, keyboard or desktop. Its control centre is AgentArm; the files are its suckers, each with one job:

  wire        the line format, error codes and the pipe's name
  registry    the one list of commands (id, kind, summary, arguments): the console client and the MCP server read it too
  pipe        the local door (a Windows named pipe only the user can open, never from another computer)
  guards      the person's own mouse, keyboard and focus are left alone
  context     what every command shares (windows, phones, short names)
  uitree      the windows, controls, menus and their actions
  pictures    a window's picture, files of pictures
  phone       the phones: find, open, close, view, screenshot, touch, keys, text
  phoneapps   the phone's apps: list and start
  phonetree   the controls of a phone's screen as words
  files       folders of this computer, as the file window reaches them
  glow        the neon border around the windows an agent uses, for as long as it works

  app         start, close and restart the program

The arm imports no other arm: what is open comes through `ports.AgentHost`. An agent can do what a person can do in the program, and nothing more (there is no shell). The door is
open whenever the program runs: there is no switch, pairing or right to pick."""
from __future__ import annotations

import json
import time

from PySide6.QtCore import QObject, QTimer

from ...ports import AgentHost
from . import app, files, guards, phone, phoneapps, phonetree, pictures, uitree         # noqa: F401  (the command modules register themselves)
from ...host import agent_wire as wire
from .context import Call, Shared
from .glow import Glow
from .pipe import Pipe
from .registry import COMMANDS, command, describe


class AgentArm(QObject):
    def __init__(self, host: AgentHost):
        super().__init__()
        self.host = host
        self.shared = Shared(host, pictures.out_dir())
        self.shared.glow = Glow()
        self._pipe: Pipe | None = None
        self._watch = guards.HumanWatch(host.serial_of)
        guards.install()
        self._sweep = QTimer(self)                             # inspection pictures that are files never outlive their time
        self._sweep.setInterval(pictures.SWEEP_SECONDS * 1000)
        self._sweep.timeout.connect(pictures.expire)

    def start(self) -> bool:
        """The program runs: the door opens. False when another copy of the program already holds it."""
        if self._pipe is not None:
            return True
        pipe = Pipe(wire.pipe_name(), self._line, self._gone)
        if not pipe.start():
            return False
        self._pipe = pipe
        pictures.clean()                                       # what an earlier run left (only the one program that holds the door does this)
        self._sweep.start()
        self._watch.start()
        return True

    def shutdown(self) -> None:
        """The program ends: connections cut, nothing listens, fingers lifted, borders gone."""
        if self._pipe is not None:
            self._pipe.close()
            self._pipe = None
            self._watch.stop()
            self.shared.stopped_epoch += 1
            phone.lift_all(self.shared, self.host)
            self.shared.glow.clear()
            self._sweep.stop()
            pictures.clean()

    def _gone(self, conn) -> None:
        """A connection ended (on its own thread): an agent that had a lasting one has finished."""
        pictures.forget(conn)
        self.shared.bridge.post(lambda: self.shared.glow.done(conn))

    # --- the neon border of one command (main thread) --------------------------------------------
    def _light(self, call: Call, args: dict) -> None:
        self.shared.glow.alive(call.owner)
        serial = args.get("serial")
        if serial is not None:                                             # every phone command, input included: the window that shows that phone
            call.touch(self.host.phone_surface(str(serial)))

    def _lit(self, call: Call, name: str) -> None:
        if name not in ("agent.done", "app.close", "app.restart") and not self.shared.glow.lit(call.owner):
            call.touch(self.host.main_window())                            # at work, but in no window yet

    # --- one request line ------------------------------------------------------------------------
    def _line(self, line: bytes, conn) -> dict:
        t0 = time.monotonic()
        if line.startswith(b"\0TOO_BIG"):
            return wire.error(wire.TOO_BIG)
        try:
            req = json.loads(line.decode("utf-8"))
            assert isinstance(req, dict)
        except Exception:                                                  # noqa: BLE001
            return wire.error(wire.BAD_REQUEST)
        rid, name = req.get("id"), str(req.get("cmd", ""))
        if name == "agent.hello":
            return {"ok": True, "id": rid, "protocol": wire.PROTOCOL, "commands": describe()}
        cmd = COMMANDS.get(name)
        if cmd is None:
            return wire.error(wire.UNKNOWN, rid)
        args = req.get("args") or {}
        session = bool(req.get("session"))
        call = Call(self.shared, conn if session else "cli", session, conn if session else f"cli:{req.get('who')}")

        def on_gui():
            self._light(call, args)
            try:
                return cmd.run(call, args)
            finally:
                self._lit(call, name)
        try:
            if cmd.gui:
                res = self.shared.bridge.call(on_gui, float(req.get("timeout", 20)))
            else:
                self.shared.bridge.call(lambda: self._light(call, args), 5)
                try:
                    res = cmd.run(call, args)
                finally:
                    self.shared.bridge.post(lambda: self._lit(call, name))
        except TimeoutError:
            return wire.error(wire.TIMEOUT, rid)
        except PermissionError as e:
            return wire.error(str(e) or wire.REFUSED, rid)
        except Exception as e:                                             # noqa: BLE001
            if isinstance(e, KeyError) and e.args and e.args[0] in wire.MISSING:
                return wire.error(e.args[0], rid)
            return wire.error(wire.ERROR, rid, detail=f"{type(e).__name__}: {e}")
        out = {"ok": True, "id": rid, "ms": round((time.monotonic() - t0) * 1000, 1)}
        out.update(res if isinstance(res, dict) else {"result": res})
        return out
