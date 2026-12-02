# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Dragging rows out of a file view and dropping rows or Windows files onto it: the same for the Details table and the icon views. It only ever offers a COPY (nothing is moved
or removed at the source). A view that mixes this in has `pane_key`, a `dropped` signal (source key, paths, folder dropped on), `selectedItems()` and `itemAt()`."""
from __future__ import annotations

import json

from PySide6.QtCore import QMimeData, QPoint, QRectF, QUrl, Qt
from PySide6.QtGui import QDrag, QFontMetrics, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QAbstractItemView

from ...ports import looks, FILES_MIME as MIME
from .endpoints import PC

ROLE_PATH, ROLE_DIR = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1


def item_name(item) -> str:
    return item.text(0) if hasattr(item, "columnCount") else item.text()


def item_icon(item):
    return item.icon(0) if hasattr(item, "columnCount") else item.icon()


class FilesDragDrop:
    drag_allowed = True                   # False where a view only shows (the folder chooser): nothing is dragged out of it or dropped on it

    def apply_drag_settings(self) -> None:
        """The view starts a drag of the picked rows and takes a drop. Qt switches this off by itself when a list's movement or view mode is set (a list whose items stay put
        is taken to need no drag and drop), so it is applied after every such call."""
        on = self.drag_allowed
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop if on else QAbstractItemView.DragDropMode.NoDragDrop)
        self.setDragEnabled(on)
        self.setAcceptDrops(on)
        self.viewport().setAcceptDrops(on)
        self.setDropIndicatorShown(on)

    def mimeData(self, items):                                      # noqa: N802 (Qt name)
        data = QMimeData()
        paths = [i.data(0, ROLE_PATH) if hasattr(i, "columnCount") else i.data(ROLE_PATH) for i in items]
        data.setData(MIME, json.dumps({"key": self.pane_key, "paths": paths}).encode("utf-8"))
        if self.pane_key == PC:
            data.setUrls([QUrl.fromLocalFile(p) for p in paths])      # Windows Explorer takes files of this computer straight from here (a phone's files cannot be handed over that way)
        return data

    def mimeTypes(self):                                            # noqa: N802
        return [MIME, "text/uri-list"]

    def startDrag(self, actions):                                   # noqa: N802
        items = self.selectedItems()
        if not items:
            return
        drag = QDrag(self)
        drag.setMimeData(self.mimeData(items))
        card = self._card(items)
        drag.setPixmap(card)
        drag.setHotSpot(QPoint(16, card.height() // 2))
        drag.exec(Qt.DropAction.CopyAction, Qt.DropAction.CopyAction)       # only ever a copy: nothing is moved or removed at the source

    def _card(self, items) -> QPixmap:
        """The preview that travels with the mouse: the first name with its icon and, when there are more, how many. Drawn once from names only (no pictures are read)."""
        names = [item_name(i) for i in items]
        fm = QFontMetrics(self.font())
        label = fm.elidedText(names[0], Qt.TextElideMode.ElideMiddle, 220)
        extra = f"+{len(names) - 1}" if len(names) > 1 else ""
        w = 16 + 22 + fm.horizontalAdvance(label) + (fm.horizontalAdvance(extra) + 20 if extra else 0) + 14
        h = max(34, fm.height() + 14)
        pm = QPixmap(w, h)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        face = self.palette().color(QPalette.ColorRole.Window)
        face.setAlpha(235)
        p.setBrush(face)
        p.setPen(self.palette().color(QPalette.ColorRole.Highlight))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), looks.radius(8), looks.radius(8))
        p.drawPixmap(10, (h - 18) // 2, item_icon(items[0]).pixmap(18, 18))
        p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        p.drawText(QRectF(34, 0, w - 40, h), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), label)
        if extra:
            badge = QRectF(w - fm.horizontalAdvance(extra) - 22, (h - 20) / 2, fm.horizontalAdvance(extra) + 14, 20)
            p.setBrush(self.palette().color(QPalette.ColorRole.Highlight))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(badge, looks.radius(10), looks.radius(10))
            p.setPen(self.palette().color(QPalette.ColorRole.HighlightedText))
            p.drawText(badge, int(Qt.AlignmentFlag.AlignCenter), extra)
        p.end()
        return pm

    def _mark(self, on: bool):
        if self.property("dropping") != on:
            self.setProperty("dropping", on)
            self.style().unpolish(self)
            self.style().polish(self)

    def _accepts(self, md) -> bool:
        return md.hasFormat(MIME) or md.hasUrls()

    def dragEnterEvent(self, e):                                    # noqa: N802
        if self._accepts(e.mimeData()):
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
            self._mark(True)                                          # the side that would take the files is framed softly
        else:
            e.ignore()

    def dragMoveEvent(self, e):                                     # noqa: N802
        if self._accepts(e.mimeData()):
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):                                    # noqa: N802
        self._mark(False)

    def dropEvent(self, e):                                         # noqa: N802
        self._mark(False)
        md = e.mimeData()
        target = self.itemAt(e.position().toPoint())
        is_dir = target is not None and bool((target.data(0, ROLE_DIR) if hasattr(target, "columnCount") else target.data(ROLE_DIR)))
        folder = (target.data(0, ROLE_PATH) if hasattr(target, "columnCount") else target.data(ROLE_PATH)) if is_dir else ""
        if md.hasFormat(MIME):
            info = json.loads(bytes(md.data(MIME)).decode("utf-8"))
            if info["key"] == self.pane_key and not folder:
                e.ignore()                                              # dropped on the folder it came from: nothing to do
                return
            self.dropped.emit(info["key"], info["paths"], folder)
        elif md.hasUrls():
            paths = [u.toLocalFile() for u in md.urls() if u.isLocalFile()]
            if paths:
                self.dropped.emit(PC, paths, folder)
        e.setDropAction(Qt.DropAction.CopyAction)
        e.accept()
