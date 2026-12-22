# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What an APK says about itself, read from the file with nothing but the standard library (APK-KURULUM-01): its package name, version, the oldest Android it runs on and, when the
manifest holds the name in plain words, the app's name. The manifest is Android's binary XML; only the string pool and the attributes of three elements are read. The APK is never
unpacked to disk and never run. A file that is not an APK, or whose manifest cannot be read, gives None (nothing is shown that was not verified)."""
from __future__ import annotations

import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

RES_STRING_POOL, RES_XML_START_ELEMENT = 0x0001, 0x0102
TYPE_STRING, TYPE_INT_DEC, TYPE_INT_HEX = 0x03, 0x10, 0x11
MAX_MANIFEST = 8 << 20


@dataclass(frozen=True)
class ApkInfo:
    path: str
    package: str
    version_name: str
    version_code: int
    min_sdk: int
    label: str                   # the app's name when the manifest holds it as plain text; "" otherwise
    size: int                    # bytes of the file


def _pool(data: bytes, at: int) -> list[str]:
    _t, header, _size, count, _styles, flags, strings_at, _styles_at = struct.unpack_from("<HHIIIIII", data, at)
    utf8 = bool(flags & (1 << 8))
    offsets = struct.unpack_from(f"<{count}I", data, at + header)
    out = []
    for off in offsets:
        p = at + strings_at + off
        if utf8:
            n = data[p]
            p += 1 + (1 if n & 0x80 else 0)                         # the length in characters (1 or 2 bytes), then the length in bytes
            b = data[p]
            p += 1
            if b & 0x80:
                b = ((b & 0x7F) << 8) | data[p]
                p += 1
            out.append(data[p:p + b].decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", data, p)[0]
            p += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", data, p)[0]
                p += 2
            out.append(data[p:p + 2 * n].decode("utf-16-le", "replace"))
    return out


def _attributes(data: bytes, pool: list[str]):
    """Yields (element name, {attribute name: value}) of every start element; a value is a str, an int or None (a reference or a kind that is not read)."""
    at = struct.unpack_from("<H", data, 2)[0]                       # the file header's size: the chunks follow
    while at + 8 <= len(data):
        kind, header, size = struct.unpack_from("<HHI", data, at)
        if size < 8:
            return
        if kind == RES_XML_START_ELEMENT:
            _line, _comment, _ns, name, _attr_at, attr_size, count, *_ = struct.unpack_from("<IIiiHHHHHH", data, at + 8)
            base = at + header
            attrs = {}
            for i in range(count):
                _ans, aname, raw, _vsize, _res0, vtype, vdata = struct.unpack_from("<iiiHBBI", data, base + i * 20)
                value = pool[raw] if raw >= 0 and vtype == TYPE_STRING and raw < len(pool) else (vdata if vtype in (TYPE_INT_DEC, TYPE_INT_HEX) else None)
                if vtype == TYPE_STRING and raw < 0 and vdata < len(pool):
                    value = pool[vdata]
                if 0 <= aname < len(pool):
                    attrs[pool[aname]] = value
            yield (pool[name] if 0 <= name < len(pool) else ""), attrs
        at += size


def read_apk(path: str) -> ApkInfo | None:
    try:
        p = Path(path)
        with zipfile.ZipFile(p) as z:
            info = z.getinfo("AndroidManifest.xml")
            if info.file_size > MAX_MANIFEST:
                return None
            data = z.read(info)
        if struct.unpack_from("<H", data, 0)[0] != 0x0003:
            return None
        # the string pool is the first chunk after the file header
        header = struct.unpack_from("<H", data, 2)[0]
        if struct.unpack_from("<H", data, header)[0] != RES_STRING_POOL:
            return None
        pool = _pool(data, header)
        package = version_name = label = ""
        version_code = min_sdk = 0
        for name, attrs in _attributes(data, pool):
            if name == "manifest":
                package = str(attrs.get("package") or "")
                version_name = str(attrs.get("versionName") or "")
                version_code = int(attrs.get("versionCode") or 0)
            elif name == "uses-sdk":
                min_sdk = int(attrs.get("minSdkVersion") or 0)
            elif name == "application":
                label = attrs.get("label") if isinstance(attrs.get("label"), str) else ""
        if not package:
            return None
        return ApkInfo(str(p), package, version_name, version_code, min_sdk, label or "", p.stat().st_size)
    except (OSError, KeyError, ValueError, struct.error, zipfile.BadZipFile, UnicodeError):
        return None
