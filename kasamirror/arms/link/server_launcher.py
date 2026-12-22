# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Starts the server on the phone with a fresh secret and connects to it. The server file is sent only when the phone does not hold exactly this program's file: the very
command that starts it checks its SHA-256 first."""
from __future__ import annotations

import collections
import hashlib
import secrets
import socket
import threading
from dataclasses import dataclass, field
from pathlib import Path

from ...host import adb
from ...ports import tr
from .handshake import authenticate
from .wire import read_exact

REMOTE_JAR = "/data/local/tmp/kasamirror-server.jar"
STALE = "KM_STALE"                          # the phone's answer when its file is missing or not this program's: nothing was started


def server_jar() -> Path:
    here = Path(__file__).resolve().parent
    for candidate in (here.parents[1] / "assets" / "kasamirror-server.jar",      # packaged next to the code
                      here.parents[2] / "server" / "kasamirror-server.jar"):     # source checkout
        if candidate.exists():
            return candidate
    raise FileNotFoundError(tr("err.jar_missing"))


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def launch_command(options: list[str], digest: str = "") -> str:
    """The shell command that starts the server; with `digest` only if the file on the phone has exactly this SHA-256."""
    start = f"CLASSPATH={REMOTE_JAR} exec app_process / dev.kasamirror.server.Server {' '.join(options)}"
    if not digest:
        return start
    return f'case "$(sha256sum {REMOTE_JAR} 2>/dev/null)" in "{digest} "*) {start};; *) echo {STALE};; esac'


@dataclass
class RunningServer:
    proc: object = None
    port: int | None = None
    sock: socket.socket | None = None
    log: collections.deque = field(default_factory=lambda: collections.deque(maxlen=100))


def launch(serial: str, max_size: int, bit_rate: int, max_fps: int, log: collections.deque) -> RunningServer:
    """Start the server and return it connected and authenticated. Cleans up after itself on failure."""
    server = RunningServer(log=log)
    try:
        _start(serial, max_size, bit_rate, max_fps, server)
    except Exception:
        shutdown(server, serial)
        raise
    return server


def launch_light(serial: str, log: collections.deque) -> RunningServer:
    """A session without a picture: the server only serves the control connection (the keep-active signals of a phone that is not mirrored). It ends when the connection does."""
    server = RunningServer(log=log)
    try:
        _start(serial, 0, 0, 0, server, video=False)
    except Exception:
        shutdown(server, serial)
        raise
    return server


def _start(serial, max_size, bit_rate, max_fps, server: RunningServer, video: bool = True):
    jar = server_jar()
    # first the file already on the phone, checked; only a phone without exactly this file is sent it (and then simply starts what was just sent)
    if not _run_server(serial, [max_size, bit_rate, max_fps], server, _digest(jar), video):
        pushed = adb.run(["push", str(jar), REMOTE_JAR], serial)
        if pushed.returncode != 0:
            raise RuntimeError(tr("err.push_failed", detail=(pushed.stderr or pushed.stdout).strip()))
        _run_server(serial, [max_size, bit_rate, max_fps], server, "", video)


def _forward(serial: str, name: str, server: RunningServer):
    try:
        server.port = int(adb.run(["forward", "tcp:0", f"localabstract:{name}"], serial).stdout.strip())
    except Exception:
        server.port = None


def _run_server(serial, limits, server: RunningServer, digest: str, video: bool = True) -> bool:
    """Start and connect. False: nothing was started because the file on the phone is not the one named by `digest`."""
    max_size, bit_rate, max_fps = limits
    name = "km_" + secrets.token_hex(8)
    token = secrets.token_bytes(32)                       # a new secret for every session
    options = [f"socket={name}", f"max_size={max_size}", f"bit_rate={bit_rate}", f"max_fps={max_fps}", "bitrate_mode=1"]     # 1 = variable bit rate (used only where the encoder supports it)
    if not video:
        options.append("video=0")
    server.proc = adb.popen(["shell", launch_command(options, digest)], serial, stdin=True)
    # The token goes to the server's standard input, never onto the command line where other
    # programs could read it with `ps`.
    try:
        server.proc.stdin.write(token.hex() + "\n")
        server.proc.stdin.flush()
        server.proc.stdin.close()
    except OSError:
        pass                                               # the command ended already (a stale file): its answer below says why
    forwarding = threading.Thread(target=_forward, args=(serial, name, server), daemon=True)     # (the port is prepared while the server starts)
    forwarding.start()
    try:
        return _await_server(serial, name, token, server, digest, forwarding)
    finally:
        forwarding.join(25)                                # whatever happens, the port is known before anything is cleaned up


def _await_server(serial, name, token, server: RunningServer, digest: str, forwarding: threading.Thread) -> bool:
    # Some vendor systems (MIUI on Android 10/11) print a harmless stack trace of their own before the server says it is ready:
    # read on until the ready line, keeping what came before for the error text and the log.
    seen = []
    line = ""
    for _ in range(400):
        line = server.proc.stdout.readline().strip()
        if "KM_READY" in line or STALE == line or not line and server.proc.poll() is not None:
            break
        if line:
            seen.append(line)
            server.log.append(line)
    if digest and line == STALE:
        forwarding.join(25)
        _remove_forward(server, serial)
        return False
    if "KM_READY" not in line:
        rest = server.proc.stdout.read() if server.proc.poll() is not None else ""
        raise RuntimeError(tr("err.server_start", detail=(" ".join(seen[:3]) + " " + line + " " + rest).strip()[:300]))
    forwarding.join(25)
    if server.port is None:
        raise RuntimeError(tr("err.server_start", detail="adb forward"))
    server.sock = socket.create_connection(("127.0.0.1", server.port), timeout=10)
    server.sock.settimeout(None)
    server.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    server.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    threading.Thread(target=_drain_output, args=(server,), name=f"log-{serial}", daemon=True).start()
    authenticate(server.sock, token, name)
    read_exact(server.sock, 64)  # device name, the device arm already knows it
    return True


def _drain_output(server: RunningServer):
    """Keep what the phone-side server prints (errors mostly); it would block once the pipe fills."""
    try:
        for line in server.proc.stdout:
            server.log.append(line.rstrip())
    except (OSError, ValueError):
        pass


def close_socket(server: RunningServer):
    sock, server.sock = server.sock, None
    if sock is not None:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        sock.close()


def shutdown(server: RunningServer, serial: str):
    close_socket(server)
    if server.proc is not None and server.proc.poll() is None:
        server.proc.terminate()
    _remove_forward(server, serial)


def _remove_forward(server: RunningServer, serial: str):
    port, server.port = server.port, None
    if port is not None:
        try:
            adb.run(["forward", "--remove", f"tcp:{port}"], serial, timeout=5)
        except Exception:
            pass
