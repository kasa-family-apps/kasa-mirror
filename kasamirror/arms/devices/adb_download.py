# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Downloads Google's Android Platform-Tools (adb) from Google's own servers.

adb is covered by the Android SDK License Agreement, which does not allow redistributing it, so KASA
Mirror does not ship it. Instead, with the user's acceptance of that licence, it fetches the package
Google lists in its public SDK catalogue and checks the SHA-1 the catalogue gives for it.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ...host import adb, authenticode, winhttp
from ...ports import tr

BASE_URL = "https://dl.google.com/android/repository/"
CATALOGUE_URL = BASE_URL + "repository2-3.xml"
LICENSE_ID = "android-sdk-license"
LICENSE_PAGE = "https://developer.android.com/studio/terms"
HOST_OS = "windows"


class FetchError(Exception):
    pass


@dataclass(frozen=True)
class PlatformTools:
    revision: str
    url: str
    size: int
    sha1: str
    license_text: str


def _local(element) -> str:
    return element.tag.split("}")[-1]


def read_catalogue(raw: bytes) -> PlatformTools:
    root = ET.fromstring(raw)
    license_text = next(((e.text or "").strip() for e in root
                         if _local(e) == "license" and e.get("id") == LICENSE_ID), "")
    for package in root:
        if _local(package) != "remotePackage" or package.get("path") != "platform-tools":
            continue
        revision = next(c for c in package if _local(c) == "revision")
        rev = ".".join((next((x.text for x in revision if _local(x) == part), "0") or "0")
                       for part in ("major", "minor", "micro"))
        for archive in next(c for c in package if _local(c) == "archives"):
            if [c.text for c in archive if _local(c) == "host-os"] != [HOST_OS]:
                continue
            complete = next(c for c in archive if _local(c) == "complete")
            fields = {_local(c): c for c in complete}
            name = fields["url"].text.strip()
            address = BASE_URL + name
            size = int(fields["size"].text)
            checksum = fields["checksum"].text.strip().lower()
            if not PLATFORM_TOOLS_FILE.match(name) or not is_official_address(address):
                raise FetchError(tr("err.catalog_read", error="the catalogue names an address that is not Google's download address"))
            if not 0 < size <= DOWNLOAD_MAX_BYTES or not re.fullmatch(r"[0-9a-f]{40}", checksum) or fields["checksum"].get("type") != "sha1":
                raise FetchError(tr("err.catalog_read", error="the size or the checksum in the catalogue is not usable"))
            return PlatformTools(rev, address, size, checksum, license_text)
    raise FetchError(tr("err.catalog_none"))


CATALOGUE_MAX_BYTES = 8 << 20                   # the catalogue is a few hundred kilobytes
CATALOGUE_TOTAL_SECONDS = 45                    # the whole reading of the catalogue, whatever the phases add up to
DOWNLOAD_TOTAL_SECONDS = 900                    # the whole download (a slow line still finishes; a stalled one ends)
DOWNLOAD_MAX_BYTES = 256 << 20                  # an upper bound; the real limit is the size the catalogue promises
ALLOWED_HOST = "dl.google.com"
ALLOWED_PATH = re.compile(r"^/android/repository/[A-Za-z0-9._-]+\.(?:xml|zip)$")
PLATFORM_TOOLS_FILE = re.compile(r"^platform-tools_r[0-9][0-9.]*-win\.zip$")
SIGNER = "Google LLC"                           # the publisher of adb.exe and its two DLLs (Authenticode)
SIGNED_FILES = ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll")
# the limits of what an archive may unpack to (the real archive: 14 files, about 18 MB)
MAX_ENTRIES = 200
MAX_FILE_BYTES = 120 << 20
MAX_TOTAL_BYTES = 200 << 20


def is_official_address(address: str) -> bool:
    """Only Google's own download host: https, host dl.google.com, the default port 443 (an explicit other port is refused), no user name, no query, and a plain file path under
    /android/repository/. Used for the first address, for the address in the catalogue and for EVERY redirect."""
    try:
        parts = urlsplit(address)
        port = parts.port
    except ValueError:
        return False
    return (parts.scheme == "https" and (parts.hostname or "").lower() == ALLOWED_HOST and port in (None, 443) and "@" not in parts.netloc
            and not parts.query and not parts.fragment and ";" not in parts.path and bool(ALLOWED_PATH.match(parts.path)) and ".." not in parts.path)


class _HashingSink:
    """What the download is written to: the file, and the SHA-1 the catalogue promises is computed on the way."""

    def __init__(self, out, digest):
        self._out, self._digest = out, digest

    def write(self, data: bytes):
        self._out.write(data)
        self._digest.update(data)


def fetch_catalogue(timeout: float = 30) -> PlatformTools:
    try:
        return read_catalogue(winhttp.fetch(CATALOGUE_URL, timeout=timeout, total_timeout=CATALOGUE_TOTAL_SECONDS, max_bytes=CATALOGUE_MAX_BYTES, accept_redirect=is_official_address).data)
    except (OSError, ET.ParseError) as e:
        raise FetchError(tr("err.catalog_read", error=e)) from e


def _unsafe(path: str):
    return FetchError(tr("err.unsafe_path", path=path))


def _safe_extract(archive: zipfile.ZipFile, target: Path):
    """Unpacks only a platform-tools folder, with limits on the number of entries and on the sizes (declared AND really written: an archive that lies about its sizes is stopped),
    and never anything outside the target: no absolute or drive paths, no '..', no alternate data streams, no symbolic links."""
    infos = archive.infolist()
    if len(infos) > MAX_ENTRIES:
        raise FetchError(tr("err.download", error=f"the archive holds more than {MAX_ENTRIES} entries"))
    if sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
        raise FetchError(tr("err.download", error="the archive would unpack to more than the allowed size"))
    root = target.resolve()
    total = 0
    for member in infos:
        name = member.filename
        if (not (name == "platform-tools/" or name.startswith("platform-tools/")) or "\\" in name or ":" in name or name.startswith("/") or ".." in name.split("/")
                or "" in name.rstrip("/").split("/")):
            raise _unsafe(name)
        if stat.S_ISLNK(member.external_attr >> 16):
            raise _unsafe(name)
        destination = (target / name).resolve()
        if root != destination and root not in destination.parents:
            raise _unsafe(name)
        if member.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            continue
        if member.file_size > MAX_FILE_BYTES:
            raise FetchError(tr("err.download", error=f"{name} is larger than allowed"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with archive.open(member) as source, destination.open("wb") as out:
            while chunk := source.read(1 << 16):
                written += len(chunk)
                total += len(chunk)
                if written > member.file_size or written > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
                    raise FetchError(tr("err.download", error=f"{name} unpacks to more than it declares or than is allowed"))
                out.write(chunk)
        if written != member.file_size:
            raise FetchError(tr("err.download", error=f"{name} is incomplete"))


def verify_platform_tools(folder: Path):
    """The new copy is checked completely BEFORE it can replace anything: adb.exe is there, adb.exe and the two DLLs carry a valid Google LLC signature (Windows' Authenticode check,
    revocation included), and adb.exe starts and reports its version. Raises FetchError."""
    adb_exe = folder / "adb.exe"
    if not adb_exe.is_file():
        raise FetchError(tr("err.no_adb"))
    try:
        for name in SIGNED_FILES:
            if (folder / name).is_file():
                authenticode.require_signed_by(folder / name, SIGNER)
    except OSError as e:
        raise FetchError(tr("err.download", error=e)) from e
    try:
        out = subprocess.run([str(adb_exe), "version"], capture_output=True, text=True, timeout=20, cwd=str(folder), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        raise FetchError(tr("err.download", error=f"the new adb.exe does not start: {e}")) from e
    if out.returncode != 0 or "Android Debug Bridge version" not in out.stdout:
        raise FetchError(tr("err.download", error="the new adb.exe did not report its version"))


def _replace_install(folder: Path, unpacked: Path, info: PlatformTools, verify):
    """Puts the verified new copy in place. The old working copy is only RENAMED aside (never deleted) until the new one is in place and checked again; if anything fails, the new
    copy is removed and the old one is renamed back, so a failed update leaves the working adb exactly as it was."""
    target = folder / "platform-tools"
    backup = folder / f"platform-tools.old-{os.getpid()}"
    if backup.exists():
        shutil.rmtree(backup, ignore_errors=True)
    had_old = target.exists()
    try:
        if had_old:
            os.replace(target, backup)                                                      # fails when the old adb is in use: nothing has changed yet
    except OSError as e:
        raise FetchError(tr("err.download", error=f"the adb that is installed now cannot be replaced (is it in use?): {e}")) from e
    try:
        os.replace(unpacked, target)
        verify(target)
        (target / "KASA-MIRROR-ACCEPTED.json").write_text(json.dumps({
            "license": LICENSE_ID, "terms": LICENSE_PAGE, "revision": info.revision, "sha1": info.sha1, "signer": SIGNER,
            "accepted_at_utc": datetime.now(timezone.utc).isoformat()}, indent=2), encoding="utf-8")
        # The uninstaller can remove exactly the installed files that still match this record.
        manifest = ["[KASA Mirror]", "format=1", "[Files]"]
        for path in sorted(target.iterdir()):
            if path.is_file() and re.fullmatch(r"[A-Za-z0-9_.-]+", path.name):
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                manifest.append(f"{path.name}={digest}")
        (target / "KASA-MIRROR-FILES.ini").write_text("\n".join(manifest) + "\n", encoding="ascii")
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        if had_old and backup.exists():
            os.replace(backup, target)                                                       # the old working copy comes back
        raise
    if had_old:
        shutil.rmtree(backup, ignore_errors=True)


def install_archive(archive_path: Path, info: PlatformTools, folder: Path, verify=None):
    """From a downloaded archive to a working platform-tools folder (everything after the download, so that it can be tested without the Internet): the size and the SHA-1 of the
    catalogue, a safe unpack with limits, the complete check of the new copy, then the replacement with a way back."""
    verify = verify or verify_platform_tools
    size = archive_path.stat().st_size
    if size != info.size:
        raise FetchError(tr("err.download", error=f"the size of the file ({size} bytes) is not the size in Google's catalogue ({info.size} bytes)"))
    digest = hashlib.sha1()
    with archive_path.open("rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    if digest.hexdigest() != info.sha1:
        raise FetchError(tr("err.checksum"))                                                  # (the catalogue offers SHA-1 only: this shows the file arrived as Google's server has it, it is not a second, independent source)
    staging = folder / f".platform-tools.new-{os.getpid()}"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    try:
        try:
            with zipfile.ZipFile(archive_path) as zf:
                _safe_extract(zf, staging)
        except zipfile.BadZipFile as e:
            raise FetchError(tr("err.download", error=f"the archive is damaged: {e}")) from e
        unpacked = staging / "platform-tools"
        if not (unpacked / "adb.exe").is_file():
            raise FetchError(tr("err.no_adb"))
        verify(unpacked)
        _replace_install(folder, unpacked, info, verify)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    adb.reset_adb_cache()
    return folder / "platform-tools" / "adb.exe"


def install(info: PlatformTools, folder: Path | None = None, progress=None, verify=None) -> Path:
    """Download, verify and unpack. Returns the path of adb.exe. progress(done_bytes, total_bytes). The address must be Google's (checked again here), every redirect too, the answer may
    not be larger than the size in the catalogue and must be exactly that size."""
    folder = folder or adb.app_adb_dir().parent
    folder.mkdir(parents=True, exist_ok=True)
    if not is_official_address(info.url) or not 0 < info.size <= DOWNLOAD_MAX_BYTES:
        raise FetchError(tr("err.download", error="the download address is not Google's download address"))
    # inside the app's own data folder, so that removing the app removes even what a stopped download left (Setup's uninstaller, or Windows for a Store copy)
    with tempfile.TemporaryDirectory(prefix=".adb-download-", dir=folder) as scratch:
        archive_path = Path(scratch) / "platform-tools.zip"
        try:
            with archive_path.open("wb") as out:
                response = winhttp.fetch(info.url, timeout=60, total_timeout=DOWNLOAD_TOTAL_SECONDS, max_bytes=info.size, sink=out, accept_redirect=is_official_address,
                                         progress=(lambda done, _total: progress(done, info.size)) if progress else None)
        except OSError as e:
            raise FetchError(tr("err.download", error=e)) from e
        announced = response.headers.get("content-length")
        if announced is not None and announced.isdigit() and int(announced) != info.size:
            raise FetchError(tr("err.download", error=f"the server announced {announced} bytes, the catalogue says {info.size}"))
        return install_archive(archive_path, info, folder, verify)
