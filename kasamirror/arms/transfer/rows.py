# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What a pane knows about each entry of the folder it shows, written once and handed to whichever view is in front: the shown name, the kind (for the drawn icon), the type
text, size and dates as text, and the values a column sorts by. Nothing here draws or reads files."""
from __future__ import annotations

import posixpath
import time
from dataclasses import dataclass, field
from functools import lru_cache

from ...ports import tr
from . import look
from .format import human_size


@dataclass
class RowData:
    path: str
    name: str                 # as shown (a storage place of the top list shows its own translated name)
    is_dir: bool
    kind: str                 # look.category: dir, image, video, audio, doc, archive, apk, file
    ext: str                  # lower case, no dot
    size: int
    mtime: float
    ctime: float
    atime: float
    type_text: str
    sort: dict = field(default_factory=dict)       # column key -> value that column sorts by

    def date_text(self, which: str = "mtime") -> str:
        value = getattr(self, which)
        return _minute_text(int(value) // 60) if value else ""

    def size_text(self) -> str:
        return "" if self.is_dir else human_size(self.size)


@lru_cache(maxsize=8192)
def _minute_text(minute: int) -> str:
    """"2026-11-28 19:55" of a minute: the files of a folder share minutes, so the text is made once per minute."""
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(minute * 60))


def type_text(kind: str, ext: str) -> str:
    """"Image · JPG", "Folder", "File · XYZ": the kind in the language in use, then the extension."""
    base = tr(f"xfer.type.{kind}")
    return f"{base} · {ext.upper()}" if ext and kind != "dir" else base


def build(entries, endpoint, folder: str) -> list[RowData]:
    out = []
    for e in entries:
        kind = look.category(e.name, e.is_dir)
        ext = "" if e.is_dir else posixpath.splitext(e.name.lower())[1].lstrip(".")
        shown = (tr(e.label_key) + (f" ({e.label})" if e.label else "")) if e.label_key else (e.label or e.name)
        size = 0 if e.is_dir else e.size
        text = type_text(kind, ext)
        out.append(RowData(endpoint.join(folder, e.name), shown, e.is_dir, kind, ext, size, e.mtime, getattr(e, "ctime", 0.0), getattr(e, "atime", 0.0), text,
                           {"name": e.name.lower(), "date": e.mtime, "size": size, "type": text.lower(), "created": getattr(e, "ctime", 0.0), "accessed": getattr(e, "atime", 0.0)}))
    return out
