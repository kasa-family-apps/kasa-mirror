# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The two kinds of place a file can be in or go to: this computer and a connected phone. Both answer the same few questions (what is in a folder, how much room
is left, open a file to read, open a file to write, rename, hash) so the engine never cares which is which. A phone is reached through adb, which is already
there: nothing is installed on the phone and no account or network is involved. Only the phone's shared storage (what the Android shell may touch) is shown."""
from __future__ import annotations

import hashlib
import ntpath
import os
import posixpath
import re
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path

from ...host import adb, adb_sync
from ...ports import tr
from .defaults import default_folder

CHUNK = 1024 * 1024                 # one piece at a time: a big file is never held in memory
PHONE_HOME = "/sdcard"
PC = "pc"
_drive_names: dict[str, str] = {}   # drive root -> the name File Explorer gives it ("Local Disk (C:)", "KINGSTON (E:)"), asked of Windows once
_storage_kinds: dict[tuple[str, str], tuple[str, str]] = {}   # (phone, /storage/<id>) -> (translation key of its kind, id), learnt when the phone's storages were listed


class TransferError(Exception):
    """A file could not be read, written or checked; the text is the reason in the user's words (a translation key and its values)."""

    def __init__(self, key: str, **values):
        super().__init__(key)
        self.key = key
        self.values = values


@dataclass(frozen=True)
class Entry:
    name: str
    is_dir: bool
    size: int = 0
    mtime: float = 0.0
    label_key: str = ""                 # a storage place of the top list shows this translated name instead of its path (and `label` after it, in brackets)
    label: str = ""
    ctime: float = 0.0                  # created / last opened: only where the place knows them (this computer); the phone's shell gives the modified time only
    atime: float = 0.0


_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def name_problem(is_phone: bool, name: str) -> str:
    """"" when `name` can be the name of one file or folder in that place, else the translation key that says why not (it is never repaired silently)."""
    if not name or not name.strip():
        return "xfer.menu.err.name_empty"
    if is_phone:
        if "/" in name or "\0" in name or name in (".", "..") or len(name.encode("utf-8")) > 255:
            return "xfer.menu.err.name_bad"
        return ""
    if any(c in name for c in '<>:"/\\|?*') or any(ord(c) < 32 for c in name) or name != name.rstrip(" .") or name.split(".")[0].upper() in _WIN_RESERVED or len(name) > 255:
        return "xfer.menu.err.name_bad"
    return ""


def storage_kinds(dump: str) -> dict[str, str]:
    """What each public storage of a phone is, from Android's own `dumpsys mount` text: id -> "xfer.vol.card" (SD card) or "xfer.vol.usb" (USB drive). A storage Android does not
    describe either way is left out (it is shown as plain "external storage": the kind is never guessed). Volume blocks say which disk (diskId) and which path they are, disk blocks
    say what it is (flags SD or USB, or the bus it sits on)."""
    disks: dict[str, str] = {}
    volumes: list[tuple[str, str]] = []                      # (disk id, storage id)
    block, disk_id = "", ""
    for line in dump.splitlines():
        text = line.strip()
        if text.startswith("DiskInfo{"):
            block, disk_id = "disk", text[len("DiskInfo{"):text.find("}")]
            disks.setdefault(disk_id, "")
        elif text.startswith("VolumeInfo{"):
            block = "volume"
            volumes.append(("", ""))
        elif not text:
            continue
        elif block == "disk":
            low = text.lower()
            flags = re.search(r"flags=([A-Za-z0-9_|x]+)", text)
            if flags:
                value = flags.group(1).upper()
                number = int(value, 16) if value.startswith("0X") and re.fullmatch(r"0X[0-9A-F]+", value) else (int(value) if value.isdigit() else 0)
                if "USB" in value.split("|") or number & 8:
                    disks[disk_id] = "xfer.vol.usb"
                elif "SD" in value.split("|") or number & 4:
                    disks[disk_id] = disks[disk_id] or "xfer.vol.card"
            if low.startswith("syspath=") and not disks[disk_id]:
                if "/usb" in low:
                    disks[disk_id] = "xfer.vol.usb"
                elif any(bus in low for bus in ("mmc", "sdhci", "sdcard")):
                    disks[disk_id] = "xfer.vol.card"
        elif block == "volume":
            disk = re.search(r"diskId=(\S+)", text)
            path = re.search(r"\bpath=/storage/([^\s/]+)", text)
            if disk and volumes:
                volumes[-1] = (disk.group(1), volumes[-1][1])
            if path and volumes:
                volumes[-1] = (volumes[-1][0], path.group(1))
    return {ident: disks[d] for d, ident in volumes if ident and disks.get(d)}


def hash_stream(read) -> str:
    h = hashlib.sha256()
    while True:
        block = read(CHUNK)
        if not block:
            return h.hexdigest()
        h.update(block)


class PcEndpoint:
    key = PC
    is_phone = False

    def home(self) -> str:
        folder = default_folder(PC)
        return folder if os.path.isdir(folder) else str(Path.home())

    def roots(self) -> list[str]:
        if os.name != "nt":
            return ["/"]
        return [f"{c}:\\" for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{c}:\\")]

    def join(self, folder: str, name: str) -> str:
        return os.path.join(folder, name)

    def parent(self, path: str) -> str:
        """The folder above; above a drive comes the list of all drives ("", the top of this computer), above that nothing."""
        bare = path.rstrip("\\/")
        if not bare or (os.name == "nt" and ntpath.splitdrive(bare)[0] == bare):
            return ""
        up = os.path.dirname(bare)
        return up if up and up != path else ""

    def name_of(self, path: str) -> str:
        """What the address shows for this step: the folder's name; for a drive the name File Explorer gives it (only what is shown, never the real path)."""
        bare = path.rstrip("\\/")
        if os.name == "nt" and bare and ntpath.splitdrive(bare)[0] == bare:
            return self.drive_name(bare + "\\")
        return ntpath.basename(bare) or path

    @staticmethod
    def drive_name(root: str) -> str:
        """"Local Disk (C:)", "USB Drive (E:)", "KINGSTON (F:)": the name Windows itself shows in File Explorer (in the user's language), asked once; "(C:)" when Windows does not answer."""
        if root in _drive_names:
            return _drive_names[root]
        name = ""
        if os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes

                class FileInfo(ctypes.Structure):
                    _fields_ = [("icon", wintypes.HANDLE), ("index", ctypes.c_int), ("attributes", wintypes.DWORD), ("display", ctypes.c_wchar * 260), ("kind", ctypes.c_wchar * 80)]

                info = FileInfo()
                query = ctypes.windll.shell32.SHGetFileInfoW
                query.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(FileInfo), wintypes.UINT, wintypes.UINT]
                query.restype = ctypes.c_size_t
                if query(root, 0, ctypes.byref(info), ctypes.sizeof(info), 0x200):          # SHGFI_DISPLAYNAME
                    name = info.display
            except Exception:
                name = ""
        _drive_names[root] = name or f"({root.rstrip(chr(92))})"
        return _drive_names[root]

    def listdir(self, path: str) -> list[Entry]:
        if not path:                                                   # the top: every drive that answers (disks, USB sticks, network drives)
            return [Entry(root, True, label=self.drive_name(root) if os.name == "nt" else root) for root in self.roots()]
        out = []
        try:
            with os.scandir(path) as it:
                for e in it:
                    try:
                        st = e.stat()
                        out.append(Entry(e.name, e.is_dir(), 0 if e.is_dir() else st.st_size, st.st_mtime, ctime=st.st_ctime, atime=st.st_atime))
                    except OSError:
                        continue
        except PermissionError:
            raise TransferError("xfer.err.denied")                    # said as it is: Windows does not let this account in (nothing is forced)
        except OSError as exc:
            raise TransferError("xfer.err.list", reason=exc.strerror or str(exc))
        return out

    def exists(self, path: str) -> bool:
        return os.path.exists(path)

    def is_dir(self, path: str) -> bool:
        return os.path.isdir(path)

    def size(self, path: str) -> int:
        return os.path.getsize(path)

    def free_space(self, path: str) -> int:
        probe = path
        while probe and not os.path.exists(probe):
            probe = os.path.dirname(probe)
        return shutil.disk_usage(probe or ".").free

    def makedirs(self, path: str):
        try:
            os.makedirs(path, exist_ok=True)
        except OSError as exc:
            raise TransferError("xfer.err.mkdir", reason=exc.strerror or str(exc))

    def open_read(self, path: str):
        try:
            return _PcReader(path)
        except OSError as exc:
            raise TransferError("xfer.err.read", reason=exc.strerror or str(exc))

    def open_write(self, path: str):
        return _PcWriter(path)

    def finish(self, tmp: str, final: str, replace: bool):
        try:
            if replace:
                os.replace(tmp, final)
            else:
                if os.path.exists(final):
                    raise TransferError("xfer.err.exists")
                os.rename(tmp, final)
        except OSError as exc:
            raise TransferError("xfer.err.write", reason=exc.strerror or str(exc))

    def remove(self, path: str):
        try:
            os.remove(path)
        except OSError:
            pass

    def sha256(self, path: str) -> str:
        try:
            with open(path, "rb") as f:
                return hash_stream(f.read)
        except OSError as exc:
            raise TransferError("xfer.err.verify", reason=exc.strerror or str(exc))

    # ---- what the right-click menu does here (fileops.py) -------------------------------------------------------------

    def rename(self, path: str, new_name: str) -> str:
        """The new name of one file or folder; a name that is already taken is refused (nothing is replaced). Returns the new path."""
        old = _guard_pc(path)
        target = os.path.join(os.path.dirname(old), new_name)
        if os.path.lexists(target) and os.path.normcase(os.path.abspath(target)) != os.path.normcase(old):
            raise TransferError("xfer.menu.err.exists")
        try:
            os.rename(old, target)
        except FileExistsError:
            raise TransferError("xfer.menu.err.exists")
        except OSError as exc:
            raise TransferError("xfer.menu.err.failed", reason=exc.strerror or str(exc))
        return target

    def mkdir(self, path: str) -> None:
        """One new folder (not the whole way down: an existing name is an error, never silently accepted)."""
        try:
            os.mkdir(path)
        except FileExistsError:
            raise TransferError("xfer.menu.err.exists")
        except OSError as exc:
            raise TransferError("xfer.menu.err.failed", reason=exc.strerror or str(exc))

    def delete(self, paths: list[str]) -> None:
        recycle(paths)

    def same(self, a: str, b: str) -> bool:
        """Are these two paths the same file or folder (other capital letters, a trailing slash, a short 8.3 name, a link: all the same one)."""
        try:
            return os.path.samefile(a, b)
        except OSError:
            return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))

    def within(self, folder: str, path: str) -> bool:
        """Is `folder` the item `path` itself or somewhere below it (a link or another spelling of the same place counts)."""
        a, b = os.path.normcase(os.path.realpath(folder)), os.path.normcase(os.path.realpath(path))
        return a == b or a.startswith(b.rstrip("\\") + "\\")

    def remove_empty_dir(self, path: str) -> bool:
        """Remove a folder only if it is empty now (True); a folder that holds something is left alone (False)."""
        try:
            os.rmdir(_guard_pc(path))
            return True
        except OSError:
            return False

    def info(self, path: str) -> Entry:
        try:
            st = os.stat(path)
        except OSError as exc:
            raise TransferError("xfer.menu.err.failed", reason=exc.strerror or str(exc))
        folder = os.path.isdir(path)
        return Entry(os.path.basename(path.rstrip("\\/")) or path, folder, 0 if folder else st.st_size, st.st_mtime, ctime=st.st_ctime, atime=st.st_atime)


def _guard_pc(path: str) -> str:
    """The absolute path of something that may be renamed or deleted: never a drive, a drive's top or an empty path."""
    full = os.path.abspath(path) if path else ""
    drive, rest = ntpath.splitdrive(full)
    if not full or not rest.strip("\\/") or full == os.path.dirname(full):
        raise TransferError("xfer.menu.err.protected")
    return full


def recycle(paths: list[str]) -> None:
    """Move files and folders of this computer to the Recycle Bin (Windows' own way: they can be restored). Nothing is deleted for good; when Windows cannot do it the error is told."""
    if os.name != "nt":
        raise TransferError("xfer.menu.err.failed", reason="no Recycle Bin")
    import ctypes
    from ctypes import wintypes

    class ShFileOp(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("func", wintypes.UINT), ("src", wintypes.LPCWSTR), ("dst", wintypes.LPCWSTR), ("flags", ctypes.c_ushort), ("aborted", wintypes.BOOL),
                    ("mappings", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]

    full = [_guard_pc(p) for p in paths]
    buffer = ctypes.create_unicode_buffer("\0".join(full) + "\0")             # (the list ends with two nulls: the buffer adds the second)
    op = ShFileOp()
    op.func = 3                                                                  # FO_DELETE
    op.src = ctypes.cast(buffer, wintypes.LPCWSTR)
    op.flags = 0x0040 | 0x0010 | 0x0004 | 0x0400                                 # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
    code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if code != 0 or op.aborted:
        raise TransferError("xfer.menu.err.failed", reason=f"Windows {code:#x}")
    for p in full:
        if os.path.lexists(p):
            raise TransferError("xfer.menu.err.failed", reason=os.path.basename(p))


class _PcReader:
    def __init__(self, path: str):
        self._f = open(path, "rb")

    def read(self, n: int) -> bytes:
        try:
            return self._f.read(n)
        except OSError as exc:
            raise TransferError("xfer.err.read", reason=exc.strerror or str(exc))

    def close(self):
        self._f.close()

    def abort(self):
        self._f.close()


class _PcWriter:
    def __init__(self, path: str):
        try:
            self._f = open(path, "wb")
        except OSError as exc:
            raise TransferError("xfer.err.write", reason=exc.strerror or str(exc))

    def write(self, data: bytes):
        try:
            self._f.write(data)
        except OSError as exc:
            raise TransferError("xfer.err.write", reason=exc.strerror or str(exc))

    def close(self):
        try:
            self._f.close()
        except OSError as exc:
            raise TransferError("xfer.err.write", reason=exc.strerror or str(exc))

    def abort(self):
        try:
            self._f.close()
        except OSError:
            pass


class PhoneEndpoint:
    is_phone = True

    def __init__(self, serial: str):
        self.key = serial

    def home(self) -> str:
        return default_folder(self.key)

    def roots(self) -> list[str]:
        return [PHONE_HOME]

    def join(self, folder: str, name: str) -> str:
        return posixpath.join(folder, name)

    @staticmethod
    def is_volume(path: str) -> bool:
        """The top of a storage: the phone's own (/sdcard) or a card or USB drive (/storage/<id>)."""
        bare = path.rstrip("/")
        return bare in (PHONE_HOME, "/storage/emulated/0") or (bare.startswith("/storage/") and bare.count("/") == 2 and bare[9:] not in ("emulated", "self"))

    def parent(self, path: str) -> str:
        """The folder above; above a storage comes the list of the phone's storages ("")."""
        bare = path.rstrip("/")
        if not bare or self.is_volume(bare) or not bare.startswith(("/sdcard", "/storage/")):
            return ""
        return posixpath.dirname(bare) or ""

    def name_of(self, path: str) -> str:
        bare = path.rstrip("/")
        if bare in (PHONE_HOME, "/storage/emulated/0"):
            return tr("xfer.vol.internal")
        if self.is_volume(bare):
            key, ident = _storage_kinds.get((self.key, bare), ("xfer.vol.external", posixpath.basename(bare)))
            return tr(key) + (f" ({ident})" if ident and self._twins(key) else "")
        return posixpath.basename(bare) or path

    def _twins(self, key: str) -> bool:
        """More than one storage of this kind in the phone (two cards): then each is told apart by its id."""
        return sum(1 for (serial, _p), (k, _i) in _storage_kinds.items() if serial == self.key and k == key) > 1

    def _sh(self, command: str, timeout: float = 20):
        try:
            return adb.run(["shell", command], self.key, timeout=timeout)
        except Exception as exc:                                   # adb gone, phone unplugged, command too slow
            raise TransferError("xfer.err.lost", reason=str(exc)[:80])

    def volumes(self) -> list[Entry]:
        """The storages Android lets the shell see: the internal storage and, when there are any, each SD card or USB drive, named for what it really is."""
        out = [Entry(PHONE_HOME, True, label_key="xfer.vol.internal")]
        names = [n for n in self._sh("ls -1 /storage 2>/dev/null").stdout.split() if n not in ("emulated", "self") and "/" not in n and not n.startswith(".")]
        for stale in [k for k in _storage_kinds if k[0] == self.key]:
            del _storage_kinds[stale]
        if names:
            kinds = storage_kinds(self._sh("dumpsys mount 2>/dev/null", timeout=20).stdout)
            for name in names:
                _storage_kinds[(self.key, f"/storage/{name}")] = (kinds.get(name, "xfer.vol.external"), name)
        for name in names:
            key, ident = _storage_kinds[(self.key, f"/storage/{name}")]
            out.append(Entry(f"/storage/{name}", True, label_key=key, label=ident if self._twins(key) else ""))
        return out

    def listdir(self, path: str) -> list[Entry]:
        if not path:
            return self.volumes()
        quoted = shlex.quote(path)
        done = self._sh(f"if cd {quoted} 2>/dev/null; then stat -L -c '%F|%s|%Y|%n' * .[!.]* 2>/dev/null; else echo @@NOCD; fi")
        if "@@NOCD" in done.stdout:
            # the folder cannot be entered: it is not there, or Android does not let the shell into it (nothing is forced)
            raise TransferError("xfer.err.denied") if self._sh(f"test -d {quoted}").returncode == 0 else TransferError("xfer.err.list", reason=path)
        out = []
        for line in done.stdout.splitlines():
            kind, _, rest = line.partition("|")
            size, _, rest = rest.partition("|")
            mtime, _, name = rest.partition("|")
            if not name or not size.isdigit():
                continue
            out.append(Entry(name, kind == "directory", 0 if kind == "directory" else int(size), float(mtime or 0)))
        if not out:                                                # empty, or listing is not allowed: only an error message tells them apart
            problem = self._sh(f"ls -A {quoted} 2>&1 >/dev/null").stdout.lower()
            if "denied" in problem or "not permitted" in problem:
                raise TransferError("xfer.err.denied")
        return out

    def exists(self, path: str) -> bool:
        return self._sh(f"test -e {shlex.quote(path)}").returncode == 0

    def is_dir(self, path: str) -> bool:
        return self._sh(f"test -d {shlex.quote(path)}").returncode == 0

    def size(self, path: str) -> int:
        done = self._sh(f"stat -L -c %s {shlex.quote(path)}")
        try:
            return int(done.stdout.strip())
        except ValueError:
            raise TransferError("xfer.err.read", reason=path)

    def free_space(self, path: str) -> int:
        done = self._sh(f"stat -f -c '%a %S' {shlex.quote(path)} 2>/dev/null || stat -f -c '%a %S' {PHONE_HOME}")
        try:
            blocks, unit = done.stdout.split()
            return int(blocks) * int(unit)
        except ValueError:
            return -1                                                # unknown: the write itself will tell

    def makedirs(self, path: str):
        if self._sh(f"mkdir -p {shlex.quote(path)}").returncode != 0:
            raise TransferError("xfer.err.mkdir", reason=path)

    def open_read(self, path: str):
        try:
            return _SyncRead(self.key, path)                      # adb's own file protocol: see host/adb_sync.py
        except OSError:
            return _PhoneReader(self.key, path)                   # the adb server cannot be spoken to that way here: the raw stream of `cat`

    def open_write(self, path: str):
        try:
            return _SyncWrite(self.key, path)
        except OSError:
            return _PhoneWriter(self.key, path)

    def finish(self, tmp: str, final: str, replace: bool):
        flag = "-f" if replace else "-n"
        done = self._sh(f"mv {flag} {shlex.quote(tmp)} {shlex.quote(final)}")
        if done.returncode != 0 or (not replace and self.exists(tmp)):
            raise TransferError("xfer.err.write", reason=(done.stdout or "").strip()[:80])

    def remove(self, path: str):
        try:
            adb.run(["shell", f"rm -f {shlex.quote(path)}"], self.key, timeout=10)
        except Exception:
            pass

    def sha256(self, path: str) -> str:
        done = self._sh(f"sha256sum {shlex.quote(path)}", timeout=600)
        digest = done.stdout.split()[0] if done.stdout.split() else ""
        if len(digest) != 64:
            raise TransferError("xfer.err.verify")
        return digest

    # ---- what the right-click menu does here (fileops.py) -------------------------------------------------------------

    def _inside(self, path: str) -> str:
        """The phone path of something that may be renamed or deleted: below a storage (never a storage itself, never anything outside them, no "..")."""
        bare = path.rstrip("/")
        if not (bare.startswith("/sdcard/") or bare.startswith("/storage/")) or self.is_volume(bare) or ".." in bare.split("/") or "\0" in bare:
            raise TransferError("xfer.menu.err.protected")
        return bare

    def rename(self, path: str, new_name: str) -> str:
        old = self._inside(path)
        target = posixpath.join(posixpath.dirname(old), new_name)
        if self.exists(target):
            raise TransferError("xfer.menu.err.exists")
        done = self._sh(f"mv -n -- {shlex.quote(old)} {shlex.quote(target)}")
        if done.returncode != 0 or not self.exists(target) or self.exists(old):
            raise TransferError("xfer.menu.err.failed", reason=(done.stdout or "").strip()[:80])
        return target

    def mkdir(self, path: str) -> None:
        bare = self._inside(path)
        if self.exists(bare):
            raise TransferError("xfer.menu.err.exists")
        if self._sh(f"mkdir -- {shlex.quote(bare)}").returncode != 0 or not self.is_dir(bare):
            raise TransferError("xfer.menu.err.failed", reason=bare)

    def delete(self, paths: list[str]) -> None:
        """For good: the phone has no Recycle Bin the shell may use. The caller has asked the user first."""
        for p in paths:
            bare = self._inside(p)
            self._sh(f"rm -rf -- {shlex.quote(bare)}", timeout=120)
            if self.exists(bare):
                raise TransferError("xfer.menu.err.failed", reason=posixpath.basename(bare))

    def same(self, a: str, b: str) -> bool:
        return posixpath.normpath(a) == posixpath.normpath(b)

    def within(self, folder: str, path: str) -> bool:
        a, b = posixpath.normpath(folder), posixpath.normpath(path)
        return a == b or a.startswith(b.rstrip("/") + "/")

    def remove_empty_dir(self, path: str) -> bool:
        """Remove a folder only if it is empty now (True): `rmdir` refuses a folder that holds something (False)."""
        bare = self._inside(path)
        return self._sh(f"rmdir -- {shlex.quote(bare)}").returncode == 0 and not self.exists(bare)

    def info(self, path: str) -> Entry:
        done = self._sh(f"stat -L -c '%F|%s|%Y|%n' {shlex.quote(path)}")
        kind, _, rest = done.stdout.strip().partition("|")
        size, _, rest = rest.partition("|")
        mtime, _, _name = rest.partition("|")
        if done.returncode != 0 or not size.isdigit():
            raise TransferError("xfer.menu.err.failed", reason=path)
        return Entry(posixpath.basename(path.rstrip("/")) or path, kind == "directory", 0 if kind == "directory" else int(size), float(mtime or 0))


class _SyncRead:
    """A phone's file read through adb's sync service; what goes wrong is told in the user's words."""

    def __init__(self, serial: str, path: str):
        self._r = adb_sync.SyncReader(serial, path)

    def read(self, n: int) -> bytes:
        try:
            return self._r.read(n)
        except adb_sync.SyncError as exc:
            if exc.lost:
                raise TransferError("xfer.err.lost", reason=exc.reason[:80])
            raise TransferError("xfer.err.read", reason=exc.reason[:80])

    def close(self):
        self._r.close()

    def abort(self):
        self._r.abort()


class _SyncWrite:
    """A phone's file written through adb's sync service. close() returns when the phone holds the whole file."""

    def __init__(self, serial: str, path: str):
        self._w = adb_sync.SyncWriter(serial, path)

    def write(self, data: bytes):
        try:
            self._w.write(data)
        except adb_sync.SyncError as exc:
            raise TransferError("xfer.err.lost" if exc.lost else "xfer.err.write", reason="write" if exc.lost else exc.reason[:80])

    def close(self):
        try:
            self._w.close()
        except adb_sync.SyncError as exc:
            if exc.no_space:
                raise TransferError("xfer.err.space")
            raise TransferError("xfer.err.lost" if exc.lost else "xfer.err.write", reason="write" if exc.lost else exc.reason[:80])

    def abort(self):
        self._w.abort()


class _PhoneReader:
    def __init__(self, serial: str, path: str):
        self._p = adb.popen_raw(["exec-out", f"cat {shlex.quote(path)}"], serial, stdout=True)

    def read(self, n: int) -> bytes:
        return self._p.stdout.read(n)

    def close(self):
        """The file was read to its end (a read that stopped short is caught by the engine: it knows the size it must get)."""
        self._p.wait()

    def abort(self):
        try:
            self._p.kill()
        except OSError:
            pass


class _PhoneWriter:
    def __init__(self, serial: str, path: str):
        self._p = adb.popen_raw(["exec-in", f"cat > {shlex.quote(path)}"], serial, stdin=True)

    def write(self, data: bytes):
        try:
            self._p.stdin.write(data)
        except OSError:
            raise TransferError("xfer.err.lost", reason="write")

    def close(self):
        try:
            self._p.stdin.close()
        except OSError:
            pass
        self._p.wait()                                                # (exec-in gives no exit code: the engine's SHA-256 check says whether it all arrived)

    def abort(self):
        try:
            self._p.kill()
        except OSError:
            pass


def endpoint_for(key: str):
    return PcEndpoint() if key == PC else PhoneEndpoint(key)
