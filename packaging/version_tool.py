# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The one place the version number lives: kasamirror/__init__.py (__version__ = "X.Y.Z").

Everything else that carries a version is derived from it:
  - the Windows file properties of KASA Mirror.exe      packaging/version_info.txt   (written by --write)
  - the Setup and the Add/Remove Programs entry         packaging/installer.iss      (the build passes /DAppVersion=<this number>)
  - the installer's information pages                   packaging/KULLANIM.txt, packaging/kullanim/*.txt (first line, written by --write)
  - the MSIX package identity                           X.Y.Z.0                      (--msix; Microsoft Store packages use four numbers and
                                                                                       reserve the last one for the Store, so it is always 0)

  py packaging/version_tool.py            print the version
  py packaging/version_tool.py --msix     print the four-part MSIX version
  py packaging/version_tool.py --write    rewrite the derived files from the version
  py packaging/version_tool.py --check    exit 1 when a derived file disagrees (nothing is changed)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "packaging"
PLAIN = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def version() -> str:
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', (ROOT / "kasamirror" / "__init__.py").read_text(encoding="utf-8"), re.M)
    if not m or not PLAIN.match(m.group(1)):
        raise SystemExit("kasamirror/__init__.py: __version__ must be three plain numbers, like 1.0.0")
    return m.group(1)


def msix_version(v: str | None = None) -> str:
    major, minor, patch = (int(x) for x in PLAIN.match(v or version()).groups())
    if major < 1 or max(major, minor, patch) > 65535:
        raise SystemExit("MSIX needs a major version of at least 1 and numbers up to 65535")
    return f"{major}.{minor}.{patch}.0"


def _info_files() -> list[Path]:
    return [PKG / "KULLANIM.txt"] + sorted((PKG / "kullanim").glob("*.txt"))


def _read(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    return (raw[3:] if bom else raw).decode("utf-8"), bom


def _write(p: Path, text: str, bom: bool) -> None:
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))


def _version_info(text: str, v: str) -> str:
    four = ", ".join(v.split(".") + ["0"])
    text = re.sub(r"filevers=\([^)]*\)", f"filevers=({four})", text)
    text = re.sub(r"prodvers=\([^)]*\)", f"prodvers=({four})", text)
    return re.sub(r"(StringStruct\('(?:FileVersion|ProductVersion)', ')[^']*(')", rf"\g<1>{v}\g<2>", text)


def _first_line(text: str, v: str) -> str:
    return re.sub(r"^KASA Mirror \d+\.\d+\.\d+", f"KASA Mirror {v}", text, count=1)


def _iss(text: str, v: str) -> str:
    return re.sub(r'(#define AppVersion ")[^"]*(")', rf"\g<1>{v}\g<2>", text, count=1)


def _msix(text: str, v: str) -> str:
    return re.sub(r"(\[string\]\$Version = ')[^']*(')", rf"\g<1>{msix_version(v)}\g<2>", text, count=1)


def targets(v: str):
    yield PKG / "version_info.txt", lambda t: _version_info(t, v)
    yield PKG / "installer.iss", lambda t: _iss(t, v)
    yield PKG / "msix" / "build_msix.ps1", lambda t: _msix(t, v)
    for p in _info_files():
        yield p, lambda t: _first_line(t, v)


def main(argv: list[str]) -> int:
    v = version()
    if "--msix" in argv:
        print(msix_version(v))
        return 0
    if "--write" in argv or "--check" in argv:
        bad = []
        for p, fn in targets(v):
            text, bom = _read(p)
            new = fn(text)
            if new != text:
                bad.append(p.relative_to(ROOT).as_posix())
                if "--write" in argv:
                    _write(p, new, bom)
        if "--check" in argv:
            for name in bad:
                print("differs from __version__:", name)
            return 1 if bad else 0
        print(f"version {v}: {len(bad)} file(s) updated")
        return 0
    print(v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
