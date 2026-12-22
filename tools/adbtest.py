# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""adb handling: lookup order, no dependence on scrcpy's copy, verified download from Google."""
import dataclasses
import io
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.devices import adb_download as adbfetch  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'OK    ' if ok else 'FAILED'} {name}  {detail}")


# Stand-in for a scrcpy/Genymobile folder that carries its own adb.exe (the app must never pick it up). Built in a
# temporary folder, so the test does not depend on what is installed on this PC.
_scrcpy_root = tempfile.mkdtemp(prefix="kasa_scrcpy_standin_")
scrcpy_dir = str(Path(_scrcpy_root) / "Packages" / "Genymobile.scrcpy_Test" / "scrcpy-win64-v0")
Path(scrcpy_dir).mkdir(parents=True)
Path(scrcpy_dir, "adb.exe").write_bytes(b"MZ")
check("stand-in scrcpy adb.exe created for the test", Path(scrcpy_dir, "adb.exe").is_file())

# The order of the places only: the stand-ins are two-byte files, so the version and signature check (its own tests: adbintegrationtest, adbsecuritytest) is answered here with yes.
real_usable, adb.is_usable = adb.is_usable, lambda path: True
with tempfile.TemporaryDirectory() as tmp:
    empty = {"LOCALAPPDATA": tmp, "PATH": ""}
    check("nothing installed -> not found", adb.find_adb(empty) is None)
    check("PATH that only holds scrcpy's folder -> ignored", adb.find_adb({"LOCALAPPDATA": tmp, "PATH": scrcpy_dir}) is None)
    clean = Path(tmp) / "tools"
    clean.mkdir()
    (clean / "adb.exe").write_bytes(b"MZ")
    check("PATH with a normal folder -> found", adb.find_adb({"LOCALAPPDATA": tmp, "PATH": f"{scrcpy_dir};{clean}"}) == str(clean / "adb.exe"))
    own = Path(tmp) / "KASA Mirror" / "platform-tools"
    own.mkdir(parents=True)
    (own / "adb.exe").write_bytes(b"MZ")
    check("copy KASA Mirror downloaded beats PATH", adb.find_adb({"LOCALAPPDATA": tmp, "PATH": str(clean)}) == str(own / "adb.exe"))
    override = Path(tmp) / "custom" / "adb.exe"
    override.parent.mkdir()
    override.write_bytes(b"MZ")
    check("KASA_MIRROR_ADB override wins", adb.find_adb({"LOCALAPPDATA": tmp, "PATH": str(clean), "KASA_MIRROR_ADB": str(override)}) == str(override))

adb.is_usable = real_usable
with tempfile.TemporaryDirectory() as tmp:
    fake = Path(tmp) / "adb.exe"
    fake.write_bytes(b"MZ")
    check("an unsigned stand-in is refused by the real check", adb.find_adb({"LOCALAPPDATA": tmp, "PATH": tmp}) is None)

real = adb.find_adb()
check("on this PC the app now uses", real is not None and "scrcpy" not in real.lower(), real)

# --- the catalogue and the verified download, straight from Google --------------------------------
info = adbfetch.fetch_catalogue()
check("catalogue read", info.revision.startswith("37") and info.url.startswith("https://dl.google.com/"),
      f"revision {info.revision}, {info.size} bytes, sha1 {info.sha1[:12]}…, url {info.url}")
check("SDK licence text came with it", "Android Software Development Kit License Agreement" in info.license_text,
      f"{len(info.license_text)} chars")

with tempfile.TemporaryDirectory() as tmp:
    seen = []
    path = adbfetch.install(info, folder=Path(tmp), progress=lambda d, t: seen.append(d))
    check("download + SHA-1 check + unpack", path.is_file(), f"{path} ({sum(1 for _ in path.parent.iterdir())} files)")
    check("progress was reported up to the full size", bool(seen) and seen[-1] == info.size, f"last {seen[-1]}")
    out = subprocess.run([str(path), "version"], capture_output=True, text=True).stdout.splitlines()[:2]
    check("downloaded adb runs", "Android Debug Bridge" in " ".join(out), " | ".join(out))
    check("the downloaded adb passes the check the program makes before it runs an adb (version and Google signature)", adb.is_usable(path))
    marker = (path.parent / "KASA-MIRROR-ACCEPTED.json").read_text(encoding="utf-8")
    check("acceptance record written", adbfetch.LICENSE_ID in marker)

# --- negative cases ---------------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    bad = dataclasses.replace(info, sha1="0" * 40)
    try:
        adbfetch.install(bad, folder=Path(tmp))
        check("wrong checksum is refused", False)
    except adbfetch.FetchError as e:
        check("wrong checksum is refused", not (Path(tmp) / "platform-tools").exists(), f"-> {e}")

with tempfile.TemporaryDirectory() as tmp:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("platform-tools/adb.exe", b"x")
        z.writestr("../escaped.txt", b"x")
    buf.seek(0)
    try:
        adbfetch._safe_extract(zipfile.ZipFile(buf), Path(tmp) / "target")
        check("zip with a path escaping the folder is refused", False)
    except adbfetch.FetchError as e:
        check("zip with a path escaping the folder is refused", not (Path(tmp) / "escaped.txt").exists(), f"-> {e}")

print("\nALL OK" if all(results) else f"\n{results.count(False)} FAILED")
