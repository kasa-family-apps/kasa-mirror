# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The `kasamirror` command of a Setup installation: a small program in <program>\bin and that one folder on the user's own PATH. Setup asks for it after installing
and the uninstaller takes it away; only that one entry is ever added or removed, everything else on the PATH stays exactly as it was. (A Store copy has its command alias
from the package and does nothing here.)"""
from __future__ import annotations

import ctypes
import os
import winreg
from pathlib import Path

KEY = "Environment"
NAME, EARLIER = "kasamirror.exe", "kasamirror.cmd"      # (up to 1.2.0 it was a command file; cmd.exe took & | < > ^ % in a text as its own signs)
SHIPPED = Path("_internal") / "command" / NAME          # where the packages carry it (packaging/kasamirror.spec)


def _same(a: str, b: str) -> bool:
    def norm(x: str) -> str:
        return os.path.normcase(os.path.normpath(os.path.expandvars(x.strip().strip('"'))))
    return bool(a.strip()) and norm(a) == norm(b)


def _read(key: str) -> tuple[str, int]:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            value, kind = winreg.QueryValueEx(k, "Path")
    except FileNotFoundError:
        return "", winreg.REG_EXPAND_SZ
    if not isinstance(value, str):
        raise OSError("the PATH value is not text: it is left alone")
    return value, kind


def _write(key: str, value: str, kind: int) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
        winreg.SetValueEx(k, "Path", 0, kind, value)
    if key == KEY:                                      # programs started from now on see the new PATH
        done = ctypes.c_size_t()
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, ctypes.c_wchar_p("Environment"), 0x0002, 2000, ctypes.byref(done))


def add(program_folder: Path, key: str = KEY) -> None:
    folder = Path(program_folder) / "bin"
    folder.mkdir(parents=True, exist_ok=True)
    shipped, there = (Path(program_folder) / SHIPPED).read_bytes(), folder / NAME
    if not there.is_file() or there.read_bytes() != shipped:          # (the same one may be running)
        there.write_bytes(shipped)
    (folder / EARLIER).unlink(missing_ok=True)
    value, kind = _read(key)
    if any(_same(part, str(folder)) for part in value.split(";")):
        return
    _write(key, value + ("" if not value or value.endswith(";") else ";") + str(folder), kind)


def remove(program_folder: Path, key: str = KEY) -> None:
    folder = Path(program_folder) / "bin"
    value, kind = _read(key)
    parts = value.split(";")
    kept = [p for p in parts if not _same(p, str(folder))]
    if kept != parts:
        _write(key, ";".join(kept), kind)
    for name in (NAME, EARLIER):
        (folder / name).unlink(missing_ok=True)
    try:
        folder.rmdir()                                  # only when empty
    except OSError:
        pass
