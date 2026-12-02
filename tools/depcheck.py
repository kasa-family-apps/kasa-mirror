# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Dependency closure of an installed (or built) KASA Mirror folder: every DLL/PYD must find every DLL it imports either inside the folder or among
the Windows system libraries that exist on a plain Windows 10/11 install. A missing import is what makes a slimmed package fail to open on
another PC. Reads the PE import tables only; loads nothing.
Run: python tools/depcheck.py ["C:\\Program Files\\KASA Mirror"]"""
import os
import struct
import sys
from pathlib import Path

SYSTEM_DIRS = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"]
# libraries every Windows 10/11 has (system DLLs by name, plus the API-set forwarders); anything else must ship with the program
API_SET_PREFIXES = ("api-ms-win-", "ext-ms-win-")


def imports(path: Path) -> list[str]:
    data = path.read_bytes()
    if data[:2] != b"MZ":
        return []
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        return []
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    imp_rva = struct.unpack_from("<I", data, dd + 8)[0]
    if not imp_rva:
        return []
    secs = []
    sec_off = opt + opt_size
    for i in range(nsec):
        o = sec_off + i * 40
        vsize, vaddr, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
        secs.append((vaddr, max(vsize, rsize), raw))

    def rva(r):
        for va, size, raw in secs:
            if va <= r < va + size:
                return r - va + raw
        return None

    out = []
    o = rva(imp_rva)
    while o is not None:
        name_rva = struct.unpack_from("<I", data, o + 12)[0]
        if not name_rva:
            break
        n = rva(name_rva)
        out.append(data[n:data.index(b"\0", n)].decode("ascii", "replace"))
        o += 20
    return out


def main(folder: Path) -> int:
    present = {p.name.lower() for p in folder.rglob("*") if p.is_file()}
    system = {p.name.lower() for d in SYSTEM_DIRS for p in d.glob("*.dll")}
    missing: dict[str, set[str]] = {}
    checked = 0
    for p in list(folder.rglob("*.dll")) + list(folder.rglob("*.pyd")) + list(folder.rglob("*.exe")):
        checked += 1
        for dep in imports(p):
            d = dep.lower()
            if d in present or d in system or d.startswith(API_SET_PREFIXES):
                continue
            missing.setdefault(d, set()).add(p.name)
    print(f"{checked} binaries checked in {folder}")
    if missing:
        for dep, who in sorted(missing.items()):
            print(f"MISSING  {dep}   needed by: {', '.join(sorted(who))}")
        return 1
    print("every import is satisfied by the folder or by Windows itself")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Program Files\KASA Mirror")))
