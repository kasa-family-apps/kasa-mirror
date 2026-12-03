# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One place keeps every window of the program on the screen it is on: the main window, a phone's own window, Settings, the file window and the dialogs. It watches the whole
application, so a new window needs nothing of its own.

  * A window that opens is put wholly inside the free area of its screen (made smaller first when it is bigger than that area).
  * Moved to another screen, or the screens, their resolution or their scale changed: a window that is now bigger than the screen is made to fit, once the user has let go of it.
    Where the user put a window is otherwise respected: it is brought back only when its title bar cannot be reached, or (after a screen change) when it is mostly out of sight.
  * The size a window was made smaller from is remembered: on a screen with room for it again it comes back, unless the user chose another size meanwhile.
  * A window showing a phone's picture is sized by the picture's own rules (window_fit.keep_inside): its shape and zoom stay.
Full-screen, maximized and minimized windows are Windows' business. Menus, balloons and the frameless helpers (snipping, drag pictures, magnet lines) are not touched."""
from __future__ import annotations

import weakref

from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget

from ...host import windows
from ...ports import resizing
from .window_layout import centred, clamp_into

TITLED = (Qt.WindowType.Window, Qt.WindowType.Dialog, Qt.WindowType.Tool, Qt.WindowType.Sheet)      # the kinds of window that have a title bar
BORDER = 12                  # Windows counts a border one cannot see as part of a window: this much over the edge is not "outside"
VISIBLE_SHARE = 0.9          # after a screen change, below this share of the frame inside a screen's free area the window is brought back
TITLE_REACH = 120            # this much of the title bar's width on some screen is enough to take hold of the window
SETTLE_MS = 400              # Windows sends several changes for one screen event, and a drag ends when the button is let go: act then, once

SHOWN, MOVED, SCREENS = "shown", "moved", "screens"


def _area(r: QRect) -> int:
    return max(0, r.width()) * max(0, r.height())


def managed(win: QWidget) -> bool:
    return win.isWindow() and win.windowType() in TITLED and not win.windowFlags() & Qt.WindowType.FramelessWindowHint


def screen_of(frame: QRect, screens: list):
    """The screen that holds the window's middle; else the one that holds most of it; else None (it is on no screen)."""
    for screen in screens:
        if screen.geometry().contains(frame.center()):
            return screen
    best = max(screens, key=lambda s: _area(frame.intersected(s.availableGeometry())))
    return best if _area(frame.intersected(best.availableGeometry())) else None


def outside(frame: QRect, free: QRect) -> bool:
    return (frame.left() < free.left() - BORDER or frame.right() > free.right() + BORDER
            or frame.top() < free.top() or frame.bottom() > free.bottom() + BORDER)


def too_big(frame: QRect, free: QRect) -> bool:
    return frame.width() > free.width() + 2 * BORDER or frame.height() > free.height() + BORDER


def title_reachable(frame: QRect, screens: list) -> bool:
    for screen in screens:
        free = screen.availableGeometry()
        strip = QRect(frame.x(), frame.y(), frame.width(), 24).intersected(free)
        if strip.width() >= min(TITLE_REACH, frame.width()) and strip.height() >= 12:
            return True
    return False


def spans_screens(frame: QRect, screens: list) -> bool:
    """The user stretched the window across screens of one scale and all of it can be seen: that is a choice, not an overflow."""
    parts = [(s.devicePixelRatio(), _area(frame.intersected(s.availableGeometry()))) for s in screens]
    used = [(dpr, area) for dpr, area in parts if area]
    return len(used) > 1 and len({dpr for dpr, _ in used}) == 1 and sum(a for _, a in used) >= 0.98 * _area(frame)


def smallest(win: QWidget) -> QSize:
    """The smallest size Qt lets this window have: the minimum the program set, else (for a side it set none) what the content asks for."""
    least, hint = win.minimumSize(), win.minimumSizeHint()
    return QSize(least.width() or max(0, hint.width()), least.height() or max(0, hint.height()))


def preferred_size(win: QWidget) -> QSize:
    """The size to remember for a window: the one it was made smaller from while it still has the size it was given for a small screen."""
    wanted, given = win.property("kasaWanted"), win.property("kasaGiven")
    return wanted if wanted is not None and given == win.size() else win.size()


def fit(win: QWidget, reason: str = SHOWN) -> bool:
    """Bring one window inside its screen by the rules above. Returns True when it was moved or resized."""
    if not win.isVisible() or win.isFullScreen() or win.isMaximized() or win.isMinimized():
        return False
    screens = QGuiApplication.screens()
    frame = QRect(win.frameGeometry())
    if not screens or _area(frame) == 0:
        return False
    screen = screen_of(frame, screens)
    lost = screen is None
    free = (screen or QGuiApplication.primaryScreen()).availableGeometry()
    before = QSize(win.size())
    room = QSize(free.width() - (frame.width() - win.width()), free.height() - (frame.height() - win.height()))      # the largest content this screen holds
    oversize = too_big(frame, free) and not (reason == MOVED and spans_screens(frame, screens))
    picture = getattr(win, "fit_picture", None)
    if not (picture is not None and picture(oversize)):
        wanted = preferred_size(win)
        remembered = wanted != win.size()
        if oversize or remembered:
            target = wanted.boundedTo(room).expandedTo(smallest(win))
            if target != win.size():
                win.resize(target)
            smaller = target != wanted
            win.setProperty("kasaWanted", wanted if smaller else None)
            win.setProperty("kasaGiven", QSize(win.size()) if smaller else None)
    resized = win.size() != before
    frame = QRect(win.frameGeometry())
    place = None
    if lost:
        place = centred(frame.size(), free)
    elif resized:
        place = clamp_into(frame, free)          # a window just made to fit is put wholly inside
    elif outside(frame, free):
        shown_share = max(_area(frame.intersected(s.availableGeometry())) for s in screens) / _area(frame)
        if reason == SHOWN or not title_reachable(frame, screens) or (reason == SCREENS and shown_share < VISIBLE_SHARE):
            place = clamp_into(frame, free)
    if place is not None and place != frame.topLeft():
        win.move(place)
        return True
    return resized


def keep_on_screen(win: QWidget) -> bool:
    """For a window the program has just placed itself."""
    return fit(win, SHOWN)


class ScreenKeeper(QObject):
    """The one watcher (it lives with the application)."""

    def __init__(self, app: QApplication):
        super().__init__(app)
        self._waiting: dict[int, tuple[weakref.ref, str]] = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SETTLE_MS)
        self._timer.timeout.connect(self._settled)
        self._stopped = False
        resizing.changed.connect(self._edge)
        self._links = [app.screenAdded.connect(self._added), app.screenRemoved.connect(self._screens), app.primaryScreenChanged.connect(self._screens)]
        for screen in app.screens():
            self._watch(screen)
        app.installEventFilter(self)

    def _edge(self, held: bool) -> None:
        """While an edge is held no window is being shown: the watcher (called for every event of the program) rests, and is back when the edge is let go."""
        if not self._stopped:
            app = QApplication.instance()
            app.removeEventFilter(self) if held else app.installEventFilter(self)

    def _watch(self, screen):
        self._links += [screen.geometryChanged.connect(self._screens), screen.availableGeometryChanged.connect(self._screens), screen.logicalDotsPerInchChanged.connect(self._screens)]

    def stop(self) -> None:
        """The program ends: Qt must not call into Python while both are taken apart, so the application is no longer watched and every signal is let go."""
        if self._stopped:
            return
        self._stopped = True
        self._timer.stop()
        self._waiting.clear()
        QApplication.instance().removeEventFilter(self)
        for link in self._links:
            try:
                QObject.disconnect(link)
            except (RuntimeError, TypeError):             # the screen it belonged to is gone already
                pass
        self._links = []

    def _added(self, screen):
        self._watch(screen)
        self._screens()

    def _screens(self, *_args):
        for win in QApplication.topLevelWidgets():
            if win.isVisible() and managed(win):
                self.later(win, SCREENS)

    def eventFilter(self, watched, event):                             # noqa: N802 (Qt name)
        if event.type() == QEvent.Type.Show and isinstance(watched, QWidget) and not event.spontaneous() and managed(watched):
            handle = watched.windowHandle()
            if handle is not None and not watched.property("kasaKept"):
                watched.setProperty("kasaKept", True)
                ref = weakref.ref(watched)
                self._links.append(handle.screenChanged.connect(lambda _screen, r=ref: self._moved(r)))
            ref = weakref.ref(watched)
            QTimer.singleShot(0, self, lambda r=ref: self._now(r, SHOWN))      # after the window placed itself, before the user sees it elsewhere
        return False

    def _moved(self, ref):
        win = ref()
        if win is not None:
            self.later(win, MOVED)

    def later(self, win: QWidget, reason: str):
        if reason == SCREENS or id(win) not in self._waiting:
            self._waiting[id(win)] = (weakref.ref(win), reason)
        self._timer.start()

    def _now(self, ref, reason: str):
        win = ref()
        if win is not None:
            try:
                fit(win, reason)
            except RuntimeError:                  # the window was deleted meanwhile
                pass

    def _settled(self):
        if windows.mouse_button_down():           # still being dragged or resized: wait until it is let go
            self._timer.start()
            return
        waiting, self._waiting = self._waiting, {}
        for ref, reason in waiting.values():
            self._now(ref, reason)


_keeper: "weakref.ref | None" = None


def stop_watching() -> None:
    """The program ends: the watcher is let go (a later watch_windows makes a new one)."""
    global _keeper
    found = _keeper() if _keeper is not None else None
    if found is not None:
        found.stop()
    _keeper = None


def watch_windows() -> ScreenKeeper:
    """Start the one watcher (asked for by whoever builds a window first; later calls give the same one)."""
    global _keeper
    app = QApplication.instance()
    found = _keeper() if _keeper is not None else None
    if found is None or found.parent() is not app:
        found = ScreenKeeper(app)
        _keeper = weakref.ref(found)
    return found
