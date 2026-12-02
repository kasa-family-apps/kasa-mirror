# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Keeps the pictures the program draws for itself (the theme textures), so that each is drawn once and only read at the next start."""
from __future__ import annotations

import os
from typing import Callable

from PySide6.QtCore import qVersion
from PySide6.QtGui import QImage

from . import userdata


def folder():
    return userdata.data_dir() / "cache" / "textures"


def kept(name: str, recipe: int, width: int, height: int, draw: Callable[[], QImage]) -> QImage:
    """The picture `name` as `draw` makes it. It is read from the program's own cache folder when it was kept by the same `recipe` (the drawer's number, raised whenever the
    drawing changes) and the same Qt; else it is drawn, kept (losslessly: the very same pixels come back) and earlier versions of it are removed. A cache that cannot be
    read or written costs only the drawing."""
    path = folder() / f"{name}-r{recipe}-qt{qVersion()}.png"
    picture = QImage(str(path))
    if not picture.isNull() and picture.width() == width and picture.height() == height:
        return picture.convertToFormat(QImage.Format.Format_RGB32)
    picture = draw()
    partial = path.with_name(f"{path.name}.{os.getpid()}.partial")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if picture.save(str(partial), "PNG", 80):           # light compression: written in a fifth of the time for a slightly larger file
            os.replace(partial, path)                       # whole or not at all
        for old in path.parent.glob(f"{name}-r*"):
            if old != path:
                old.unlink()
    except OSError:
        pass
    return picture
