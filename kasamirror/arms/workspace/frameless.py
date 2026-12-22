# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The frameless look of a phone's own window (CERCEVESIZ-GORUNUM-01): no title, menu, tool or status bar, only the live picture inside a 2 px frame in the theme's accent colour.

Nothing about the phone changes: the same window (its handle is kept), the same widgets, the same connection; bars are only hidden. The frame is where the window is held:
  * the outermost few pixels and the corners resize it, the band just inside them moves it (the pointer's shape says which). Both are handed to Windows' own move and size loop
    (startSystemMove / startSystemResize), so the aspect lock and the magnetic windows get the very same messages as with a normal frame;
  * a right click on the frame, the shortcut (Alt+B), the Görünüm menu entry, KASA Control Center and Settings bring the normal look back.
Each phone's window has its own switch (the QAction "window.bare" of that phone). It is usable only while the phone is in a window of its own, and it lasts as long as that window."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QRegion
from PySide6.QtWidgets import QMenu, QWidget

from ...ports import Action
from . import magnet_win32 as w32

ACTION = "window.bare"
FRAME = 2                   # the visible line (logical pixels)
SIZE_BAND = 3               # from the outer edge: resizes
GRIP = 7                    # from the outer edge: everything inside SIZE_BAND up to here moves the window
CORNER = 14                 # this near a corner (along the ring) a press resizes in two directions


def bare_action(on_toggle) -> Action:
    """The switch each phone offers (phone_tab.py); disabled until the phone has a window of its own."""
    return Action(ACTION, "window.bare_tip", order=37, shortcut="Alt+B", checkable=True, checked=False, enabled=False, on_toggle=on_toggle, where="menu", group="view")


def zone(x: int, y: int, w: int, h: int):
    """What a press at (x, y) of a w × h window does: the Qt edges to resize, or None to move. Corners first, then the outermost band."""
    left, right = x < CORNER, x >= w - CORNER
    top, bottom = y < CORNER, y >= h - CORNER
    edge = Qt.Edge(0)
    if (left or right) and (top or bottom):
        edge = (Qt.Edge.LeftEdge if left else Qt.Edge.RightEdge) | (Qt.Edge.TopEdge if top else Qt.Edge.BottomEdge)
    elif x < SIZE_BAND:
        edge = Qt.Edge.LeftEdge
    elif x >= w - SIZE_BAND:
        edge = Qt.Edge.RightEdge
    elif y < SIZE_BAND:
        edge = Qt.Edge.TopEdge
    elif y >= h - SIZE_BAND:
        edge = Qt.Edge.BottomEdge
    return edge if edge != Qt.Edge(0) else None


def cursor_for(edge) -> Qt.CursorShape:
    if edge is None:
        return Qt.CursorShape.SizeAllCursor
    E = Qt.Edge
    if edge in (E.LeftEdge | E.TopEdge, E.RightEdge | E.BottomEdge):
        return Qt.CursorShape.SizeFDiagCursor
    if edge in (E.RightEdge | E.TopEdge, E.LeftEdge | E.BottomEdge):
        return Qt.CursorShape.SizeBDiagCursor
    return Qt.CursorShape.SizeHorCursor if edge in (E.LeftEdge, E.RightEdge) else Qt.CursorShape.SizeVerCursor


class BareFrame(QWidget):
    """A ring over the window's edge: it paints the 2 px line and takes the presses of the frame; the middle of the window is not covered (its mask), so the mouse reaches the phone."""

    def __init__(self, window):
        super().__init__(window)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.recording = False

    def place(self) -> None:
        r = self.parentWidget().rect()
        self.setGeometry(r)
        ring = QRegion(r).subtracted(QRegion(r.adjusted(GRIP, GRIP, -GRIP, -GRIP)))
        self.setMask(ring)
        self.raise_()

    def mouseMoveEvent(self, e):                                # noqa: N802 (Qt name)
        p = e.position().toPoint()
        self.setCursor(cursor_for(zone(p.x(), p.y(), self.width(), self.height())))

    def mousePressEvent(self, e):                               # noqa: N802
        handle = self.window().windowHandle()
        if e.button() != Qt.MouseButton.LeftButton or handle is None:
            return
        p = e.position().toPoint()
        edge = zone(p.x(), p.y(), self.width(), self.height())
        if edge is None:
            handle.startSystemMove()
        else:
            handle.startSystemResize(edge)

    def contextMenuEvent(self, e):                              # noqa: N802
        act = self.window().tab.action_map().get(ACTION)
        if act is not None:
            menu = QMenu(self)
            menu.addAction(act)
            menu.exec(e.globalPos())

    def paintEvent(self, _event):                               # noqa: N802
        """The line: the theme's accent, red while this phone is being recorded (the recording bar is hidden in this look)."""
        p = QPainter(self)
        color = QColor("#d32f2f") if self.recording else self.palette().color(QPalette.ColorRole.Highlight)
        r = self.rect()
        for side in (QRect(0, 0, r.width(), FRAME), QRect(0, r.height() - FRAME, r.width(), FRAME), QRect(0, 0, FRAME, r.height()), QRect(r.width() - FRAME, 0, FRAME, r.height())):
            p.fillRect(side, color)
        p.end()


class BareWindowMixin:
    """For FloatingWindow (it has `tab`, a menu bar and the magnet hook)."""
    bare = False
    _frame: BareFrame | None = None
    _bars = (0, 0, 0, 0)

    def _picture_on_screen(self) -> tuple:
        """The picture's rectangle in the screen's real pixels, asked of Windows: (left, top, right, bottom)."""
        canvas, ratio = self.tab.canvas, self.devicePixelRatioF()
        at = canvas.mapTo(self, QPoint(0, 0))
        left, top = w32.client_origin(int(self.winId()))
        left, top = left + round(at.x() * ratio), top + round(at.y() * ratio)
        return (left, top, left + round(canvas.width() * ratio), top + round(canvas.height() * ratio))

    def set_bare(self, on: bool) -> None:
        """Into or out of the frameless look. The picture stays where it is, at its size: the window closes around it or opens up again. Joined windows are put flush again afterwards.
        The window's rectangle is set in real pixels: Qt's own idea of the title bar is not up to date at the moment the style changes (the picture shrank at every return)."""
        on = bool(on)
        handle = self.windowHandle()
        if on == self.bare or handle is None or (on and (self.isFullScreen() or self.isMaximized())):
            self._tick_bare()
            return
        hwnd = int(self.winId())
        self.place_quietly()
        picture = self._picture_on_screen()
        if self.magnet is not None:
            self.magnet.turning(self)                        # note where the joined windows are: the links are kept through the change of size
        if on:
            self._bars = tuple(abs(a - b) for a, b in zip(picture, w32.window_rect(hwnd)))     # how far the normal window reaches beyond the picture: left, top, right, bottom
        self.bare = on
        self.tab.set_bare(on)
        self.menuBar().setVisible(not on)
        handle.setFlag(Qt.WindowType.FramelessWindowHint, on)          # the same native window: the style changes, nothing is made again
        if on:
            if self._frame is None:
                self._frame = BareFrame(self)
            self._frame.recording = bool(self.tab.badge.text())
            line = round(FRAME * self.devicePixelRatioF())
            around = (line, line, line, line)
        else:
            around = self._bars
        if self._frame is not None:
            self._frame.setVisible(on)
        self.layout().activate()
        self.tab.layout().activate()
        w32.set_window_rect(hwnd, w32.to_window(picture, around))
        if on:
            self._frame.place()
        self._tick_bare()
        self.tab.canvas.setFocus()

    def _phone_shaped(self, rect: tuple) -> tuple:
        """The largest rectangle of the phone's shape in the middle of `rect` (the picture area may be wider: a window is never narrower than its tool bar)."""
        rw, rh = self.tab.canvas.rotated_native_size()
        if not rw or not rh:
            return rect
        scale = min((rect[2] - rect[0]) / rw, (rect[3] - rect[1]) / rh)
        w, h = round(rw * scale), round(rh * scale)
        left, top = rect[0] + (rect[2] - rect[0] - w) // 2, rect[1] + (rect[3] - rect[1] - h) // 2
        self.tab.fit.fill()
        return (left, top, left + w, top + h)

    def _tick_bare(self) -> None:
        act = self.tab.action_map().get(ACTION)
        if act is not None and act.isChecked() != self.bare:
            act.setChecked(self.bare)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        if self.bare and self._frame is not None:
            self._frame.place()
