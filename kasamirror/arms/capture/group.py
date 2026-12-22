# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One screenshot of all mirrored phones side by side: each phone's own screen at its real resolution (as a single screenshot takes it), put together, then delivered
like any screenshot (clipboard and file). A phone that gives no picture is left out and said."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage, QTransform

from ...host import picture_row
from ...ports import tr
from .delivery import deliver
from .screencap import ScreenGrabber

NAME = "KASA_Mirror"


class GroupShot(QObject):
    message = Signal(str)

    def __init__(self):
        super().__init__()
        self._busy = False
        self._waiting: dict = {}
        self._got: list = []
        self._grabbers: list = []
        self.last_path = ""

    @property
    def busy(self) -> bool:
        return self._busy

    def take(self, phones: list) -> None:
        """`phones`: [(serial, helper or None, rotation())] in the order they stand in the picture."""
        if self._busy or not phones:
            return
        self._busy = True
        self._got = [None] * len(phones)
        self._waiting = {}
        self._grabbers = []
        self.message.emit(tr("capture.taking"))
        for n, (serial, helper, rotation) in enumerate(phones):
            grabber = ScreenGrabber()
            grabber.grabbed.connect(lambda image, error, _png=None, i=n, turn=rotation: self._one(i, image, error, turn))
            self._grabbers.append(grabber)
            self._waiting[n] = serial
        for n, (serial, helper, _rotation) in enumerate(phones):
            self._grabbers[n].grab(serial, helper)

    def _one(self, n: int, image: "QImage | None", error: str, rotation) -> None:
        if n not in self._waiting:
            return
        del self._waiting[n]
        if image is not None and not image.isNull():
            turn = rotation()
            self._got[n] = image.transformed(QTransform().rotate(turn)) if turn else image
        if self._waiting:
            return
        pictures = [i for i in self._got if i is not None]
        self._busy = False
        if not pictures:
            self.message.emit(tr("capture.failed", error=error))
            return
        result = deliver(picture_row.row(pictures), NAME)
        self.last_path = str(result.path) if result.path is not None else ""
        missing = len(self._got) - len(pictures)
        self.message.emit(result.message + (f"  {tr('group.missing', count=missing)}" if missing else ""))
