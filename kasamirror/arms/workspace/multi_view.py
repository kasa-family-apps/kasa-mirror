# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The multi view (COKLU-EKRAN-GORUNUMU-01): several phones live in ONE window, side by side in a balanced grid. It is the third way to show phones next to the
tabs and the windows of their own, and it shows the very same PhoneTab widgets: moving a phone in or out only changes which window holds its widget, so no
connection is ever touched (nothing reconnects, nothing restarts).

  * the grid comes from multi_layout.py (square-ish, picture shapes untouched: the canvas draws every picture centred in its cell)
  * every cell has a small header: the phone's name (drag it to move the phone to another place), a button that focuses the phone (it then fills the whole
    area; the same button brings the grid back) and one that closes it. Only the header drags: the picture below is the phone's own touch surface, so the
    layout drag can never be mistaken for a touch
  * one cell is SELECTED (the last one the user clicked or typed in): it gets the sound, the menus and the shortcuts act on it, and its frame shows it
  * the order the user made is remembered (by a fingerprint of each serial, never the serial) and can be reset to the order the phones came in"""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QEvent, QLine, QPoint, QRect, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from ...host import userdata
from ...ports import balloons, looks, icons, tr
from .tearoff import TearSession
from .elide import ElidedLabel, shorten
from .multi_drag import Veil, slide
from .multi_empty import EmptyState
from .multi_layout import GAP, PORTRAIT, layout as layout_cells, merge_order
from .multi_setting import setting as layout_setting
from .phone_tab import PhoneTab
from .scale import notifier as text_size, px

HEADER_H = 30                 # the strip above a phone (logical px; grows with the text size)
ICON_PX = 18                   # the icons of the strip (about 18 px, like the owner asked)
SETTING_ORDER = "multiview/order"


def fingerprint(serial: str) -> str:
    return hashlib.sha256(serial.encode("utf-8")).hexdigest()[:16]


def _settings() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def load_order() -> list[str]:
    """The fingerprints of the phones in the order the user left them (empty = nothing arranged: automatic)."""
    value = _settings().value(SETTING_ORDER, [])
    if isinstance(value, str):
        value = [value] if value else []
    return [str(v) for v in value]


def save_order(fingerprints: list[str]) -> None:
    s = _settings()
    if fingerprints:
        s.setValue(SETTING_ORDER, fingerprints)
    else:
        s.remove(SETTING_ORDER)
    s.sync()


CELL_STYLE = """
QFrame#cell { border: 2px solid transparent; border-radius: 6px; }
QFrame#cell[selected="true"] { border: 2px solid palette(highlight); }
QFrame#cell[dropping="true"] { border: 2px dashed palette(highlight); }
QWidget#cellHeader { background: palette(button); border-top-left-radius: 4px; border-top-right-radius: 4px; }
QToolButton { border: none; padding: 0px; }
QToolButton:hover { background: palette(midlight); border-radius: 4px; }
"""


class Header(QWidget):
    """The strip above one phone: its name (the handle to drag it by), a button that focuses the phone and one that closes it. The buttons are big enough
    to hit easily (18 px icons in 34 x 26 px areas)."""
    drag_started = Signal(QPoint)         # global position where the drag began
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)

    def __init__(self, serial: str, title: str):
        super().__init__()
        self.setObjectName("cellHeader")
        self.serial = serial
        self._title = title
        self.setFixedHeight(px(HEADER_H))
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.label = ElidedLabel(title)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)     # the strip itself is the handle
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.focus_button = QToolButton()
        self.close_button = QToolButton()
        self._focused = False
        for b in (self.focus_button, self.close_button):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setAutoRaise(True)
            b.setIconSize(QSize(px(ICON_PX), px(ICON_PX)))
            b.setFixedSize(QSize(px(34), px(HEADER_H - 4)))
            b.setCursor(Qt.CursorShape.ArrowCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 0, 4, 0)
        lay.setSpacing(2)
        lay.addWidget(self.label, 1)
        lay.addWidget(self.focus_button)
        lay.addWidget(self.close_button)
        self._press: QPoint | None = None
        self._dragging = False
        self.retranslate(False)
        text_size.changed.connect(self.rescale)

    def rescale(self):
        """The text size changed: the strip and its two buttons are sized again (the name follows the font by itself)."""
        self.setFixedHeight(px(HEADER_H))
        for b in (self.focus_button, self.close_button):
            b.setIconSize(QSize(px(ICON_PX), px(ICON_PX)))
            b.setFixedSize(QSize(px(34), px(HEADER_H - 4)))
        self.refresh_icons()

    def set_title(self, text: str):
        self._title = text
        self.label.set_full_text(text)

    def retranslate(self, focused: bool):
        self._focused = focused
        balloons.say(self.focus_button, tr("multi.unfocus_tip") if focused else tr("multi.focus_tip"))
        balloons.say(self.close_button, tr("tab.close_short"))
        self.focus_button.setAccessibleName(self.focus_button.toolTip())
        self.close_button.setAccessibleName(self.close_button.toolTip())
        self.refresh_icons()

    def refresh_icons(self):
        dpr = self.devicePixelRatioF()
        self.focus_button.setIcon(icons.glyph_icon("shrink" if self._focused else "expand", px(ICON_PX), "text" if looks.mechanical else "button", dpr))
        self.close_button.setIcon(icons.glyph_icon("close", px(ICON_PX), "text" if looks.mechanical else "button", dpr))

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self.refresh_icons()
        super().changeEvent(event)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press is not None and not self._dragging and (e.position().toPoint() - self._press).manhattanLength() >= QApplication.startDragDistance():
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(self.mapToGlobal(self._press))
        if self._dragging:
            self.drag_moved.emit(e.globalPosition().toPoint())
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        was = self._dragging
        self._press = None
        self._dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        if was:
            self.drag_finished.emit(e.globalPosition().toPoint())
            return
        super().mouseReleaseEvent(e)


def separator_colour() -> QColor:
    """A neutral grey that stands out from the ground between the phones, chosen from the theme in force NOW. (The palette's "mid" colour was nearly the same tone as the
    dark ground, so the lines could not be seen; and a widget with a style sheet keeps the palette it was made with.)"""
    dark = QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
    return QColor(160, 160, 160) if dark else QColor(120, 120, 120)


class Cell(QFrame):
    """One phone in the grid: header, then the phone's own tab."""

    def __init__(self, tab: PhoneTab):
        super().__init__()
        self.setObjectName("cell")
        self.tab = tab
        self.serial = tab.device.serial
        self.header = Header(self.serial, shorten(tab.device.title, 40))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(0)
        lay.addWidget(self.header)
        lay.addWidget(tab, 1)
        self.setProperty("selected", False)
        self.setProperty("dropping", False)

    def _flag(self, name: str, on: bool):
        if self.property(name) == on:
            return
        self.setProperty(name, on)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()                    # a new style alone asks for no repaint: without this the frame changed only when something else (a new picture from the phone) redrew it

    def set_selected(self, on: bool):
        self._flag("selected", on)

    def set_dropping(self, on: bool):
        self._flag("dropping", on)


class _Surface(QWidget):
    """The ground the cells stand on: as big as the room, or bigger when the chosen layout needs more room than there is (then the view scrolls). It draws the thin lines
    between the phones."""

    def __init__(self, owner):
        super().__init__()
        self._owner = owner
        self.setAutoFillBackground(False)

    def paintEvent(self, event):                                      # noqa: N802 (Qt name)
        lines = self._owner.separators()
        if lines:
            painter = QPainter(self)
            painter.setPen(QPen(separator_colour(), 1))
            painter.drawLines(lines)
            painter.end()


class MultiView(QWidget):
    selected_changed = Signal(object)            # the PhoneTab that is selected now (or None)
    close_requested = Signal(str)                # the user closed a phone from its header
    layout_changed = Signal()                    # the order or the focus changed (menus follow)
    tear_requested = Signal(str, QPoint)         # a phone's header was dragged out of the main window and dropped outside it: (serial, global position)

    def __init__(self):
        super().__init__()
        looks.sheet(self, CELL_STYLE)
        QApplication.instance().paletteChanged.connect(self._follow_theme)      # (a styled widget is told nothing about a change of theme)
        self._cells: dict[str, Cell] = {}
        self._order: list[str] = []              # serials, left to right and top to bottom
        self._arrived: list[str] = []            # the order the phones came in (what "automatic" means)
        self._selected: str | None = None
        self._focused: str | None = None
        self._lost: set[str] = set()
        self._drag: dict | None = None            # the move in progress: {serial, ghost, veil, offset, target}
        self._animating = 0                       # slides still running
        self.setMinimumSize(160, 160)
        self._scroll = QScrollArea(self)                         # the cells stand on a surface that may be bigger than the room (layouts other than automatic keep a minimum cell size)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(False)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self._scroll.viewport().setAutoFillBackground(False)
        self._surface = _Surface(self)
        self._scroll.setWidget(self._surface)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout_setting.changed.connect(self.relayout)            # the layout was chosen in the menu or in Settings: the same phones, other places (nothing is reconnected)
        self._note = EmptyState(self)                            # shown while no phone is here (it goes away when the first phone joins; multi_empty.py)
        self._center = None                                      # KASA Control Center (another arm's widget, given by the workspace): in place of the note while every phone has a window of its own
        self._windowed = 0
        self._in_tabs = 0                                        # phones that have a tab of their own

    # ---- who is here ----------------------------------------------------------------------------------------------------

    def serials(self) -> list[str]:
        return list(self._order)

    def has(self, serial: str) -> bool:
        return serial in self._cells

    def count(self) -> int:
        return len(self._cells)

    def tabs(self) -> list[PhoneTab]:
        return [self._cells[s].tab for s in self._order]

    def tab_for(self, serial: str) -> PhoneTab | None:
        cell = self._cells.get(serial)
        return cell.tab if cell is not None else None

    def add_tab(self, tab: PhoneTab):
        serial = tab.device.serial
        if serial in self._cells:
            return
        cell = Cell(tab)
        cell.setParent(self._surface)
        cell.header.drag_started.connect(lambda pos, s=serial: self._drag_begin(s, pos))
        cell.header.drag_moved.connect(self._drag_move)
        cell.header.drag_finished.connect(self._drag_end)
        cell.header.focus_button.clicked.connect(lambda _c=False, s=serial: self.focus(None if self._focused == s else s))
        cell.header.close_button.clicked.connect(lambda _c=False, s=serial: self.close_requested.emit(s))
        tab.set_embedded(True, lambda s=serial: self._selected == s and self.isVisible())
        tab.fit.peers = lambda s=serial: [c.tab.fit for k, c in self._cells.items() if k != s and c.isVisible()]
        self._cells[serial] = cell
        self._arrived.append(serial)
        saved = load_order()
        by_print = {fingerprint(s): s for s in self._arrived}
        wanted = [by_print[f] for f in saved if f in by_print]
        self._order = merge_order(wanted, self._arrived)          # the user's order first, the newcomer after it
        cell.show()
        tab.show()
        if self._selected is None or self._selected not in self._cells:
            self.select(serial)
        self.relayout()
        self.layout_changed.emit()

    def take_tab(self, serial: str) -> PhoneTab | None:
        """The phone leaves the grid (it goes to a tab or a window of its own, or it is closed). Its connection is not touched."""
        cell = self._cells.pop(serial, None)
        if cell is None:
            return None
        tab = cell.tab
        tab.set_embedded(False, None)
        tab.fit.peers = None
        tab.setParent(None)
        cell.hide()
        cell.deleteLater()
        self._order = [s for s in self._order if s != serial]
        self._arrived = [s for s in self._arrived if s != serial]
        self._lost.discard(serial)
        if self._focused == serial:
            self._focused = None
        if self._selected == serial:
            self._selected = None
            self.select(self._order[0] if self._order else None)
        self.relayout()
        self.layout_changed.emit()
        return tab

    def set_lost(self, serial: str, lost: bool):
        cell = self._cells.get(serial)
        if cell is None:
            return
        (self._lost.add if lost else self._lost.discard)(serial)
        title = shorten(cell.tab.device.title, 40)
        cell.header.set_title(tr("tab.lost", name=title) if lost else title)

    def set_windowed(self, count: int):
        """How many phones are mirrored in windows of their own (the empty view says so and says they can be brought here)."""
        self._note.set_windowed(count)
        self._windowed = count
        self._place_note(not self._cells)

    def set_in_tabs(self, count: int) -> None:
        if count != self._in_tabs:
            self._in_tabs = count
            self._place_note(not self._cells)

    def set_center(self, widget) -> None:
        """KASA Control Center takes the empty view when every mirrored phone has a window of its own (and the user has not turned that off in Settings)."""
        self._center = widget
        widget.setParent(self)
        widget.hide()
        self._place_note(not self._cells)

    def center_shown(self) -> bool:
        return self._center is not None and self._center.isVisibleTo(self)

    def _place_note(self, empty: bool) -> None:
        """While no phone is in the grid: the Control Center (phones in windows of their own, not turned off) or else the note."""
        center = self._center is not None and empty and self._windowed > 0 and self._in_tabs == 0 and layout_setting.center
        self._note.setVisible(empty and not center)
        self._note.setGeometry(self.rect())
        if self._center is not None:
            self._center.setVisible(center)
            self._center.setGeometry(self.rect())
            if center:
                self._center.raise_()

    def retranslate(self):
        self._note.retranslate()
        for serial, cell in self._cells.items():
            cell.header.retranslate(self._focused == serial)
            self.set_lost(serial, serial in self._lost)

    # ---- selection and focus -------------------------------------------------------------------------------------------

    @property
    def selected(self) -> str | None:
        return self._selected

    @property
    def focused(self) -> str | None:
        return self._focused

    def selected_tab(self) -> PhoneTab | None:
        return self.tab_for(self._selected) if self._selected else None

    def select(self, serial: str | None):
        if serial == self._selected and (serial is None or serial in self._cells):
            return
        self._selected = serial if serial in self._cells else None
        for s, cell in self._cells.items():
            cell.set_selected(s == self._selected)
        if self._selected is not None and self._focused is None:
            self._scroll.ensureWidgetVisible(self._cells[self._selected], 12, 12)      # a phone selected beyond the room (the layout scrolls) is brought into view
        self.selected_changed.emit(self.selected_tab())

    def focus(self, serial: str | None):
        """One phone fills the whole area (serial), or back to the grid (None). Nothing disconnects: the other phones keep running behind it."""
        if serial is not None and serial not in self._cells:
            return
        self._focused = serial
        if serial is not None:
            self.select(serial)
        for s, cell in self._cells.items():
            cell.header.retranslate(serial == s)
        self.relayout()
        self.layout_changed.emit()

    # ---- the order ------------------------------------------------------------------------------------------------------

    def _cell_at(self, local: QPoint) -> str | None:
        for serial, cell in self._cells.items():
            if cell.isVisible() and cell.geometry().contains(local):
                return serial
        return None

    def _drag_begin(self, serial: str, global_pos: QPoint):
        """A header was dragged: the phone's small live picture (the common drag preview: the picture this phone's canvas already has, nothing is asked of the phone) follows
        the mouse, a veil shades the phone it came from. The connections are not touched."""
        cell = self._cells.get(serial)
        if cell is None or self._drag is not None or self._focused is not None:
            return
        tab = cell.tab
        session = TearSession(self.window(), lambda side: tab.canvas.thumbnail(side), tab.device.title)
        session.update(global_pos)
        veil = Veil(cell)
        veil.show()
        veil.raise_()
        self._drag = {"serial": serial, "veil": veil, "target": None, "tear": session}

    def _drag_move(self, global_pos: QPoint):
        d = self._drag
        if d is None:
            return
        local = self._surface.mapFromGlobal(global_pos)
        target = self._cell_at(local)
        if target == d["serial"]:
            target = None
        if d["tear"].update(global_pos, also_valid=target is not None):          # (outside the main window the border says a window of its own, and no place is marked)
            target = None
        if target != d["target"]:
            if d["target"] in self._cells:
                self._cells[d["target"]].set_dropping(False)
            if target is not None:
                self._cells[target].set_dropping(True)               # the place it would land in is marked softly
            d["target"] = target

    def _drag_end(self, global_pos: QPoint):
        d, self._drag = self._drag, None
        if d is None:
            return
        local = self._surface.mapFromGlobal(global_pos)
        d["tear"].update(global_pos)
        tear = d["tear"].finish()                                       # dropped outside the main window (and not cancelled with Esc); the preview is gone
        cancelled = d["tear"].cancelled
        target = None if (tear or cancelled) else self._cell_at(local)
        for cell in self._cells.values():
            cell.set_dropping(False)
        d["veil"].deleteLater()
        if tear:
            serial = d["serial"]
            QTimer.singleShot(0, lambda: self.tear_requested.emit(serial, global_pos))
            return
        if target is not None and target != d["serial"]:
            self.swap(d["serial"], target, animate=True)            # the two phones slide to their new places

    def swap(self, dragged: str, target: str, animate: bool = False):
        """The dragged phone and `target` change places; the new order is remembered. With `animate` the two phones slide to their new places."""
        if dragged not in self._order or target not in self._order or dragged == target:
            return
        before = {s: self._cells[s].pos() for s in (dragged, target)}
        i, j = self._order.index(dragged), self._order.index(target)
        self._order[i], self._order[j] = self._order[j], self._order[i]
        save_order([fingerprint(s) for s in self._order])
        self.relayout()
        if animate:
            for serial, old in before.items():
                cell = self._cells[serial]
                final = cell.geometry()
                cell.move(old)                                      # (same size, so only the place is animated: the picture is not resized on the way)
                self._animating += 1
                slide(cell, final.topLeft(), lambda c=cell, g=final: self._slid(c, g))
        self.layout_changed.emit()

    def _slid(self, cell: QFrame, final: QRect):
        self._animating = max(0, self._animating - 1)
        if cell in self._cells.values():
            cell.setGeometry(final)
            self.update()

    def reset_order(self):
        """Back to the automatic arrangement: the order the phones came in (the remembered order is forgotten)."""
        save_order([])
        self._order = list(self._arrived)
        self.relayout()
        self.layout_changed.emit()

    def is_custom(self) -> bool:
        return self._order != self._arrived

    # ---- layout --------------------------------------------------------------------------------------------------------

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._scroll.setGeometry(self.rect())
        self.relayout()

    def set_empty_note(self, shown: bool):
        self._place_note(shown)

    def relayout(self):
        if self._animating:
            for cell in self._cells.values():
                anim = getattr(cell, "_slide", None)
                if anim is not None:
                    anim.stop()
            self._animating = 0
        self._place_note(not self._cells)
        if not self._cells:
            return
        self._scroll.setGeometry(self.rect())
        if self._focused in self._cells:
            for s, cell in self._cells.items():
                cell.setVisible(s == self._focused)
            self._bars(False, False)
            self._surface.resize(self.size())
            self._cells[self._focused].setGeometry(self._surface.rect())
            return
        for cell in self._cells.values():
            cell.show()
        bar = self._scroll.verticalScrollBar().sizeHint().width()
        rects, width, height, sideways, updown = layout_cells(len(self._order), self.width(), self.height(), layout_setting.mode, layout_setting.columns, bar, GAP, self._aspect())
        self._bars(sideways, updown)
        self._surface.resize(width, height)
        for serial, rect in zip(self._order, rects):
            self._cells[serial].setGeometry(rect)
        self._surface.update()                                         # the separators follow the cells

    def _bars(self, sideways: bool, updown: bool):
        """The scroll bars show only when the chosen layout needs more room than there is."""
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if sideways else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if updown else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def _aspect(self) -> float:
        """The typical picture shape (width / height) of the phones here, from what they really send; a phone that sent nothing yet counts as a portrait phone."""
        shapes = []
        for cell in self._cells.values():
            size = getattr(cell.tab.canvas, "rotated_native_size", None)
            w, h = size() if size is not None else (0, 0)
            if w and h:
                shapes.append(w / h)
        return sum(shapes) / len(shapes) if shapes else PORTRAIT

    def sizeHint(self):
        return QSize(900, 600)

    # ---- the thin lines between the phones ------------------------------------------------------------------------------

    def separators(self) -> list[QLine]:
        """One thin line in the middle of every gap between two neighbouring cells (side by side or one above the other); none while one phone is focused."""
        rects = [c.geometry() for c in self._cells.values() if not c.isHidden()]
        lines = []
        for a in rects:
            for b in rects:
                gap_x, gap_y = b.left() - a.right() - 1, b.top() - a.bottom() - 1
                top, bottom = max(a.top(), b.top()), min(a.bottom(), b.bottom())
                left, right = max(a.left(), b.left()), min(a.right(), b.right())
                if 0 <= gap_x <= GAP + 2 and bottom > top:
                    x = a.right() + 1 + gap_x // 2
                    lines.append(QLine(x, top + 4, x, bottom - 4))
                if 0 <= gap_y <= GAP + 2 and right > left:
                    y = a.bottom() + 1 + gap_y // 2
                    lines.append(QLine(left + 4, y, right - 4, y))
        return lines

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.ApplicationPaletteChange, QEvent.Type.PaletteChange):
            self._surface.update()                                     # the lines follow a change of theme
        super().changeEvent(event)

    def _follow_theme(self, *_palette):
        """A widget with a style sheet, and everything inside it, keeps the colours it was styled with: after a change of theme the names above the phones stayed in the
        old theme's text colour (hardly readable on the light theme). Styling the view again takes the colours in force now; then the header icons are drawn again."""
        looks.sheet(self, CELL_STYLE)
        for cell in self._cells.values():
            cell.header.refresh_icons()
        self._note.refresh_icon()
        self._surface.update()

    # ---- who the user is working with -----------------------------------------------------------------------------------

    def showEvent(self, event):
        super().showEvent(event)
        QApplication.instance().installEventFilter(self)

    def hideEvent(self, event):
        QApplication.instance().removeEventFilter(self)
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        """A click or a key press inside a cell selects that phone (and gives its picture the keyboard), wherever in the cell it was."""
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn) and isinstance(watched, QWidget) and self.isAncestorOf(watched):
            for serial, cell in self._cells.items():
                if cell.isAncestorOf(watched) or cell is watched:
                    if serial != self._selected:
                        self.select(serial)
                    if event.type() == QEvent.Type.MouseButtonPress:
                        cell.tab.canvas.setFocus()                 # the keyboard goes to the phone that was clicked, even when a toolbar button took the click
                    break
        return False
