# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The seven icon-style views of a file pane (DOSYA-GORUNUM-01): extra large, large and medium icons (picture above the name), small icons (rows of small cells), list (columns of
names), tiles (picture, name, type and size), content (one wide row each with name, date, size and type). One widget, set up by `configure(mode)`; the rows are the same
items the Details table has (same data, same drag and drop). It only shows items: reading pictures is thumbs.py, deciding what to show is the pane."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QAbstractItemView, QApplication, QListView, QListWidget, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolTip

from ...ports import looks
from .dragdrop import FilesDragDrop
from .endpoints import PC
from .viewmodes import Mode

ROLE_PATH, ROLE_DIR, ROLE_KIND = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1, Qt.ItemDataRole.UserRole + 2
ROLE_L2, ROLE_L3 = Qt.ItemDataRole.UserRole + 11, Qt.ItemDataRole.UserRole + 12      # the second and third line of tiles and content rows


class CellDelegate(QStyledItemDelegate):
    """Draws the way the style does, but every item is exactly one cell of the view: the highlight of a picked item is the cell, never taller or wider than the row it sits in
    (the style's own size would add the style sheet's padding to the icon and the text and run into the next row)."""

    def __init__(self, view: "IconList"):
        super().__init__(view)
        self._view = view

    def sizeHint(self, option, index):                                  # noqa: N802
        return self._view.cell()


class RichDelegate(QStyledItemDelegate):
    """Tiles and content rows: the picture on one side, the name above and one or two lines of facts under it. The facts are muted; a line that does not fit is cut at the cell's edge."""

    def __init__(self, view: "IconList"):
        super().__init__(view)
        self._view = view

    def sizeHint(self, option, index):                                  # noqa: N802
        return self._view.cell()

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        opt.text = ""
        opt.icon = QIcon()
        widget = opt.widget
        style = widget.style() if widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)          # the hover and selection background only
        mode = self._view.mode
        r = option.rect.adjusted(4, 2, -4, -2)
        size = min(mode.icon, r.height())
        icon_rect = style.visualRect(opt.direction, option.rect, QRect(r.left(), r.top() + (r.height() - size) // 2, size, size))
        if isinstance(icon, QIcon):
            icon.paint(painter, icon_rect)
        text_left = r.left() + size + 8
        text_rect = style.visualRect(opt.direction, option.rect, QRect(text_left, r.top(), max(10, r.right() - text_left + 1), r.height()))
        main = option.palette.color(QPalette.ColorRole.Text)              # the style sheet paints a picked item with a soft background that keeps the ordinary text colour
        muted = option.palette.color(QPalette.ColorRole.PlaceholderText)
        if looks.mechanical and option.state & QStyle.StateFlag.State_Selected:          # that theme lays a picked item on the solid accent
            main = muted = option.palette.color(QPalette.ColorRole.HighlightedText)
        fm = option.fontMetrics
        lines = [(str(index.data(Qt.ItemDataRole.DisplayRole) or ""), main)]
        if mode.lines >= 2:
            lines.append((str(index.data(ROLE_L2) or ""), muted))
        if mode.lines >= 3:
            lines.append((str(index.data(ROLE_L3) or ""), muted))
        lines = [(t, c) for t, c in lines if t]
        total = len(lines) * fm.height()
        y = text_rect.top() + (text_rect.height() - total) // 2
        align = Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignRight if opt.direction == Qt.LayoutDirection.RightToLeft else Qt.AlignmentFlag.AlignLeft)
        painter.save()
        for text, color in lines:
            painter.setPen(color)
            painter.drawText(QRect(text_rect.left(), y, text_rect.width(), fm.height()), int(align), fm.elidedText(text, Qt.TextElideMode.ElideRight, text_rect.width()))
            y += fm.height()
        painter.restore()


class IconList(FilesDragDrop, QListWidget):
    dropped = Signal(str, list, str)          # where the files come from ("pc" or a serial), their paths, the folder they were dropped on ("" = the folder shown)

    def __init__(self):
        super().__init__()
        self.pane_key = PC
        self.mode: Mode | None = None
        self._rich = RichDelegate(self)
        self._plain = CellDelegate(self)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setMovement(QListView.Movement.Static)                  # items never wander about: a drag means "copy these"
        self.apply_drag_settings()                                   # (after the movement: setting it switches drag and drop off)
        self.setUniformItemSizes(True)
        self.setProperty("dropping", False)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tip_for = None                                          # path -> the balloon text of that row (made when the mouse rests on it, not for every row)

    def viewportEvent(self, event):                                  # noqa: N802
        if event.type() == QEvent.Type.ToolTip and self.tip_for is not None:
            item = self.itemAt(event.pos())
            if item is not None:
                QToolTip.showText(event.globalPos(), self.tip_for(item.data(ROLE_PATH)), self)
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)

    def cell(self) -> QSize:
        """The size of one cell: the view's base size, grown with the text size Windows is set to (a larger text needs taller and wider cells, in every language)."""
        mode = self.mode
        fh = self.fontMetrics().height()
        scale = max(1.0, fh / 16.0)
        width = round(mode.cell[0] * scale) if mode.cell[0] else max(160, self.viewport().width() - 4)
        if mode.layout == "grid":
            height = max(mode.cell[1], mode.icon + 2 * fh + 16)
        elif mode.layout in ("rows",) or mode.key == "tiles":
            height = max(mode.cell[1], mode.lines * fh + 12, mode.icon + 8)
        else:
            height = max(mode.cell[1], fh + 8)
        return QSize(width, height)

    def configure(self, mode: Mode) -> None:
        """Set the widget up for one of the views. The items stay; their cells, icons and arrangement change."""
        self.mode = mode
        self.setIconSize(QSize(mode.icon, mode.icon))
        rich = mode.layout == "rows" or mode.key == "tiles"
        self.setItemDelegate(self._rich if rich else self._plain)
        if mode.layout == "grid":
            self.setViewMode(QListView.ViewMode.IconMode)
            self.setFlow(QListView.Flow.LeftToRight)
            self.setWrapping(True)
            self.setWordWrap(True)
            self.setResizeMode(QListView.ResizeMode.Adjust)
            self.setSpacing(0)
            self.setGridSize(self.cell())
        else:
            self.setViewMode(QListView.ViewMode.ListMode)
            self.setWordWrap(False)
            self.setSpacing(0)
            self.setResizeMode(QListView.ResizeMode.Adjust)
            if mode.layout == "column":                              # list: names in columns, filled downwards
                self.setFlow(QListView.Flow.TopToBottom)
                self.setWrapping(True)
                self.setGridSize(self.cell())
            elif mode.layout == "rows":                              # content: one wide row each
                self.setFlow(QListView.Flow.TopToBottom)
                self.setWrapping(False)
                self._row_width()
            else:                                                    # small icons and tiles: cells filling a row, then the next row
                self.setFlow(QListView.Flow.LeftToRight)
                self.setWrapping(True)
                self.setGridSize(self.cell())
        self.apply_drag_settings()                                   # (setting the view mode switched drag and drop off again)
        self.doItemsLayout()

    def _row_width(self):
        if self.mode is not None and self.mode.layout == "rows":
            self.setGridSize(QSize(max(160, self.viewport().width() - 2), self.cell().height()))

    def resizeEvent(self, event):                                    # noqa: N802
        super().resizeEvent(event)
        self._row_width()

    def visible_rows(self, before: float = 0.5, after: float = 1.0) -> list[int]:
        """The rows on screen and about a screen beyond (what the pane makes pictures for). Found from the first visible one: a folder of thousands is not walked through."""
        n = self.count()
        if n == 0:
            return []
        vp = self.viewport().rect()
        top, bottom = vp.top() - int(vp.height() * before), vp.bottom() + int(vp.height() * after)
        start = -1
        for pt in (QPoint(6, 6), QPoint(vp.width() // 2, 6), QPoint(6, vp.height() // 3), QPoint(vp.width() // 2, vp.height() // 2)):
            idx = self.indexAt(pt)
            if idx.isValid():
                start = idx.row()
                break
        if start < 0:
            start = 0
        rows = []
        r = start
        while r >= 0 and len(rows) < 400:                            # back to the first row that still counts
            rect = self.visualItemRect(self.item(r))
            if rect.bottom() < top:
                break
            rows.append(r)
            r -= 1
        r = start + 1
        while r < n and len(rows) < 800:
            rect = self.visualItemRect(self.item(r))
            if rect.top() > bottom:
                break
            rows.append(r)
            r += 1
        return sorted(rows)
