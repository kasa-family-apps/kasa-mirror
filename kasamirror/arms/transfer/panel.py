# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One side of the file window: a place (this computer or one phone), the folder shown, and its files. The user picks files and folders here (several at once),
drags them to the other side, or drops files from Windows on it. The pane only shows and selects; copying is done by the engine.

The folder can be shown in eight ways (DOSYA-GORUNUM-01), chosen in the pane's own View menu and remembered per pane (Details until chosen): extra large, large, medium and small
icons, list, details, tiles, content. Changing the view keeps the folder, what is picked, the order and about where the list was scrolled. Pictures of the image files are made
only for what is on screen (thumbs.py) and only in the views whose icons are big enough to show them."""
from __future__ import annotations

import threading
from collections import OrderedDict

from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QHBoxLayout, QLabel, QListWidgetItem, QMenu, QPushButton, QStackedWidget, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from ...ports import balloons, icons, tr
from . import look, rows as rowdata, thumbs, viewmodes
from .addressbar import AddressBar
from .defaults import changes, default_folder, set_default_folder
from .dragdrop import FilesDragDrop
from .endpoints import PC, TransferError, endpoint_for
from .format import human_size
from .iconview import ROLE_L2, ROLE_L3, IconList
from .viewmodes import DETAILS

ROLE_PATH, ROLE_DIR, ROLE_KIND, ROLE_SORT = (Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1, Qt.ItemDataRole.UserRole + 2, Qt.ItemDataRole.UserRole + 3)
COLUMNS_PC = ("name", "date", "type", "size", "created", "accessed")        # the Details table: what a place can tell; the phone's shell gives the modified time only
COLUMNS_PHONE = ("name", "date", "type", "size")
COLUMN_WIDTH = {"date": 116, "type": 100, "size": 72, "created": 116, "accessed": 116}      # logical pixels
NAME_MIN = 150
COLUMN_TITLE = {"name": "xfer.col.name", "date": "xfer.col.date", "type": "xfer.col.type", "size": "xfer.col.size", "created": "xfer.col.created", "accessed": "xfer.col.accessed"}


class _Reverse:
    """Wraps a value so that sorting puts the biggest first without turning the folders-first rule around."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        return self.v > other.v


class Row(QTreeWidgetItem):
    """One file or folder of the Details table. Sorting keeps folders above files whichever way a column is sorted, like File Explorer; names compare without regard to case,
    sizes and dates as numbers."""

    def __lt__(self, other):
        mine, theirs = self.data(0, ROLE_DIR), other.data(0, ROLE_DIR)
        if bool(mine) != bool(theirs):
            ascending = self.treeWidget().sort_ascending
            return bool(mine) if ascending else not mine
        column = self.treeWidget().sort_column
        a, b = self.data(0, ROLE_SORT)[column], other.data(0, ROLE_SORT)[column]
        return a < b if a != b else self.text(0).lower() < other.text(0).lower()


class FileList(FilesDragDrop, QTreeWidget):
    """The Details table. It can start a drag of the selected rows and take a drop (rows from the other side, or files from Windows)."""
    dropped = Signal(str, list, str)          # where the files come from ("pc" or a serial), their paths, the folder they were dropped on ("" = the folder shown)
    sorted_by = Signal()                      # the order was changed with a title

    def __init__(self):
        super().__init__()
        self.pane_key = PC
        self.setRootIsDecorated(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.apply_drag_settings()
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(False)
        self.setIconSize(QSize(look.ICON, look.ICON))
        self.setIndentation(0)
        self.cols = list(COLUMNS_PHONE)
        self._titles = [""] * len(self.cols)
        self.setHeaderLabels(self._titles)
        self.setSortingEnabled(False)                              # sorted by hand: once when a folder is shown (cheap), and when a title is pressed
        self.sort_column, self.sort_ascending = 0, True
        self.header().setSectionsClickable(True)
        self.header().sectionClicked.connect(self._title_pressed)
        self.header().setSortIndicatorShown(False)               # the arrow is written in the column title instead (the drawn one floats above a flat header)
        self.header().setStretchLastSection(False)
        self.set_columns(self.cols)
        self.setProperty("dropping", False)

    def set_columns(self, keys) -> None:
        """Which columns the table has (the order and the sort column are kept when the sorted one is still there)."""
        sorted_key = self.cols[self.sort_column] if self.sort_column < len(self.cols) else "name"
        self.cols = list(keys)
        self.setColumnCount(len(self.cols))
        self.sort_column = self.cols.index(sorted_key) if sorted_key in self.cols else 0
        self._titles = self._titles[:len(self.cols)] + [""] * (len(self.cols) - len(self._titles))
        for i in range(len(self.cols)):
            self.header().setSectionResizeMode(i, self.header().ResizeMode.Interactive)
        self.header().setMinimumSectionSize(48)
        self._fit_widths()
        self._mark_sorted()

    def _fit_widths(self):
        """Widths like Explorer's, grown with the text size: each column is at least as wide as its title and as the text it holds (a date), the name takes what the others leave."""
        fm = self.fontMetrics()
        scale = max(1.0, fm.height() / 16.0)
        for i, key in enumerate(self.cols):
            if i:
                title = (self._titles[i] if i < len(self._titles) else "") + "   ▲"
                self.header().resizeSection(i, max(round(COLUMN_WIDTH[key] * scale), fm.horizontalAdvance(title) + 28))
        self._fit_name()

    def _fit_name(self):
        others = sum(self.header().sectionSize(i) for i in range(1, len(self.cols)))
        self.header().resizeSection(0, max(round(NAME_MIN * max(1.0, self.fontMetrics().height() / 16.0)), self.viewport().width() - others))

    def resizeEvent(self, event):                                # noqa: N802
        super().resizeEvent(event)
        if len(self.cols) > 1:
            self._fit_name()

    def set_titles(self, titles: list[str]):
        self._titles = list(titles)
        self._fit_widths()
        self._mark_sorted()

    def _title_pressed(self, column: int):
        self.sortByColumn(column, Qt.SortOrder.DescendingOrder if column == self.sort_column and self.sort_ascending else Qt.SortOrder.AscendingOrder)

    def sortByColumn(self, column, order):          # noqa: N802 (Qt name)
        self.sort_column, self.sort_ascending = column, order == Qt.SortOrder.AscendingOrder
        self.sortItems(column, order)
        self._mark_sorted()
        self.sorted_by.emit()

    def sort_key(self, r) -> tuple:
        """The order of the rows for the chosen title, folders always above files: used to put a listing in order before it is shown (no row-by-row comparing)."""
        key = self.cols[self.sort_column]
        value = r.sort[key]
        if key == "size" and r.is_dir:
            value = 0
        return (not r.is_dir, value) if self.sort_ascending else (not r.is_dir, _Reverse(value))

    def _mark_sorted(self):
        """The titles of the columns, the sorted one with a small arrow (up: A to Z, smallest or oldest first)."""
        if len(self._titles) != len(self.cols):
            return
        column, up = self.sort_column, self.sort_ascending
        self.setHeaderLabels([f"{title}  {'▲' if up else '▼'}" if i == column else title for i, title in enumerate(self._titles)])


class PlaceCombo(QComboBox):
    """The name of the place a side shows (this computer or a phone). It is a drop-down only when there is something to choose from: with one phone connected the sides are this computer
    and that phone, nothing to pick, so there is no arrow and it does not open; with several phones an arrow at its end opens the list of the connected phones."""

    def __init__(self):
        super().__init__()
        self._pick = False

    def set_pickable(self, on: bool):
        if on != self._pick:
            self._pick = on
            self.setProperty("pick", on)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def showPopup(self):                                          # noqa: N802 (Qt name)
        if self._pick:
            super().showPopup()

    def paintEvent(self, event):                                  # noqa: N802 (Qt name)
        super().paintEvent(event)
        if not self._pick:
            return
        p = QPainter(self)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        x, y = (14 if rtl else self.width() - 14), self.height() / 2
        p.drawPixmap(int(x - 6), int(y - 6), icons.glyph_pixmap("chevron_down", 12, "text", self.devicePixelRatioF()))
        p.end()


class FilePane(QWidget):
    selected = Signal(object)                 # this pane (files were picked here: the window leaves nothing picked on the other side)
    dropped = Signal(object, str, list, str)  # this pane, source key, paths, folder dropped on
    place_changed = Signal(object)
    selection_changed = Signal()              # what is picked here changed (in whichever view is in front)

    listed = Signal(object, object, object)   # (serial/key, folder, entries or error) from the worker
    menu_requested = Signal(object, QPoint, str)   # this pane, the global position, the path under the pointer ("" = empty space): the window's right-click menu
    open_requested = Signal(object, str)           # this pane, a FILE that was double-clicked (a folder is entered by the pane itself): the window opens it
    rename_requested = Signal(object, str)         # this pane, an item whose name was clicked a second time, slowly (the way File Explorer starts a rename)
    shortcut = Signal(object, str)                 # this pane, "rename" (F2), "delete" (Delete), "copy" (Ctrl+C), "cut" (Ctrl+X) or "paste" (Ctrl+V): the window does what the menu does

    def __init__(self, slot: str = "left"):
        super().__init__()
        self.slot = slot
        self._key = PC
        self._folder = ""
        self._endpoint = endpoint_for(PC)
        self._taken = None                         # the place the other side shows (the window tells), not offered again here
        self._shown = False                        # a folder (or the top list) has been shown
        self._gen = 0
        self._devices: list = []
        self._mode = viewmodes.mode_of(viewmodes.saved(slot))
        self._entries: list = []                   # what the place answered for the folder shown
        self._rows: list[rowdata.RowData] = []     # the same, written for the views and put in the order chosen
        self._items: dict = {}                     # path -> the item of the view in front
        self._thumb_icons: dict = {}               # path -> the picture (preview) an item shows now, at full strength: a cut item shows it faded, and gets it back unchanged
        self._cut: set = set()                     # the paths that were cut and wait to be pasted (shown half transparent)
        self._row_by_path: dict = {}               # path -> its row data
        self._thumb_bytes: OrderedDict = OrderedDict()   # path -> bytes of the picture an item holds now (oldest first)
        self._thumb_failed: set = set()
        self._visible: set = set()
        self._filling = False
        self._select_after: set = set()             # paths to pick when the folder is shown next (a folder just made, a name just changed)
        self._press: tuple | None = None            # the left click in progress: (path, it was the only picked item already, name area hit, where)
        self._slow = QTimer(self)                   # a second click on the name of the picked item, slowly: after the double-click time without a third click it starts the rename
        self._slow.setSingleShot(True)
        self._slow.timeout.connect(self._rename_by_click)
        self._slow_path = ""
        self.setObjectName("pane")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)         # (the side is a rounded card)
        self.combo = PlaceCombo()
        self.combo.setObjectName("place")
        self.combo.setIconSize(QSize(look.ICON, look.ICON))
        self.up = QToolButton()
        self.refresh_btn = QToolButton()
        for b in (self.up, self.refresh_btn):
            b.setObjectName("nav")
            b.setAutoRaise(True)
            b.setIconSize(QSize(look.ICON, look.ICON))
        self.default_btn = QPushButton()
        self.default_btn.setObjectName("flat")
        self.default_btn.setAutoDefault(False)
        self.address = AddressBar()
        self.address.chosen.connect(self.show_folder)
        self.view_btn = QToolButton()                              # this pane's own View menu
        self.view_btn.setObjectName("viewbtn")
        self.view_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.view_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.view_menu = QMenu(self.view_btn)
        self.view_actions: dict[str, QAction] = {}
        group = QActionGroup(self)
        group.setExclusive(True)
        for m in viewmodes.MODES:
            act = QAction(self)
            act.setCheckable(True)
            act.setActionGroup(group)
            act.triggered.connect(lambda _checked=False, key=m.key: self.set_view(key))
            self.view_menu.addAction(act)
            self.view_actions[m.key] = act
        self.view_btn.setMenu(self.view_menu)
        self.tree = FileList()
        self.icons = IconList()
        self.icons.tip_for = self._tip
        self.stack = QStackedWidget()
        self.stack.addWidget(self.tree)
        self.stack.addWidget(self.icons)
        self.thumbs = thumbs.Thumbnailer()
        self.thumbs.ready.connect(self._thumb_ready)
        self._scan_timer = QTimer(self)
        self._scan_timer.setSingleShot(True)
        self._scan_timer.setInterval(70)
        self._scan_timer.timeout.connect(self._scan_visible)
        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        self.status.hide()
        self.count = QLabel()
        self.count.setObjectName("count")
        top = QHBoxLayout()
        top.addWidget(self.combo, 1)
        top.addWidget(self.default_btn)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(self.up)
        row.addWidget(self.refresh_btn)
        row.addWidget(self.address, 1)
        row.addWidget(self.view_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(8)
        lay.addLayout(top)
        lay.addLayout(row)
        lay.addWidget(self.stack, 1)
        lay.addWidget(self.status)
        lay.addWidget(self.count)
        self.combo.activated.connect(self._combo_chosen)
        self.up.clicked.connect(self.go_up)
        self.refresh_btn.clicked.connect(self.reload)
        self.default_btn.clicked.connect(self._make_default)
        for view in (self.tree, self.icons):
            view.itemDoubleClicked.connect(self._open_item)
            view.itemSelectionChanged.connect(self._selection_changed)
            view.dropped.connect(lambda key, paths, folder: self.dropped.emit(self, key, paths, folder))
        self.tree.sorted_by.connect(self._resort)
        for view in (self.tree, self.icons):
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.customContextMenuRequested.connect(lambda pos, v=view: self._context(v, pos))
            view.installEventFilter(self)                   # the keys of File Explorer (F2, Delete, Ctrl+C, X, V, A)
            view.viewport().installEventFilter(self)        # the slow second click on a name
        self.tree.verticalScrollBar().valueChanged.connect(self._schedule_scan)
        self.icons.verticalScrollBar().valueChanged.connect(self._schedule_scan)
        self.listed.connect(self._show_listing)
        changes.changed.connect(self._drop_folder_changed)             # (chosen in the Settings window meanwhile)
        self._apply_mode(initial=True)
        self.retranslate()

    # ---- what the pane knows ----------------------------------------------------------------------------------

    @property
    def key(self) -> str:
        return self._key

    @property
    def folder(self) -> str:
        return self._folder

    @property
    def endpoint(self):
        return self._endpoint

    @property
    def mode(self):
        return self._mode

    @property
    def list(self):
        """The view in front: the Details table, or the icon view."""
        return self.tree if self._mode.key == DETAILS else self.icons

    def forbid_drag(self) -> None:
        """This side only shows folders: nothing is dragged out of any of its views or dropped on them, whichever view is chosen."""
        for view in (self.tree, self.icons):
            view.drag_allowed = False
            view.apply_drag_settings()

    def selected_paths(self) -> list[str]:
        return [self._path_of(i) for i in self.list.selectedItems()]

    def _path_of(self, item):
        return item.data(0, ROLE_PATH) if isinstance(item, QTreeWidgetItem) else item.data(ROLE_PATH)

    def has_selection(self) -> bool:
        return bool(self.list.selectedItems())

    def is_dir(self, path: str) -> bool:
        """Is this path, as listed in the folder shown, a folder (what the pane already knows: nothing is asked of the place)."""
        r = self._row_by_path.get(path)
        return bool(r and r.is_dir)

    def select_after_reload(self, paths) -> None:
        """Pick these items when the folder is listed again (a folder that was just made, an item that was just renamed)."""
        self._select_after = set(paths)

    def eventFilter(self, obj, event):                                # noqa: N802 (Qt name)
        t = event.type()
        view = next((v for v in (self.tree, self.icons) if obj is v or obj is v.viewport()), None)
        if view is None:
            return False
        if t == QEvent.Type.KeyPress and obj is view:
            return self._explorer_key(view, event)
        if t in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            self._slow.stop()                                         # another click, or a double click: no rename comes from the earlier one
            self._press = None
            if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton and not (event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)):
                pos = event.position().toPoint()
                item = view.itemAt(pos)
                on_name = item is not None and (not isinstance(view, QTreeWidget) or view.columnAt(pos.x()) == 0)
                picked = view.selectedItems()
                self._press = (self._path_of(item) if item is not None else "", on_name and len(picked) == 1 and picked[0] is item, pos)
        elif t == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton and self._press is not None:
            path, was_only_picked, pos = self._press
            self._press = None
            moved = (event.position().toPoint() - pos).manhattanLength() >= QApplication.startDragDistance()
            under = view.itemAt(event.position().toPoint())
            if path and was_only_picked and not moved and under is not None and self._path_of(under) == path:
                self._slow_path = path
                self._slow.start(QApplication.doubleClickInterval() + 150)
        return False

    def _explorer_key(self, view, event) -> bool:
        """The keys of File Explorer on the list (the items themselves are picked by Qt's own keys). Returns True when the key was used."""
        ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        plain = event.modifiers() in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)
        key = event.key()
        if ctrl and key == Qt.Key.Key_A and not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            view.selectAll()
            return True
        names = {Qt.Key.Key_C: "copy", Qt.Key.Key_X: "cut", Qt.Key.Key_V: "paste"}
        if ctrl and key in names and not (event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.AltModifier)):
            self.shortcut.emit(self, names[key])
            return True
        if plain and key == Qt.Key.Key_Escape:
            self.shortcut.emit(self, "escape")                  # a cut is cancelled (the key is not used up: it goes on as before)
            return False
        if plain and key == Qt.Key.Key_F2:
            self.shortcut.emit(self, "rename")
            return True
        if plain and key == Qt.Key.Key_Delete:
            self.shortcut.emit(self, "delete")
            return True
        return False

    def _rename_by_click(self) -> None:
        picked = self.selected_paths()
        if len(picked) == 1 and picked[0] == self._slow_path:
            self.rename_requested.emit(self, picked[0])

    def _context(self, view, pos) -> None:
        """Right click: an item that is not picked becomes the pick (one that is picked keeps the pick), empty space picks nothing; the window shows its menu."""
        item = view.itemAt(pos)
        hit = self._path_of(item) if item is not None else ""
        if item is None:
            view.clearSelection()
        elif not item.isSelected():
            view.clearSelection()
            item.setSelected(True)
        self.menu_requested.emit(self, view.viewport().mapToGlobal(pos), hit)

    def set_devices(self, devices):
        """The phones that are connected now: the place list follows; a pane whose phone went away goes back to this computer."""
        self._devices = [d for d in devices if d.online]
        self._fill_combo()
        if self._key != PC and not any(d.serial == self._key for d in self._devices):
            self._say(tr("xfer.phone_gone"))
            self.choose(PC)

    def _icons(self):
        """The drawn icons follow the theme: the tool buttons, the places, and the rows already listed."""
        self.up.setIcon(look.tool_icon("up"))
        self.refresh_btn.setIcon(look.tool_icon("refresh"))
        self.view_btn.setIcon(look.tool_icon("view"))
        for i in range(self.combo.count()):
            self.combo.setItemIcon(i, look.tool_icon("pc" if self.combo.itemData(i) == PC else "phone"))
        for r, item in zip(self._rows, self._ordered_items()):
            if r.path not in self._thumb_bytes:
                self._set_icon(item, look.row_icon(r.kind, self._mode.icon))

    def changeEvent(self, event):
        if hasattr(self, "_scan_timer") and event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._icons()
        super().changeEvent(event)

    def set_taken(self, key):
        """The window says which place the other side shows: this side's list leaves it out, so the same device is never on both sides."""
        if key != self._taken:
            self._taken = key
            self._fill_combo()

    def _root_label(self) -> str:
        """The name of the top step of the address: this computer, or the phone's own name."""
        i = self.combo.findData(self._key)
        return self.combo.itemText(i) if i >= 0 else tr("xfer.pc")

    def _fill_combo(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        for key, title in [(PC, tr("xfer.pc"))] + [(d.serial, d.title) for d in self._devices]:
            if key == self._key or key != self._taken:                 # the place the other side shows is not offered here (a place is on one side at a time); this side's own stays
                self.combo.addItem(look.tool_icon("pc" if key == PC else "phone"), title, key)
        i = self.combo.findData(self._key)
        self.combo.setCurrentIndex(max(0, i))
        self.combo.blockSignals(False)
        self.combo.set_pickable(self.combo.count() > 1)               # the arrow and the list only when there is more than one place to choose from

    def _combo_chosen(self, index: int):
        key = self.combo.itemData(index)
        if key != self._key:                                          # the same place again changes nothing; another one starts clean (nothing stays picked from the old one)
            self.choose(key)

    def choose(self, key: str, folder: str = ""):
        """Show this place (this computer or a phone) at its home folder or at `folder`."""
        self._key = key
        self.tree.pane_key = key
        self.icons.pane_key = key
        self._endpoint = endpoint_for(key)
        self.tree.set_columns(COLUMNS_PC if key == PC else COLUMNS_PHONE)
        self.tree.set_titles([tr(COLUMN_TITLE[k]) for k in self.tree.cols])
        self._fill_combo()
        self.place_changed.emit(self)
        self.show_folder(folder or self._endpoint.home())

    def retranslate(self):
        balloons.say(self.up, tr("xfer.up_tip"))
        self.up.setAccessibleName(tr("xfer.up"))
        balloons.say(self.refresh_btn, tr("xfer.refresh"))
        self.refresh_btn.setAccessibleName(tr("xfer.refresh"))
        self.view_btn.setText(tr("xfer.view"))
        balloons.say(self.view_btn, tr("xfer.view_tip"))
        self.view_btn.setAccessibleName(tr("xfer.view"))
        for m in viewmodes.MODES:
            self.view_actions[m.key].setText(tr(m.title))
        self._icons()
        balloons.say(self.default_btn, tr("xfer.set_default_tip"))
        self._default_label()
        self.tree.set_titles([tr(COLUMN_TITLE[k]) for k in self.tree.cols])
        self._fill_combo()
        if self._shown:
            self.address.set_folder(self._endpoint, self._folder, self._root_label())
        if self._entries:
            self._refill()                                            # the type texts are in the language in use
        self._count()

    # ---- the views -----------------------------------------------------------------------------------------------

    def set_view(self, key: str) -> None:
        """Show the folder in another view. The folder, what is picked, the order and about where the list was scrolled stay; this pane remembers the choice."""
        if key == self._mode.key:
            return
        keep, anchor = set(self.selected_paths()), self._first_visible_path()
        self._mode = viewmodes.mode_of(key)
        viewmodes.remember(self.slot, self._mode.key)
        self._apply_mode()
        self._refill(keep, anchor)

    def _apply_mode(self, initial: bool = False) -> None:
        self.thumbs.reset()
        self._thumb_bytes.clear(); self._thumb_icons.clear()
        self._thumb_failed.clear()
        self._visible = set()
        if self._mode.key == DETAILS:
            self.tree.setIconSize(QSize(self._mode.icon, self._mode.icon))
            self.stack.setCurrentWidget(self.tree)
        else:
            self.icons.configure(self._mode)
            self.stack.setCurrentWidget(self.icons)
        self.view_actions[self._mode.key].setChecked(True)

    def _first_visible_path(self):
        if not self._rows:
            return None
        view = self.list
        item = view.itemAt(QPoint(6, 6)) if isinstance(view, QTreeWidget) else view.itemAt(QPoint(6, 6))
        if item is None and not isinstance(view, QTreeWidget):
            item = view.itemAt(QPoint(view.viewport().width() // 2, 6))
        return self._path_of(item) if item is not None else None

    def _ordered_items(self):
        view = self.list
        if isinstance(view, QTreeWidget):
            return [view.topLevelItem(i) for i in range(view.topLevelItemCount())]
        return [view.item(i) for i in range(view.count())]

    def _set_icon(self, item, icon: QIcon):
        if isinstance(item, QTreeWidgetItem):
            item.setIcon(0, icon)
        else:
            item.setIcon(icon)

    def _refill(self, keep=None, anchor=None):
        """Write the rows again into the view in front (a new view, a new language, another order) and bring back what was picked and where the list was."""
        if keep is None:
            keep = set(self.selected_paths())
            anchor = anchor if anchor is not None else self._first_visible_path()
        self.thumbs.reset()
        self._thumb_bytes.clear(); self._thumb_icons.clear()
        self._visible = set()
        self._rows = sorted(rowdata.build(self._entries, self._endpoint, self._folder), key=self.tree.sort_key)
        self._fill(keep, anchor)

    def _resort(self):
        """The Details table was sorted by a title: the rows follow, so every view shows the same order."""
        self._rows = sorted(self._rows, key=self.tree.sort_key)

    def _fill(self, keep=(), anchor=None):
        view = self.list
        self._filling = True
        view.blockSignals(True)
        view.setUpdatesEnabled(False)
        try:
            view.clear()
            self._items = {}
            self._row_by_path = {r.path: r for r in self._rows}
            size = self._mode.icon
            for r in self._rows:
                icon = self._icon_of(r, size)
                if self._mode.key == DETAILS:
                    values = {"name": r.name, "date": r.date_text("mtime"), "type": r.type_text, "size": r.size_text(), "created": r.date_text("ctime"), "accessed": r.date_text("atime")}
                    item = Row([values[k] for k in view.cols])
                    item.setData(0, ROLE_SORT, tuple(r.sort[k] for k in view.cols))
                    for i, k in enumerate(view.cols):
                        if k == "size":
                            item.setTextAlignment(i, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    item.setData(0, ROLE_PATH, r.path)
                    item.setData(0, ROLE_DIR, r.is_dir)
                    item.setData(0, ROLE_KIND, r.kind)
                    item.setIcon(0, icon)
                    view.addTopLevelItem(item)
                else:
                    item = QListWidgetItem(icon, r.name)
                    item.setData(ROLE_PATH, r.path)
                    item.setData(ROLE_DIR, r.is_dir)
                    item.setData(ROLE_KIND, r.kind)
                    second, third = self._lines(r)
                    item.setData(ROLE_L2, second)
                    item.setData(ROLE_L3, third)
                    view.addItem(item)
                self._items[r.path] = item
                if r.path in keep:
                    item.setSelected(True)
        finally:
            view.setUpdatesEnabled(True)
            view.blockSignals(False)
            self._filling = False
        if anchor and anchor in self._items:
            view.scrollToItem(self._items[anchor], QAbstractItemView.ScrollHint.PositionAtTop)
        self._say("" if self._rows or not self._shown or self._status_error else tr("xfer.empty_folder"))
        self._count()
        if keep:
            self.selection_changed.emit()
        self._schedule_scan()

    def _icon_of(self, r, size: int):
        """The picture of an item: its preview when it has one (else the drawn file icon); half transparent while it is cut."""
        icon = self._thumb_icons.get(r.path)
        if icon is None:
            icon = look.row_icon(r.kind, size)
        return look.faded(icon, size) if r.path in self._cut else icon

    def set_cut(self, paths) -> None:
        """The items that were cut (and wait to be pasted) are shown half transparent, as in File Explorer; an empty set shows everything as usual. Kept across a reload of the folder."""
        paths = set(paths)
        if paths == self._cut:
            return
        self._cut = paths
        size = self._mode.icon
        for path, item in self._items.items():
            r = self._row_by_path.get(path)
            if r is not None:
                (item.setIcon(0, self._icon_of(r, size)) if self._mode.key == DETAILS else item.setIcon(self._icon_of(r, size)))

    def _tip(self, path: str) -> str:
        r = self._row_by_path.get(path)
        return f"{r.name}\n{self._facts(r, with_type=True)}" if r is not None else ""

    def _lines(self, r) -> tuple[str, str]:
        """The two lines under a name: tiles show the type and the size (a folder: its date); content rows show the type with the size, and the date."""
        if self._mode.key == "tiles":
            return r.type_text, (r.date_text("mtime") if r.is_dir else r.size_text())
        date = r.date_text("mtime")
        return (f"{r.type_text}  ·  {r.size_text()}" if not r.is_dir else r.type_text), (f"{tr('xfer.col.date')}: {date}" if date else "")

    @staticmethod
    def _facts(r, with_type: bool = False) -> str:
        """The facts under a name in tiles and content rows: the type, the date and the size."""
        parts = []
        if with_type:
            parts.append(r.type_text)
        date = r.date_text("mtime")
        if date:
            parts.append(f"{tr('xfer.col.date')}: {date}")
        if not r.is_dir:
            parts.append(f"{tr('xfer.col.size')}: {r.size_text()}")
        return "  ·  ".join(parts)

    # ---- pictures --------------------------------------------------------------------------------------------------

    def set_busy(self, busy: bool) -> None:
        """A copy is running: no pictures are read meanwhile (mirroring and copying are not slowed); they are asked for again afterwards."""
        self.thumbs.pause(busy)
        if not busy:
            self._schedule_scan()

    def _schedule_scan(self, *_):
        if self._mode.thumbs and not self._filling:
            self._scan_timer.start()

    def _scan_visible(self):
        """Ask for the pictures of the image files on screen (and about a screen beyond) that have none yet; drop the ones far away when the memory budget is spent."""
        if not self._mode.thumbs or not self._shown or self._mode.key == DETAILS or not self.isVisible():
            return
        view = self.list
        rows = view.visible_rows()
        self._visible = {self._rows[r].path for r in rows if r < len(self._rows)}
        box = max(16, round(self._mode.icon * self.devicePixelRatioF()))
        endpoint = self._endpoint
        asked = 0
        for r in rows:
            rd = self._rows[r] if r < len(self._rows) else None
            if rd is None or rd.is_dir or rd.path in self._thumb_bytes or rd.path in self._thumb_failed or not thumbs.supported(rd.name):
                continue
            self.thumbs.request(rd.path, (lambda p=rd.path, ep=endpoint: ep.open_read(p)), box, front=False)
            asked += 1
            if asked >= 60:
                break

    def _thumb_ready(self, token: int, path: str, image) -> None:
        if token != self.thumbs.generation:
            return                                                    # a picture of a folder or a view left already
        item = self._items.get(path)
        if item is None:
            return
        if image is None:
            self._thumb_failed.add(path)                              # the drawn file icon stays
            return
        pm = QPixmap.fromImage(image)
        pm.setDevicePixelRatio(self.devicePixelRatioF())
        icon = look._icon(pm)
        self._thumb_icons[path] = icon
        self._set_icon(item, look.faded(icon, self._mode.icon) if path in self._cut else icon)
        self._thumb_bytes[path] = image.sizeInBytes()
        self._thumb_bytes.move_to_end(path)
        self._trim_pictures()

    def _trim_pictures(self):
        """Keep the pictures held in memory under the budget: the oldest ones that are not on screen go back to the drawn icon (asked for again when scrolled to)."""
        total = sum(self._thumb_bytes.values())
        if total <= thumbs.BUDGET_BYTES:
            return
        by_path = {r.path: r for r in self._rows}
        for path in list(self._thumb_bytes):
            if total <= thumbs.BUDGET_BYTES:
                break
            if path in self._visible:
                continue
            total -= self._thumb_bytes.pop(path)
            self._thumb_icons.pop(path, None)
            item, r = self._items.get(path), by_path.get(path)
            if item is not None and r is not None:
                self._set_icon(item, self._icon_of(r, self._mode.icon))

    def hideEvent(self, event):                                       # noqa: N802
        self.thumbs.reset()                                           # a window put away holds no pictures and reads none
        self._thumb_bytes.clear(); self._thumb_icons.clear()
        self._visible = set()
        super().hideEvent(event)

    def showEvent(self, event):                                       # noqa: N802
        super().showEvent(event)
        self.thumbs.start()                                           # (stopped when the window was closed)
        if self._mode.thumbs and self._rows:
            self._thumb_failed.clear()
            for r, item in zip(self._rows, self._ordered_items()):
                if r.kind in ("image",) and r.path not in self._thumb_bytes:
                    self._set_icon(item, look.row_icon(r.kind, self._mode.icon))
            self._schedule_scan()

    def release(self) -> None:
        """The window is closing: stop the picture threads (showing the pane again starts them)."""
        self.thumbs.close()

    # ---- the folder ------------------------------------------------------------------------------------------

    def _drop_folder_changed(self, _key: str):
        self._default_label()

    def _default_label(self):
        """The button names what it does; it is the folder of drops already when this folder is the chosen one."""
        same = bool(self._folder) and self._folder == default_folder(self._key)
        self.default_btn.setText(tr("xfer.is_default") if same else tr("xfer.set_default"))
        self.default_btn.setEnabled(bool(self._folder) and not same)

    def _make_default(self):
        set_default_folder(self._key, self._folder)
        self._say(tr("xfer.default_set", folder=self._folder))
        self._default_label()

    def go_up(self):
        if self._folder:
            self.show_folder(self._endpoint.parent(self._folder))

    _status_error = False

    def _say(self, text: str):
        """A message of the side (a folder that cannot be opened, an empty folder): only there when there is something to say."""
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def reload(self):
        self._cut = set()                                    # a refresh shows every item as usual (accepted by the owner); what was cut stays on the clipboard
        self.show_folder(self._folder if self._shown else self._endpoint.home())

    def show_folder(self, folder: str):
        """`folder` "" is the top: every drive of this computer, or every storage of the phone."""
        self._folder = folder
        self._shown = True
        self.address.set_folder(self._endpoint, folder, self._root_label())
        self._default_label()
        self._status_error = False
        self._say("")
        self._gen += 1
        gen, key, endpoint = self._gen, self._key, self._endpoint
        self.thumbs.reset()                                           # the pictures of the old folder are not wanted any more
        self._thumb_bytes.clear(); self._thumb_icons.clear()
        self._thumb_failed.clear()
        self._visible = set()

        def work():                                   # a phone answers in a moment: the window never waits for it
            try:
                result = endpoint.listdir(folder)
            except TransferError as exc:
                result = exc
            except Exception as exc:
                result = TransferError("xfer.err.list", reason=str(exc)[:80])
            self.listed.emit((gen, key), folder, result)

        self._entries, self._rows, self._items = [], [], {}
        self.list.clear()
        threading.Thread(target=work, daemon=True, name="kasa-listing").start()

    def _show_listing(self, token, folder, result):
        if token != (self._gen, self._key):
            return                                    # an answer to an older question
        self.list.clear()
        self._items = {}
        if isinstance(result, TransferError):
            self._entries, self._rows = [], []
            self._status_error = True
            self._say(tr(result.key, **result.values))
            self._count()
            return
        self._entries = list(result)
        self._rows = sorted(rowdata.build(self._entries, self._endpoint, folder), key=self.tree.sort_key)           # put in order here, in one pass; the rows are then simply added
        keep, self._select_after = self._select_after, set()
        self._fill(keep)

    def _open_item(self, item, _col=0):
        is_dir = item.data(0, ROLE_DIR) if isinstance(item, QTreeWidgetItem) else item.data(ROLE_DIR)
        if is_dir:
            self.show_folder(self._path_of(item))
        else:
            self.open_requested.emit(self, self._path_of(item))           # a file: the window opens it (the same as the menu's Open)

    def _selection_changed(self):
        if self._filling or self.sender() is not self.list:
            return
        self._count()
        self.selection_changed.emit()
        if self.list.selectedItems():
            self.selected.emit(self)

    def clear_selection(self):
        self.list.clearSelection()

    def _count(self):
        """"Items: 5 · Selected: 1 · 2.4 MB" under the list: how many there are, how many are picked and how big the picked files are (a folder's size is not known)."""
        picked = self.selected_paths() if self._rows else []
        parts = [tr("xfer.count.items", count=len(self._rows))]
        if picked:
            parts.append(tr("xfer.count.selected", count=len(picked)))
            sizes = {r.path: r.size for r in self._rows}
            size = sum(sizes.get(p, 0) for p in picked)
            if size:
                parts.append(human_size(size))
        self.count.setText(" · ".join(parts))
