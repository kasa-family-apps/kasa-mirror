# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the file window's right-click menu does to files (DOSYA-MENU-01): rename, new folder, delete, and the small helpers of open, cut and paste. It works on the same places as the copy
engine (this computer and a phone: endpoints.py) and does not copy anything itself: a paste is a copy job (engine.py), and a cut is that same copy job followed by the removal of the originals
that the job reported as COMPLETE.

The rules that keep the user's files safe:
  - nothing is ever replaced: a name that is taken is refused, a paste into a taken name asks (replace / keep both / skip) like every copy;
  - a delete is only started after the user said yes, and on this computer it goes to the Recycle Bin (it can be restored); on a phone it is for good, and the question says so;
  - after a cut and paste an original is removed only when EVERY file of it was written, checked against its SHA-256 and given its real name in the destination (Outcome.complete);
    a cancel, a lost connection, a full destination, a skipped or failed file keeps the original; only the files that were copied and checked are removed (never a folder as a whole: a file that
    appeared meanwhile stays), and a file is never copied onto itself nor a folder into itself, so a move can never remove the only copy;
  - a drive, a storage or anything outside the phone's storages is never renamed or deleted;
  - a phone's file is opened from a read-only COPY in a folder of its own under the temporary folder (it is never run from the phone and what is changed there is not written back), and the
    types that can run programs are only opened after a question."""
from __future__ import annotations

import atexit
import os
import posixpath
import shutil
import stat
import tempfile
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .endpoints import PC, TransferError, endpoint_for, name_problem

RISKY = {".exe", ".com", ".bat", ".cmd", ".msi", ".msix", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".scr", ".lnk", ".url", ".reg", ".cpl", ".msc", ".jar", ".dll"}
BIG_OPEN = 200 * 1024 * 1024            # a phone's file bigger than this is only copied to be opened after the user said so


def risky(name: str) -> bool:
    """A file type that can run programs or change this computer when it is opened."""
    return os.path.splitext(name)[1].lower() in RISKY


@dataclass
class Clip:
    """What Copy or Cut put aside: the place, the paths, and whether it is a cut (the originals leave only after a paste that was checked)."""
    key: str = ""
    paths: list = field(default_factory=list)
    cut: bool = False

    def empty(self) -> bool:
        return not self.paths


def parent_of(path: str, key: str) -> str:
    return posixpath.dirname(path.rstrip("/")) if key != PC else os.path.dirname(path.rstrip("\\/"))


def is_inside(folder: str, path: str, key: str) -> bool:
    """Is `folder` the item `path` itself or somewhere below it (a folder cannot be pasted into itself)."""
    if key == PC:
        a, b = os.path.normcase(os.path.abspath(folder)), os.path.normcase(os.path.abspath(path))
        return a == b or a.startswith(b.rstrip("\\") + "\\")
    a, b = folder.rstrip("/"), path.rstrip("/")
    return a == b or a.startswith(b + "/")


def unique_name(ep, folder: str, base: str) -> str:
    """"New folder", then "New folder (2)" ...: the first name nobody holds in `folder`."""
    n = 1
    while True:
        name = base if n == 1 else f"{base} ({n})"
        if not ep.exists(ep.join(folder, name)):
            return name
        n += 1


# ---- the operations (they run on a thread; each answers with the new state or raises TransferError) ------------------------------------------

def rename_item(ep, path: str, new_name: str) -> str:
    new_name = new_name.strip()
    problem = name_problem(ep.is_phone, new_name)
    if problem:
        raise TransferError(problem)
    return ep.rename(path, new_name)


def new_folder(ep, folder: str, base: str) -> str:
    """A new, empty folder with a name that is free; returns its path."""
    if not folder:
        raise TransferError("xfer.menu.err.protected")
    name = unique_name(ep, folder, base)
    path = ep.join(folder, name)
    ep.mkdir(path)
    return path


def delete_items(ep, paths: list[str]) -> int:
    """Delete what the user confirmed (this computer: to the Recycle Bin; a phone: for good). Returns how many items."""
    ep.delete(list(paths))
    return len(paths)


def remove_moved(ep, files: list[str], dirs: list) -> list:
    """After a cut and paste: remove exactly the source files the copy job planned, copied and checked (`Outcome.moved_files`), then the source folders of those items, deepest first, but only
    those that are EMPTY now (`dirs` is [(folder, item)]): a file that appeared in a folder meanwhile is never removed and keeps its folder. Returns the items whose folder stayed."""
    if files:
        ep.delete(list(files))
    left = []
    for folder, owner in reversed(list(dirs)):
        if not ep.remove_empty_dir(folder) and owner not in left:
            left.append(owner)
    return left


def measure(ep, paths: list[str], cancel: threading.Event) -> tuple:
    """(files, folders, bytes) of what is picked, folders counted with everything inside them. Stops when `cancel` is set."""
    files = folders = size = 0
    todo = list(paths)
    while todo and not cancel.is_set():
        p = todo.pop()
        if ep.is_dir(p):
            folders += 1
            try:
                for e in ep.listdir(p):
                    todo.append(ep.join(p, e.name))
            except TransferError:
                continue
        else:
            files += 1
            try:
                size += ep.size(p)
            except (TransferError, OSError):
                continue
    return files, folders, size


class FileOps(QObject):
    """Runs one operation at a time on a thread (a phone answers slowly): `done(kind, result, error)` is sent back to the window."""
    done = Signal(str, object, object)

    def run(self, kind: str, fn, *args) -> None:
        def work():
            result = error = None
            try:
                result = fn(*args)
            except TransferError as exc:
                error = exc
            except Exception as exc:                          # nothing escapes a thread silently: the user is told
                error = TransferError("xfer.menu.err.failed", reason=str(exc)[:80])
            self.done.emit(kind, result, error)

        threading.Thread(target=work, daemon=True, name=f"kasa-{kind}").start()


# ---- opening ---------------------------------------------------------------------------------------------------------------------------------

_open_dirs: list[str] = []


def new_open_folder() -> str:
    """A folder of its own for the copy of a phone's file that is about to be opened (a new one every time: nothing is ever replaced there)."""
    path = os.path.join(tempfile.gettempdir(), "KASA Mirror open", uuid.uuid4().hex[:12])
    os.makedirs(path, exist_ok=True)
    _open_dirs.append(path)
    return path


def make_read_only(path: str) -> None:
    try:
        os.chmod(path, stat.S_IREAD)
    except OSError:
        pass


def clean_open_folders() -> None:
    """The copies made to open phone files are removed (when the file window closes and when the program ends); one that an application still holds stays for the next time."""
    for path in list(_open_dirs):
        try:
            for root, _dirs, files in os.walk(path):
                for f in files:
                    try:
                        os.chmod(os.path.join(root, f), stat.S_IWRITE)
                    except OSError:
                        pass
            shutil.rmtree(path)
            _open_dirs.remove(path)
        except OSError:
            continue
    parent = Path(tempfile.gettempdir()) / "KASA Mirror open"
    try:
        parent.rmdir()
    except OSError:
        pass


atexit.register(clean_open_folders)


def open_default(path: str) -> None:
    """Open the file with the program Windows has for it."""
    if os.name != "nt":
        raise TransferError("xfer.menu.err.failed", reason="Windows only")
    try:
        os.startfile(path)                                    # noqa: S606 (the user asked for it, after the questions that apply)
    except OSError as exc:
        raise TransferError("xfer.menu.err.failed", reason=exc.strerror or str(exc))


def open_with(path: str) -> None:
    """Windows' own "Open with" window for the file (the user picks the program there)."""
    if os.name != "nt":
        raise TransferError("xfer.menu.err.failed", reason="Windows only")
    import ctypes
    code = ctypes.windll.shell32.ShellExecuteW(None, "openas", path, None, None, 1)
    if code <= 32:
        raise TransferError("xfer.menu.err.failed", reason=f"Windows {code}")


def windows_clip_paths(mime) -> list[str]:
    """Files of this computer that Windows has on its clipboard (copied in File Explorer): they can be pasted into the file window like any copy."""
    return [u.toLocalFile() for u in mime.urls() if u.isLocalFile()] if mime is not None and mime.hasUrls() else []


__all__ = ["Clip", "FileOps", "RISKY", "risky", "rename_item", "new_folder", "delete_items", "remove_moved", "measure", "is_inside", "parent_of", "unique_name", "endpoint_for"]
