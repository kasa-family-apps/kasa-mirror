# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Grabs the phone's real screen at its full resolution, off the interface thread. The picture comes from the program's helper on the phone over the open connection; when it
is not to be had that way, from `adb exec-out screencap`. The PNG the phone made is handed on as it is, so that saving the whole screen needs no second compression."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from ...host import adb
from ...ports import tr


class ScreenGrabber(QObject):
    grabbed = Signal(object, str, object)        # QImage (or None), an error text, the phone's PNG bytes of that picture (or None)

    def grab(self, serial: str, helper=None):
        """`helper()`: the phone's picture over the open connection, or None."""
        def work():
            png = None
            try:
                png = helper() if helper is not None else None
                image = QImage.fromData(png, "PNG") if png else QImage()
            except Exception:
                image = QImage()
            if not image.isNull():
                self.grabbed.emit(image, "", png)
                return
            try:
                png = adb.screencap(serial)
                image = QImage.fromData(png, "PNG")
                error = "" if not image.isNull() else tr("capture.unreadable")
            except Exception as e:
                image, error = None, str(e)
            self.grabbed.emit(image, error, png if not error else None)

        threading.Thread(target=work, name="screencap", daemon=True).start()
