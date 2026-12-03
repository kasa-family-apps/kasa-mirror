# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Pulling a phone out of the main window into a window of its own, and putting it back by dragging (PENCERE-SURUKLE-AYIR-BIRLESTIR-01).

Only the gestures live here; what happens to the phone (the same PhoneTab widget is moved, its connection, picture, sound and recording are never touched) is decided by
main_window.py. Three small parts:

  TearSession    one drag of a phone (from a tab, or from a phone card header): the phone's small live picture (drag_preview.py) follows the pointer, its border says whether the
                 drop would do something (outside the main window: a window of its own; over another card: the two change places; a margin keeps a short slip from counting),
                 Esc cancels it, the drop only counts when the pointer is outside and the drag was not cancelled.
  TabTearOff     watches the tab bar: a phone's tab dragged out of the main window.
  RejoinWatcher  watches a window of its own: dragged back over the main window (a zone marks where it would join), it asks to be put back. A cancelled move (Esc: Windows puts
                 the window back where it started), a resize and a release elsewhere change nothing.

All positions are global logical pixels, so several monitors with different Windows scales behave the same."""
from __future__ import annotations

import sys

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QFontMetrics, QGuiApplication, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QTabBar, QTabWidget, QWidget

from ...ports import looks, tr
from .drag_preview import DragPreview
from .scale import px

MARGIN = 28                    # the pointer must be this far (logical pixels) beyond the main window's edge: a slip over the edge is not a decision
ZONE_MARGIN = 6                # a window dragged back must be this far inside the main window to join it


def _quiet(fn):
    """An event filter that outlives its widgets (at shutdown) must not raise: it simply lets the event go on."""
    def wrapper(self, watched, event):
        try:
            return fn(self, watched, event)
        except RuntimeError:
            return False
    return wrapper


def is_outside(window: QWidget, global_pos: QPoint) -> bool:
    return not window.frameGeometry().adjusted(-px(MARGIN), -px(MARGIN), px(MARGIN), px(MARGIN)).contains(global_pos)


def button_down() -> bool:
    """Is a mouse button held right now? (While Windows moves a window by its title bar Qt hears no mouse events, so the real button state is asked.)"""
    if sys.platform == "win32":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            return bool(user32.GetAsyncKeyState(0x01) & 0x8000) or bool(user32.GetAsyncKeyState(0x02) & 0x8000)
        except Exception:
            pass
    return bool(QGuiApplication.mouseButtons() & (Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton))


class TearSession(QObject):
    """One outward drag. `update` is called on every move with the pointer, `finish` on the drop."""

    def __init__(self, window: QWidget, source, title: str):
        """`source(side)`: the phone's small picture (canvas.thumbnail); `title`: the phone's name (shown on a plain card until there is a picture)."""
        super().__init__(window)
        self._window = window
        self.preview = DragPreview(source, title)
        self.cancelled = False
        self.outside = False
        QApplication.instance().installEventFilter(self)

    def update(self, global_pos: QPoint, show: bool = True, also_valid: bool = False) -> bool:
        """The pointer moved. The preview follows it (`show`); its border is the accent colour when the drop would do something: outside the main window, or `also_valid`
        (over a card it would change places with). Returns True while the pointer is outside the main window."""
        self.outside = (not self.cancelled) and is_outside(self._window, global_pos)
        if show and not self.cancelled:
            self.preview.move_to(global_pos, self.outside or also_valid)
        else:
            self.preview.hide()
        return self.outside

    @_quiet
    def eventFilter(self, _watched, event):                         # noqa: N802 (Qt name)
        if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape and not self.cancelled:
            self.cancelled = True
            self.outside = False
            self.preview.hide()
        return False

    def finish(self) -> bool:
        """True when the drop should open a window of its own: the pointer is outside the main window and the drag was not cancelled."""
        QApplication.instance().removeEventFilter(self)
        self.preview.end()
        go = self.outside and not self.cancelled
        self.deleteLater()
        return go


class TabTearOff(QObject):
    """A phone's tab dragged out of the main window. `can_tear(widget)` says which tabs may leave (the device list and the multi view may not)."""
    tear_requested = Signal(object, QPoint)          # (the tab's widget, the global position of the drop)

    def __init__(self, tabs: QTabWidget, window: QWidget, can_tear, preview_of=None):
        """`preview_of(widget)` gives (source, title) for the preview of that tab's phone."""
        super().__init__(tabs)
        self._tabs, self._window, self._can_tear = tabs, window, can_tear
        self._preview_of = preview_of or (lambda _w: (lambda _side: None, ""))
        self._widget = None
        self._origin = -1
        self._session: TearSession | None = None
        tabs.tabBar().installEventFilter(self)

    @_quiet
    def eventFilter(self, _watched, event):                         # noqa: N802 (Qt name)
        t = event.type()
        bar: QTabBar = self._tabs.tabBar()
        if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            index = bar.tabAt(event.position().toPoint())
            widget = self._tabs.widget(index) if index >= 0 else None
            self._widget = widget if widget is not None and self._can_tear(widget) else None
            self._origin = index
        elif t == QEvent.Type.MouseMove and self._widget is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            pos = event.globalPosition().toPoint()
            bar_area = QRect(bar.mapToGlobal(QPoint(0, 0)), bar.size()).adjusted(-px(8), -px(14), px(8), px(14))
            away = not bar_area.contains(pos)                       # on the tab bar the tab is just being put in another place: the picture comes when it leaves the bar
            if self._session is None and away:
                source, title = self._preview_of(self._widget)
                self._session = TearSession(self._window, source, title)
            if self._session is not None:
                self._session.update(pos, show=away)
        elif t == QEvent.Type.MouseButtonRelease and self._widget is not None:
            widget, origin, session = self._widget, self._origin, self._session
            self._widget, self._session = None, None
            go = session.finish() if session is not None else False
            if go:
                pos = event.globalPosition().toPoint()
                QTimer.singleShot(0, lambda: self.tear_requested.emit(widget, pos))        # after the tab bar has finished with this click
            elif session is not None and session.cancelled:
                index = self._tabs.indexOf(widget)
                if index >= 0 and origin >= 0 and index != origin:
                    bar.moveTab(index, origin)                       # a cancelled drag leaves the tabs in the order they were in
        return False


class DropZone(QWidget):
    """Over the main window while a window of its own is dragged onto it: a dashed frame and a few words, so it is plain where it would join."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.hide()

    def paintEvent(self, _event):                                   # noqa: N802 (Qt name)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        accent = pal.color(QPalette.ColorRole.Highlight)
        fill = accent
        fill.setAlpha(46)
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        p.setBrush(fill)
        pen = QPen(accent, 2.5, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawRoundedRect(r, looks.radius(10), looks.radius(10))
        text = tr("tearoff.rejoin")
        fm = QFontMetrics(self.font())
        box = QRect(0, 0, min(self.width() - px(40), fm.horizontalAdvance(text) + px(36)), fm.height() + px(18))
        box.moveCenter(self.rect().center())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(box), looks.radius(box.height() / 2), looks.radius(box.height() / 2))
        p.setPen(pal.color(QPalette.ColorRole.HighlightedText))
        p.drawText(box, int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine), fm.elidedText(text, Qt.TextElideMode.ElideRight, box.width() - px(12)))


class RejoinWatcher(QObject):
    """Watches a window of its own. When the window is moved (by its title bar) and let go while the pointer is over the main window, `rejoin_requested` is sent.
    Only a real move counts: the size must be the same as at the start, the window must have ended somewhere else than it started (Esc during the move puts it back), and
    the pointer must be a little way inside the main window."""
    rejoin_requested = Signal()

    def __init__(self, window: QWidget, main, preview_of=None):
        """`preview_of()` gives (source, title): the small picture of this window's phone, shown at the pointer while it is over the main window."""
        super().__init__(window)
        self._win, self._main = window, main                  # main: () -> the main window
        self._preview_of = preview_of
        self._preview: DragPreview | None = None
        self._moving = False
        self._start_pos = QPoint()
        self._start_size = None
        self._zone: DropZone | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        window.installEventFilter(self)

    def _carried_by_main(self) -> bool:
        """The main window is being dragged and carries this window along (they are joined): the move is not the user's own drag of this window, so it can never be a rejoin."""
        mgr = getattr(self._win, "magnet", None)
        lead = mgr.leader() if mgr is not None else None
        return lead is not None and lead is not self._win and not getattr(lead, "magnet_can_rejoin", True)

    @_quiet
    def eventFilter(self, _watched, event):                       # noqa: N802 (Qt name)
        if event.type() == QEvent.Type.Move and not self._moving and button_down() and not self._carried_by_main():
            self._moving = True
            self._start_pos = event.oldPos()
            self._start_size = self._win.size()
            self._timer.start()
        return False

    def _over_main(self) -> bool:
        main = self._main()
        if main is None or not main.isVisible() or main.isMinimized():
            return False
        return main.frameGeometry().adjusted(px(ZONE_MARGIN), px(ZONE_MARGIN), -px(ZONE_MARGIN), -px(ZONE_MARGIN)).contains(QCursor.pos())

    def _follow(self, show: bool):
        """Over the main window the phone's small picture follows the pointer (where it would join); elsewhere the window itself is what is dragged."""
        if show and self._preview_of is not None:
            if self._preview is None:
                source, title = self._preview_of()
                self._preview = DragPreview(source, title)
            self._preview.move_to(QCursor.pos(), True)
        elif self._preview is not None:
            self._preview.end()
            self._preview = None

    def _real_move(self) -> bool:
        return self._win.size() == self._start_size and self._win.pos() != self._start_pos

    def _tick(self):
        if button_down():
            show = self._real_move() and self._over_main()
            main = self._main()
            if show and main is not None:
                if self._zone is None:
                    self._zone = DropZone(main)
                self._zone.setGeometry(main.rect())
                self._zone.show()
                self._zone.raise_()
            elif self._zone is not None:
                self._zone.hide()
            self._follow(show)
            return
        self._timer.stop()
        self._moving = False
        join = self._real_move() and self._over_main()
        self._follow(False)
        if self._zone is not None:
            self._zone.hide()
            self._zone.deleteLater()
            self._zone = None
        if join:
            QTimer.singleShot(0, self.rejoin_requested.emit)
