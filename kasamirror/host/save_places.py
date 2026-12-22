# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where screenshots and recordings are saved, chosen by the user and remembered, and the "open this folder" action. The two places are independent.

Defaults are Windows' own folders, asked from Windows (so a Pictures or Videos folder the user moved, or one OneDrive keeps, is the real one): screenshots go to
<Pictures>/Screenshots, recordings to <Videos>. No user name and no fixed path is ever written in the program. The choice is kept in the program's own settings file
(an existing recording-folder choice of an earlier version is kept as it was). The last file saved by this program, per place, is remembered for the
session so that "open" can show it selected."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from . import userdata

SHOTS, VIDEOS = "shots", "videos"
_KEY = {SHOTS: "capture/folder", VIDEOS: "recording/folder"}          # (the video key is the one earlier versions already used)
_last: dict[str, Path] = {}
_newest: "tuple | None" = None                                           # (path, when) of the newest file saved, whichever place


def _known(location) -> Path:
    where = QStandardPaths.writableLocation(location)
    return Path(where) if where else Path.home()


def default_folder(kind: str) -> Path:
    if kind == SHOTS:
        return _known(QStandardPaths.StandardLocation.PicturesLocation) / "Screenshots"
    return _known(QStandardPaths.StandardLocation.MoviesLocation)


def _settings() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def folder(kind: str) -> Path:
    """The chosen folder, or the default of this place."""
    value = str(_settings().value(_KEY[kind], "") or "")
    return Path(value) if value else default_folder(kind)


def choose(kind: str, path: Path) -> None:
    s = _settings()
    s.setValue(_KEY[kind], str(path))
    s.sync()


def reset(kind: str) -> None:
    """Back to Windows' own folder for this place (the chosen one is forgotten; the files in it are never touched)."""
    s = _settings()
    s.remove(_KEY[kind])
    s.sync()


def unique_file(directory: Path, stem: str, suffix: str) -> Path:
    """`stem+suffix` in `directory`, or with _2, _3 ... when a file of that name is already there (two captures in one second never overwrite each other)."""
    path = directory / f"{stem}{suffix}"
    n = 2
    while path.exists():
        path = directory / f"{stem}_{n}{suffix}"
        n += 1
    return path


def saved(kind: str, path: Path) -> None:
    """A file was really written: remember it as the one `open_folder` shows."""
    global _newest
    _last[kind] = path
    _newest = (path, time.monotonic_ns())


def newest() -> "tuple | None":
    """(path, stamp) of the newest file saved in this session, when it is still there."""
    return _newest if _newest is not None and _newest[0].is_file() else None


def last_file(kind: str) -> Path | None:
    path = _last.get(kind)
    return path if path is not None and path.is_file() else None


def open_path(target: Path) -> bool:
    """Open a folder in Explorer (made first when it does not exist yet). False when it could not be opened."""
    try:
        target.mkdir(parents=True, exist_ok=True)
        os.startfile(str(target))                                               # type: ignore[attr-defined]
        return True
    except (OSError, AttributeError):
        return False


def open_folder(kind: str) -> bool:
    """Open the chosen folder in Explorer, with the last saved file of this place selected when it is in that folder. The folder is made when it does not exist yet.
    False when it could not be opened."""
    target = folder(kind)
    try:
        target.mkdir(parents=True, exist_ok=True)
        last = last_file(kind)
        if last is not None and os.path.normcase(os.path.normpath(last.parent)) == os.path.normcase(os.path.normpath(target)) and os.name == "nt":
            subprocess.Popen(["explorer.exe", "/select,", str(last)])          # a list, never a shell line: the name is data
        else:
            os.startfile(str(target))                                           # type: ignore[attr-defined]
        return True
    except (OSError, AttributeError):
        return False


def reveal_file(path: Path) -> bool:
    """Show exactly this file, selected, in Windows Explorer; when the file is gone, open the folder it was in. False when nothing could be opened. The path is data, never a shell line."""
    try:
        if path.is_file() and os.name == "nt":
            subprocess.Popen(["explorer.exe", "/select,", str(path)])
            return True
        return open_path(path.parent) if path.parent.is_dir() else False
    except (OSError, AttributeError):
        return False
