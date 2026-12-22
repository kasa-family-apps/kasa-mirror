# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How a window test ends. os._exit alone leaves the widgets that wait for deleteLater to Qt's own clean-up, which Windows runs while the libraries are being taken down: the deletion then
reaches PySide and Qt objects that are gone, and a test that passed everything ends with an access violation now and then. They are deleted here, while everything is still alive."""
import os
import sys


def leave(code: int):
    from PySide6.QtCore import QCoreApplication, QEvent
    if QCoreApplication.instance() is not None:
        for _ in range(5):                                   # (a deleted widget may leave another one waiting)
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    sys.stdout.flush()
    os._exit(code)
