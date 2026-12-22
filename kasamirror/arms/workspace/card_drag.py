# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Drag & Mirror (DRAG-MIRROR-01): a ready phone's card on the device list is held with the mouse and dragged out of the main window; let go outside, the phone is mirrored in a
window of its own at that place (the main window then opens it as it opens any other independent window).

Only the gesture lives here, in the same shape as the other drags of a phone (tearoff.TearSession): a translucent preview of the phone follows the pointer (a phone-shaped card with
its name: there is no picture before the first frame, and nothing is asked of the phone), its border says whether the drop would do something, Esc cancels, a drop inside the
window or a drop with the pointer only slipped over the edge does nothing. The card's own buttons (Yansıt, the ×) and the double click are not touched: a drag starts only after the
pointer has moved the system's drag distance with the left button held on the card's own face. A card of a phone that is not ready, or whose window of its own is open already, cannot be dragged, so the
same phone is never mirrored twice (a phone that is mirrored in a tab or the grid can be pulled out into a window of its own the same way). The result is only a request (`drop_requested`); what is opened, and the check that it is not open already, belong to main_window.py."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

from .tearoff import TearSession, button_down

PREVIEW_OPACITY = 0.8          # the card preview is see-through: the desktop shows through it, so the place it will open at is plain


class CardDrag(QObject):
    drop_requested = Signal(object, QPoint)            # (the Device, the global position of the drop)

    def __init__(self, window: QWidget, can_drag, preview_of=None, parent=None):
        """`can_drag(device)`: True for a phone that may be dragged out now. `preview_of(device)` gives (source, title) of its preview: the live picture of a phone that is mirrored already,
        a plain card with its name for one that is not."""
        super().__init__(parent)
        self._window, self._can_drag = window, can_drag
        self._preview_of = preview_of or (lambda device: (lambda _side: None, device.title))
        self._press: tuple | None = None              # (card, device, the global position of the press)
        self._device = None
        self._session: TearSession | None = None
        self._gone = False                            # the pressed card was deleted (the list was refreshed) in the middle of the drag
        self._timer = QTimer(self)                    # then no release reaches it: the real button is asked for instead
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

    def attach(self, card: QWidget) -> None:
        card.installEventFilter(self)
        card.destroyed.connect(lambda _o=None, c=id(card): self._card_gone(c))

    def _card_gone(self, card_id: int) -> None:
        if self._press is not None and id(self._press[0]) == card_id:
            self._gone = True

    def dragging(self) -> bool:
        return self._session is not None

    def eventFilter(self, watched, event):             # noqa: N802 (Qt name)
        try:
            return self._filter(watched, event)
        except RuntimeError:                           # (a card that is being deleted)
            return False

    def _filter(self, card, event) -> bool:
        t = event.type()
        if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            child = card.childAt(event.position().toPoint())
            while child is not None and child is not card:
                if isinstance(child, QAbstractButton):                 # Yansıt and × keep their own clicks
                    self._press = None
                    return False
                child = child.parentWidget()
            device = getattr(card, "device", None)
            self._press = (card, device, event.globalPosition().toPoint()) if device is not None and self._can_drag(device) else None
        elif t == QEvent.Type.MouseMove and self._press is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            pos = event.globalPosition().toPoint()
            if self._session is None:
                if (pos - self._press[2]).manhattanLength() < QApplication.startDragDistance():
                    return False
                self._begin(self._press[1])
            self._session.update(pos)
        elif t == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton and self._press is not None:
            self._end(event.globalPosition().toPoint())
        return False

    def _begin(self, device) -> None:
        self._device = device
        source, title = self._preview_of(device)
        self._session = TearSession(self._window, source, title, opacity=PREVIEW_OPACITY)
        self._timer.start()

    def _tick(self) -> None:
        if self._session is None:
            self._timer.stop()
        elif not self._gone:
            return                                         # the card is there: its own release ends the drag
        elif button_down():
            self._session.update(QCursor.pos())            # (the pointer is followed although the card that was pressed is gone)
        else:
            self._end(QCursor.pos())

    def _end(self, pos: QPoint) -> None:
        session, device = self._session, self._device
        self._press, self._session, self._device, self._gone = None, None, None, False
        self._timer.stop()
        if session is None:
            return
        session.update(pos, show=False)                    # (outside or not, at the place of the release)
        if session.finish() and device is not None:
            QTimer.singleShot(0, lambda: self.drop_requested.emit(device, pos))

    def cancel(self) -> None:
        """The drag is dropped without a result (the window is closing)."""
        session = self._session
        self._press, self._session, self._device = None, None, None
        self._timer.stop()
        if session is not None:
            session.cancelled = True
            session.finish()
