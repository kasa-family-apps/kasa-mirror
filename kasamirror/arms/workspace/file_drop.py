# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A phone's picture as a place to drop files on (DOSYA-AKTARIMI-01): files from Windows Explorer or rows from the KASA Mirror file window. Nothing is copied here:
the tab only says "these files were dropped on this phone" and shows a soft highlight while they are over it. A mouse press and move on the picture stays what
it always was, a touch on the phone: a drop is a separate Windows drag session that starts outside the picture, so the two never mix."""
from __future__ import annotations

import json

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import QWidget

from ...ports import looks, FILES_MIME, tr


def dropped_files(md) -> tuple[str, list[str]] | None:
    """(where they come from: "pc" or a phone's serial, their paths) when the drag carries files we can copy; None otherwise."""
    if md.hasFormat(FILES_MIME):
        try:
            info = json.loads(bytes(md.data(FILES_MIME)).decode("utf-8"))
            paths = [p for p in info["paths"] if isinstance(p, str)]
            return (str(info["key"]), paths) if paths else None
        except (ValueError, KeyError, TypeError):
            return None
    if md.hasUrls():
        paths = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
        return ("pc", paths) if paths else None
    return None


def veil_text(md, name: str) -> str:
    """The line of the highlight while files are held over a phone: for ONE .apk from this computer it says the app would be installed (the window asks first, and offers the plain copy);
    for everything else it is the ordinary file copy line, unchanged."""
    got = dropped_files(md)
    if got is not None and got[0] == "pc" and len(got[1]) == 1 and str(got[1][0]).lower().endswith(".apk"):
        return tr("apk.drop_here", name=name)
    return tr("xfer.drop_here", name=name)


class DropVeil(QWidget):
    """The highlight over a phone while files are held above it: a soft tint, a frame in the highlight colour and a line saying where they would go."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self._text = ""
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.hide()

    def show_for(self, text: str, area):
        self._text = text
        self.setGeometry(area)
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        tint = QColor(accent)
        tint.setAlpha(46)
        p.setBrush(tint)
        pen = QColor(accent)
        pen.setAlpha(230)
        p.setPen(pen)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        p.drawRoundedRect(r, looks.radius(10), looks.radius(10))
        if self._text:
            fm = QFontMetrics(self.font())
            text = fm.elidedText(self._text, Qt.TextElideMode.ElideRight, int(r.width()) - 40)
            box = QRectF(0, 0, fm.horizontalAdvance(text) + 28, fm.height() + 16)
            box.moveCenter(r.center())
            face = self.palette().color(QPalette.ColorRole.Window)
            face.setAlpha(225)
            p.setBrush(face)
            p.drawRoundedRect(box, looks.radius(8), looks.radius(8))
            p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
            p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)
