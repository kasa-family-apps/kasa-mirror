# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Thin wrapper around the adb command line."""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

from ..ports import Device, tr
from . import userdata

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_adb: str | None = None
GOOGLE = "Google LLC"                  # the publisher whose signature an adb must carry to be used
MIN_PROTOCOL = (1, 0, 41)               # the adb protocol version KASA Mirror needs (Android 10 and later phones)
_usable: dict[tuple, bool] = {}


class AdbNotFound(FileNotFoundError):
    pass


# adb that belongs to another project's bundle must never be picked up from PATH.
_FOREIGN_BUNDLES = ("scrcpy", "genymobile")


def app_adb_dir(env=None) -> Path:
    """Where KASA Mirror keeps the platform-tools it downloaded for the user (in this copy's own data folder)."""
    return userdata.data_dir(env) / "platform-tools"


def probe(path) -> tuple[int, int, int] | None:
    """`adb version` (it starts no server and changes nothing): the protocol version it reports, or None when the file does not run as an adb."""
    try:
        out = subprocess.run([str(path), "version"], capture_output=True, text=True, timeout=10, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r"Android Debug Bridge version (\d+)\.(\d+)\.(\d+)", out.stdout)
    return tuple(int(n) for n in found.groups()) if out.returncode == 0 and found else None


def is_usable(path) -> bool:
    """An adb found on this computer is run only when it is compatible (new enough protocol) and trusted (a valid Google LLC signature, checked by Windows before it is run).
    Nothing of it is changed. The verdict is remembered for the same file (name, size, time) while the program runs."""
    path = Path(path)
    try:
        stat = path.stat()
    except OSError:
        return False
    key = (str(path).lower(), stat.st_size, stat.st_mtime_ns)
    if key not in _usable:
        from . import authenticode
        version = probe(path)
        ok = version is not None and version >= MIN_PROTOCOL
        if ok:
            try:
                authenticode.require_signed_by(path, GOOGLE, revocation=False)
            except OSError:
                ok = False
        _usable[key] = ok
    return _usable[key]


def find_adb(env=None) -> str | None:
    """Look for an adb that is compatible and trusted (see is_usable) in the places that are not another project's copy, in this order:
    KASA_MIRROR_ADB (a developer's own choice, taken as it is), the copy KASA Mirror downloaded, an installed Android SDK, then PATH."""
    env = os.environ if env is None else env
    candidates: list[Path] = []
    if env.get("KASA_MIRROR_ADB"):
        candidates.append(Path(env["KASA_MIRROR_ADB"]))
    candidates.append(app_adb_dir(env) / "adb.exe")
    for sdk in (env.get("ANDROID_HOME"), env.get("ANDROID_SDK_ROOT"),
                os.path.join(env.get("LOCALAPPDATA", ""), "Android", "Sdk")):
        if sdk:
            candidates.append(Path(sdk) / "platform-tools" / "adb.exe")
    for folder in env.get("PATH", "").split(os.pathsep):
        if folder and not any(tag in folder.lower() for tag in _FOREIGN_BUNDLES):
            candidates.append(Path(folder) / "adb.exe")
    for number, candidate in enumerate(candidates):
        if candidate.is_file() and (number == 0 and env.get("KASA_MIRROR_ADB") or is_usable(candidate)):
            return str(candidate)
    return None


def adb_path() -> str:
    global _adb
    if _adb is None:
        found = find_adb()
        if not found:
            raise AdbNotFound(tr("err.adb_missing"))
        _adb = found
    return _adb


def reset_adb_cache():
    global _adb
    _adb = None


def _cmd(args, serial):
    return [adb_path(), *(["-s", serial] if serial else []), *args]


def run(args, serial=None, timeout=20):
    return subprocess.run(_cmd(args, serial), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=_NO_WINDOW)


def shell_output(command: list[str], serial: str, timeout: float) -> str:
    """Keep complete shell replies even if the transport fails after delivering them."""
    try:
        result = run(["shell", *command], serial, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
    except OSError:
        return ""
    else:
        output = result.stdout
        if result.returncode == 0:
            return output.strip()
    return output.rpartition("\n")[0].strip()


def popen(args, serial=None, stdin: bool = False):
    return subprocess.Popen(_cmd(args, serial), stdin=subprocess.PIPE if stdin else None,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=_NO_WINDOW)


_LINE = re.compile(r"^(\S+)\s+(device|unauthorized|offline|authorizing|no permissions)\b(.*)$")


class AdbQueryError(RuntimeError):
    """adb did not answer the question (it could not start or reach its server, or it failed): the answer is UNKNOWN, which is not the same as "no devices"."""


_HEADER = "List of devices attached"
SERVER_PORT = 5037


def server_port(env=None) -> int:
    env = os.environ if env is None else env
    try:
        return int(env.get("ANDROID_ADB_SERVER_PORT", SERVER_PORT))
    except ValueError:
        return SERVER_PORT


def server_listening(timeout: float = 0.25) -> bool:
    """Is an adb server listening? A bare connection to its port, closed at once: no adb command is run and nothing is asked of the server, so a server that is running is not touched."""
    try:
        with socket.create_connection(("127.0.0.1", server_port()), timeout=timeout):
            return True
    except OSError:
        return False


def start_server(wait: float = 4.0) -> bool:
    """Start the adb server ONCE, on purpose, and wait until it listens (True), or give up (False). Only `adb start-server` is ever run: a server that already runs is left alone (this returns at
    once, without running anything), and nothing here stops or restarts a server. Callers start it from ONE place before several adb clients are started: two clients that find no server
    both start one, one of them dies on the busy port and, while it dies, may hold a phone's USB interface."""
    if server_listening():
        return True
    try:
        run(["start-server"], timeout=15)
    except subprocess.TimeoutExpired:
        pass
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if server_listening():
            return True
        time.sleep(0.1)
    return server_listening()


def list_devices() -> list[Device]:
    """The connections adb lists. A failed question raises AdbQueryError (never an empty list: an empty list means adb answered and there is nothing connected)."""
    done = run(["devices", "-l"])
    out = done.stdout or ""
    lines = out.splitlines()
    at = next((i for i, line in enumerate(lines) if line.strip() == _HEADER), None)
    if done.returncode != 0 or at is None:
        raise AdbQueryError(((done.stderr or "").strip() or out.strip() or f"adb devices failed ({done.returncode})").splitlines()[-1][:200])
    devices = []
    for line in lines[at + 1:]:
        m = _LINE.match(line.strip())
        if not m:
            continue
        serial, state, rest = m.groups()
        props = dict(kv.split(":", 1) for kv in rest.split() if ":" in kv)
        devices.append(Device(serial, state, props.get("model", "").replace("_", "-")))
    return devices


def screencap(serial: str, timeout: float = 15) -> bytes:
    """The phone's screen as a lossless PNG at its real resolution, in its current orientation."""
    done = subprocess.run(_cmd(["exec-out", "screencap", "-p"], serial), capture_output=True, timeout=timeout,
                          creationflags=_NO_WINDOW)
    if done.returncode != 0 or not done.stdout.startswith(b"\x89PNG"):
        raise RuntimeError((done.stderr or done.stdout[:200]).decode("utf-8", "replace").strip() or "screencap failed")
    return done.stdout


def friendly_name(serial: str) -> str:
    """The name the user gave the phone, falling back to the model."""
    for args in (["shell", "settings", "get", "global", "device_name"], ["shell", "getprop", "ro.product.model"]):
        try:
            value = run(args, serial, timeout=5).stdout.strip()
        except subprocess.TimeoutExpired:
            continue
        if value and value != "null":
            return value
    return serial


def popen_raw(args, serial=None, stdin: bool = False, stdout: bool = False):
    """A raw byte pipe to or from a command on the phone (file contents go through it: exec-in / exec-out keep every byte untouched)."""
    return subprocess.Popen(_cmd(args, serial), stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                            stdout=subprocess.PIPE if stdout else subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)


# ---- wireless debugging (Android 11 and newer): only the encrypted way. Nothing here uses `adb tcpip`, and the adb server is never stopped or restarted.

def reconnect_offline() -> None:
    """Ask adb to reconnect the connections that are in the "offline" state (a dead link). Devices that are ready are not touched, so no mirroring is interrupted."""
    run(["reconnect", "offline"], timeout=10)


def mdns_services() -> str:
    """What the phones on the local network announce, as adb lists it (`adb mdns services`). Empty text when this adb cannot look (no mDNS)."""
    return run(["mdns", "services"], timeout=10).stdout


def mdns_available() -> bool:
    """True when this adb can discover phones on the network (`adb mdns check` names a working discovery)."""
    try:
        return "mdns daemon version" in run(["mdns", "check"], timeout=10).stdout.lower()
    except (subprocess.TimeoutExpired, OSError, AdbNotFound):
        return False


class PairCancelled(Exception):
    pass


def pair(address: str, code: str, cancel=None, timeout: float = 30) -> str:
    """`adb pair <address>` with the pairing code given through the standard input, never on the command line (a command line can be read by other programs).
    Returns adb's text. Raises PairCancelled when `cancel` (a threading.Event) is set, subprocess.TimeoutExpired after `timeout` seconds. The phone is left alone."""
    proc = popen(["pair", address], stdin=True)
    try:
        proc.stdin.write(code + "\n")
        proc.stdin.flush()
        proc.stdin.close()
    except OSError:
        pass
    waited = 0.0
    try:
        while True:
            try:
                out, _ = proc.communicate(timeout=0.2)
                return out or ""
            except subprocess.TimeoutExpired:
                waited += 0.2
                if cancel is not None and cancel.is_set():
                    raise PairCancelled() from None
                if waited >= timeout:
                    raise
    finally:
        if proc.poll() is None:
            proc.kill()
            try:
                proc.communicate(timeout=2)
            except Exception:
                pass


def connect(address: str, timeout: float = 15) -> str:
    """`adb connect <address>` (a wireless-debugging address of a phone that is already paired); returns adb's text."""
    done = run(["connect", address], timeout=timeout)
    return (done.stdout + done.stderr).strip()


def disconnect(address: str) -> str:
    """`adb disconnect <address>`: one wireless connection only (never every device, never the adb server)."""
    done = run(["disconnect", address], timeout=10)
    return (done.stdout + done.stderr).strip()


def identity(serial: str) -> tuple[str, str]:
    """The phone's own serial number and Android ID as that very connection reports them ("" when it does not answer). Used only to tell whether two
    connections are one and the same phone."""
    try:
        out = run(["shell", "getprop ro.serialno; settings get secure android_id"], serial, timeout=8).stdout.split()
    except (subprocess.TimeoutExpired, OSError):
        return "", ""
    out = [x for x in out if x]
    return (out[0] if len(out) > 0 else ""), (out[1] if len(out) > 1 and out[1] != "null" else "")
