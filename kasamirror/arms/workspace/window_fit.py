# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The window follows the phone's shape: zoom, fit to screen, full screen, and the aspect lock.

ONE RULE FOR EVERY SIZE (shown in the Görünüm menu):
  * 100 % is the phone's REAL size on this monitor: the phone's own screen panel (pixels and its real dots per inch from Android, not the
    logical density) against the monitor's physical size (what the monitor tells Windows). Menu, tabs and toolbar are NOT part of it: only the
    picture area is. When either size is not known, a comfortable size is the reference and the user may type the real diagonals in.
  * The zoom goes in steps of 25 % between 25 % and 200 %, all of them shares of that same reference.
  * "Ekrana sığdır" is the largest picture the screen allows, with MARGIN of free space on every side of the window.
  * A zoom is ALWAYS drawn at its real size. A picture that does not fit the screen is never shrunk: the window takes the largest area the
    screen allows (never beyond the monitor) and the picture is moved inside it (Space + drag, Space + wheel; two thin bars show where you
    are). A size smaller than the window can be is shown by drawing the picture smaller INSIDE the smallest window (the black area around
    it), so 50 % and 25 % always work.
  * The zoom belongs to the session and is never remembered. What is remembered between sessions is the window (its size and position); a
    remembered window is filled by the picture, else a new session starts at 100 %.
  * NO NEEDLESS BLACK EDGES: while the aspect lock is on, a window that is neither maximized nor full screen takes the picture's shape by itself
    after the first picture, another phone, a turn, a zoom, the end of an edge drag, and when a bar or menu around the picture grew or shrank: see
    _snap. Windows joined magnetically are sized by their group, not here. What cannot be avoided stays: a window can be no narrower than its tool
    bar, so a smaller picture the user zoomed to is drawn inside it.
The picture is always the phone's exact shape in whole pixels (see window_layout.exact_size)."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QObject, QRect, QSize, QTimer, Signal

from ...host import windows
from ...ports import Action, CanvasPort, resizing
from . import window_layout as wl
from .window_layout import clamp_into
from .window_memory import WindowMemory, load_aspect_lock, save_aspect_lock

STEPS = (25, 50, 75, 100, 125, 150, 175, 200)
TOLERANCE = 3                    # px: a picture area this close to the size we asked for is ours, not the user's drag


class _Changed(QObject):
    changed = Signal()


class _AreaWatch(QObject):
    """Says when the picture area changed size (also when the tab around it did not: its own tool bar or status line grew)."""
    def __init__(self, parent, then):
        super().__init__(parent)
        self._then = then

    def eventFilter(self, _watched, event):                            # noqa: N802 (Qt name)
        if event.type() == QEvent.Type.Resize:
            self._then()
        return False


class _LockSetting(QObject):
    """The one switch "Pencere oranını kilitle" (the window keeps the phone's shape), shared by every phone: the Görünüm menu of each phone and the Settings window show and set the
    same saved value, so a change made in one place appears in the others."""
    changed = Signal(bool)
    changing = Signal(bool)          # just BEFORE the value changes and the phone windows take their shapes: the magnetic windows note where everything is (to keep the joins afterwards)

    @property
    def enabled(self) -> bool:
        return load_aspect_lock()

    def set(self, on: bool):
        on = bool(on)
        if on == self.enabled:
            return
        self.changing.emit(on)
        save_aspect_lock(on)
        self.changed.emit(on)


lock_setting = _LockSetting()


class WindowFit:
    def __init__(self, tab, canvas: CanvasPort):
        self._tab = tab                  # the widget whose top-level window is resized
        self._canvas = canvas
        self.signals = _Changed()        # `changed`: the zoom, the window or the full-screen state changed (the menu row follows it)
        self._told = 0.0                 # when `changed` was last said while an edge was held (see note_resized)
        self._told_pending = False
        resizing.changed.connect(self._edge_let_go)
        self.locked = load_aspect_lock()  # on (default): the window keeps the device's shape when resized; the user may switch it off
        self.ready = False               # true once the first picture got its size: only then is a size the user chooses remembered
        self.basis = ""                  # how the first size was chosen: "saved", "real", "user" or "comfortable"
        self._portrait: bool | None = None
        self._zoom_size: QSize | None = None     # the size the picture was asked to have (None: it fills its area)
        self._asked: QSize | None = None         # the picture AREA we asked for last: a different size later is the user's own drag
        self._busy = False
        self._wanted: QSize | None = None        # the picture area before a smaller screen made it smaller ...
        self._fitted: QSize | None = None        # ... and the area it was given then (while it still has it, the user's own size is the wanted one)
        self.peers = None                # in the multi view: gives the zoom of the phones shown beside this one (zoom steps reach all of them)
        self.embedded = False            # in the multi view: the grid sizes the picture, this class leaves the window and the size memory alone
        self._save_timer = QTimer(tab)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(700)
        self._save_timer.timeout.connect(self._save_view)
        self._snap_timer = QTimer(tab)
        self._snap_timer.setSingleShot(True)
        self._snap_timer.setInterval(250)
        self._snap_timer.timeout.connect(self._snap)
        self._snaps: list[float] = []            # when the window was last reshaped by itself (it must never go on and on)
        self._seen: QSize | None = None          # the window's size at the last change of the picture area: the area changing alone is a bar or menu around it
        canvas.installEventFilter(_AreaWatch(tab, self._area_changed))

    def set_embedded(self, embedded: bool):
        self.embedded = embedded
        if embedded:
            self._zoom_size = None
            self._canvas.set_zoom_size(None)             # the picture fills its cell (its own shape kept)

    # --- the numbers -----------------------------------------------------------------------------------------------------

    def _chrome(self) -> QSize:
        """Everything around the picture area that takes room on the screen: toolbar, status line, menu bar, title bar and borders."""
        frame = self._tab.window().frameGeometry()
        return QSize(frame.width() - self._canvas.width(), frame.height() - self._canvas.height())

    def _free(self) -> QRect:
        return self._tab.window().screen().availableGeometry()

    def measures(self) -> tuple[float | None, float | None]:
        """The diagonals (inches) the user typed in for this monitor and this phone, or None for each that was not."""
        return (WindowMemory.load_monitor_diag(self._tab.window().screen().name()), WindowMemory.load_phone_diag(self._tab.device.serial))

    def reference(self) -> tuple[QSize, str] | None:
        """(what 100 % is: the picture size in device-independent pixels, basis "real" / "user" / "comfortable"), or None before the first picture."""
        rw, rh = self._canvas.rotated_native_size()
        if not rw:
            return None
        top = self._tab.window()
        mdiag, pdiag = self.measures()
        chrome = QSize(0, 0) if self.embedded else self._chrome()       # (a cell has no window of its own to take room: 100 % is the phone's real size)
        return wl.reference_size(top.screen(), self._free(), chrome, rw, rh, self._tab.device.panels, mdiag, pdiag)

    def limits(self) -> tuple[QSize, QSize] | None:
        """(largest picture the screen allows, smallest picture AREA the window can have) in the phone's shape, or None before the first picture."""
        top = self._tab.window()
        rw, rh = self._canvas.rotated_native_size()
        if not rw:
            return None
        largest = wl.fit_limit(self._free(), self._chrome(), rw, rh)
        # the window can still shrink by (its size - its minimum): that is how far the picture area can shrink
        min_w = max(self._canvas.minimumWidth(), self._canvas.width() - (top.width() - top.minimumSizeHint().width()))
        min_h = max(self._canvas.minimumHeight(), self._canvas.height() - (top.height() - top.minimumSizeHint().height()))
        scale = max(min_w / rw, min_h / rh)
        return largest, wl.exact_size(max(rw, rh) * scale, rw, rh)

    def percent(self) -> float:
        """The zoom the picture really has now: its longer side against the longer side of the 100 % reference."""
        ref = self.reference()
        pw, ph = self._canvas.picture_size()
        if ref is None or not max(pw, ph):
            return 100.0
        return max(pw, ph) / max(ref[0].width(), ref[0].height()) * 100.0

    def can_out(self) -> bool:
        return self._canvas.rotated_native_size()[0] > 0 and self.percent() > STEPS[0] + 0.5

    def can_in(self) -> bool:
        return self._canvas.rotated_native_size()[0] > 0 and self.percent() < STEPS[-1] - 0.5

    def why_not_in(self) -> str:
        """Translation key of the reason the + button cannot grow the picture any more ("" when it can): only the top step."""
        return "" if self.can_in() else "zoom.limit_max"

    def viewport(self) -> QSize:
        """The largest picture AREA a window can have on this screen (not in the phone's shape): what a bigger picture is moved inside."""
        return wl.viewport_limit(self._free(), self._chrome())

    # --- putting a size on the screen -------------------------------------------------------------------------------------

    def size_picture(self, size: QSize, centre: bool = False):
        if self.embedded:
            return
        """Make the picture AREA `size` (device-independent pixels): the window grows or shrinks around its own centre (or is put in the middle of the
        free screen area when `centre`), and is kept inside the free area, with MARGIN to spare whenever the window is small enough for that."""
        top = self._tab.window()
        free = self._free()
        old = top.frameGeometry()
        self._busy = True
        try:
            new_w = top.width() - self._canvas.width() + size.width()
            new_h = top.height() - self._canvas.height() + size.height()
            frame = QRect(old.topLeft(), QSize(old.width() + new_w - top.width(), old.height() + new_h - top.height()))
            same = (new_w, new_h) == (top.width(), top.height()) and not centre             # the window already has this size: it is not moved around its centre again (every such call moved it a pixel or more)
            if not same:
                frame.moveCenter(free.center() if centre else old.center())
            room = free.adjusted(wl.MARGIN, wl.MARGIN, -wl.MARGIN, -wl.MARGIN)
            inside = room if frame.width() <= room.width() and frame.height() <= room.height() else free
            pos = clamp_into(QRect(frame.topLeft(), frame.size()), inside)              # where the window's top-left corner goes
            if same and pos == old.topLeft():
                return_early = True
            else:
                return_early = False
            offset = top.geometry().topLeft() - top.frameGeometry().topLeft()      # title bar and border: the frame position -> the client position
            if not return_early:
                top.setGeometry(QRect(pos + offset, QSize(new_w, new_h)))   # size and place in ONE step (a resize and then a move showed as two jumps)
        finally:
            self._busy = False
        repaint = getattr(self._canvas, "repaint", None)
        if repaint is not None:
            repaint()                                        # the picture is drawn at the new size at once (no black strip while the window grew)
        self._asked = self._canvas.size()

    def keep_inside(self, oversize: bool) -> bool:
        """The window's screen changed (another monitor or scale). Too big for it: the picture AREA is made smaller, in the phone's shape while the picture fills it, and a zoom
        keeps its size (the picture is then moved inside the window). With room again the earlier area comes back. Neither is remembered as a size the user chose.
        True when this took care of the window's size."""
        top = self._tab.window()
        rw, rh = self._canvas.rotated_native_size()
        if self.embedded or not self.ready or not rw or top.isFullScreen() or top.isMaximized() or not self._tab.isVisible():
            return False
        now = self._canvas.size()
        kept = self._fitted is not None and now == self._fitted
        if not oversize and not kept:
            self._wanted = self._fitted = None
            return False
        wanted = self._wanted if kept else now
        room = self.viewport()
        area = wanted
        if wanted.width() > room.width() or wanted.height() > room.height():
            if self._zoom_size is None and self.locked:
                scale = min(room.width() / wanted.width(), room.height() / wanted.height())
                area = wl.exact_size(max(wanted.width(), wanted.height()) * scale, rw, rh)
            else:
                area = wanted.boundedTo(room)
        smaller = area != wanted
        self._wanted, self._fitted = (QSize(wanted), QSize(area)) if smaller else (None, None)
        if area != now:
            zoom = self._zoom_size
            self._save_timer.stop()
            self.size_picture(area)
            self._zoom_size = zoom
            self._apply_display()
            if smaller:
                self._fitted = QSize(self._canvas.size())
            self.signals.changed.emit()
        return True

    def set_picture(self, size: QSize, centre: bool = False):
        if self.embedded:
            return
        """The picture gets exactly `size`. When the window cannot be that small, the window is as small as it can be and the picture is drawn
        at `size` in the middle of it (never stretched)."""
        lim = self.limits()
        area = size
        if lim is not None and (size.width() < lim[1].width() or size.height() < lim[1].height()):
            area = lim[1]
        vp = self.viewport()
        area = QSize(min(area.width(), vp.width()), min(area.height(), vp.height()))     # never a window bigger than the screen allows
        self._zoom_size = size
        self.size_picture(area, centre)
        self._apply_display()
        self.signals.changed.emit()
        if size.width() > area.width() or size.height() > area.height():
            self._tab.hint_scroll()          # the picture is bigger than the window: say how to move it (a note and the helper)

    def _apply_display(self):
        """The picture fills the whole screen in full screen and when maximized; otherwise it has the size it was asked for."""
        top = self._tab.window()
        filling = top.isFullScreen() or top.isMaximized()
        self._canvas.set_zoom_size(None if filling else self._zoom_size)

    def _zoom_in_cell(self, percent: float):
        """In the multi view the cell cannot grow, so the zoom lives inside it: the picture is drawn at `percent` of the real size, centred, and when it is
        bigger than the cell it is moved with Space + drag or the wheel (a note says how). Only THIS phone changes; the window and the other phones stay."""
        ref = self.reference()
        rw, rh = self._canvas.rotated_native_size()
        if ref is None or not rw:
            return
        size = wl.exact_size(max(ref[0].width(), ref[0].height()) * percent / 100.0, rw, rh)
        self._zoom_size = size
        self._canvas.set_zoom_size(size)
        self.signals.changed.emit()
        area = self._canvas.size()
        if size.width() > area.width() or size.height() > area.height():
            self._tab.hint_scroll()

    def zoom_to(self, percent: float, say: bool = True):
        """Zoom to `percent` of the real size. The picture is drawn at exactly that size: when the screen cannot hold it the window takes the
        largest area the screen allows and the picture is moved inside it (a note says how)."""
        if self.embedded:
            self._zoom_in_cell(percent)
            return
        top = self._tab.window()
        ref = self.reference()
        rw, rh = self._canvas.rotated_native_size()
        if ref is None or top.isFullScreen():
            return
        if top.isMaximized():
            top.showNormal()
        self.set_picture(wl.exact_size(max(ref[0].width(), ref[0].height()) * percent / 100.0, rw, rh))
        self._snap_timer.start()

    def _everyone(self) -> list:
        """This phone and, in the multi view, every other phone shown with it: a zoom step reaches all of them (alone, only this one)."""
        others = self.peers() if (self.embedded and self.peers is not None) else []
        return [self] + [o for o in others if o is not self]

    def zoom_in(self):
        cur = self.percent()
        nxt = next((s for s in STEPS if s > cur + 0.5), None)
        if nxt is not None and self.can_in():
            for f in self._everyone():
                f.zoom_to(nxt)

    def zoom_out(self):
        cur = self.percent()
        prv = next((s for s in reversed(STEPS) if s < cur - 0.5), None)
        if prv is not None:
            for f in self._everyone():
                f.zoom_to(prv)

    def zoom_reset(self):
        for f in self._everyone():
            f.zoom_to(100)

    def fit_window(self):
        """Ekrana sığdır: the largest picture the screen allows, the window in the middle of the free screen area with space on every side."""
        if self.embedded:
            for f in self._everyone():
                f._zoom_size = None                   # in the multi view: every picture fills its cell (its own shape kept)
                f._canvas.set_zoom_size(None)
                f.signals.changed.emit()
            return
        top = self._tab.window()
        lim = self.limits()
        if lim is None or top.isFullScreen():
            return
        if top.isMaximized():                           # a fit chosen while maximized: the window becomes a normal one of that size
            top.showNormal()
            lim = self.limits() or lim
        self.set_picture(lim[0], centre=True)

    def adopt(self, snapshot):
        """A phone that moved into a window of its own keeps the picture area and the picture size it had."""
        area, zoom = snapshot
        rw, rh = self._canvas.rotated_native_size()
        if rw and not self._tab.window().isFullScreen():
            bigger = zoom is not None and (zoom.width() > area.width() or zoom.height() > area.height())     # moved inside a smaller window
            self.size_picture(area if (not self.locked or bigger) else wl.exact_size(max(area.width(), area.height()), rw, rh))
            self._zoom_size = zoom
            self._apply_display()
            self.ready = True
        self.refresh_options()

    def zoom_size(self):
        """The size the picture was asked to have (None: it fills its area)."""
        return self._zoom_size

    def fill(self):
        """The picture fills its area again (a zoom chosen earlier is let go)."""
        self._zoom_size = None
        self._apply_display()

    def snapshot(self):
        """(the picture area, the size the picture was asked to have) for a window the phone is about to move to."""
        return self._canvas.size(), self._zoom_size

    # --- placing the window ---------------------------------------------------------------------------------------------

    def place_first(self):
        if self.embedded:
            return
        """The first picture of a phone: the size remembered for this phone and this shape (upright / sideways), or else 100 % = the phone's
        real size on this monitor (the largest size that fits when the real size does not), or else a comfortable size. The window grows
        around its own centre and is kept on the screen. A full-screen or maximized window is left alone."""
        top = self._tab.window()
        rw, rh = self._canvas.rotated_native_size()
        if not rw or top.isFullScreen() or top.isMaximized():
            self.ready = bool(rw)
            return
        self._portrait = rh >= rw
        self._place_for_shape(rw, rh)
        self.ready = True
        self.refresh_options()

    def _place_for_shape(self, rw: int, rh: int):
        """A new session (or a new shape): the picture is 100 % = the phone's real size, always. The window is the size remembered for this phone
        and this shape when there is one (the zoom is NOT remembered: window and zoom are separate), else it is made for the 100 % picture."""
        chrome = self._chrome()
        free = self._free()
        mdiag, pdiag = self.measures()
        size = wl.reference_size(self._tab.window().screen(), free, chrome, rw, rh, self._tab.device.panels, mdiag, pdiag)
        self.basis = size[1]
        real = size[0]
        saved = WindowMemory.load_view(self._tab.device.serial, rh >= rw)
        if saved is not None:
            self.basis = "saved"
            vp = self.viewport()
            if self.locked:                                                      # the lock is on: an old, hand-made shape is brought back to the phone's own
                saved = wl.exact_size(max(saved.width(), saved.height()), rw, rh)
            saved = QSize(min(saved.width(), vp.width()), min(saved.height(), vp.height()))
            self._zoom_size = None                                               # the remembered window is filled by the picture (never black around it, never a cut part)
            self.size_picture(saved)
            self._apply_display()
        else:
            self.set_picture(real)
            least = self.limits()[1]
            if self.locked and (real.width() < least.width() or real.height() < least.height()):
                self._zoom_size = None                 # the real size is smaller than a window can be: at the start the picture fills the smallest window instead
                self._apply_display()
        self.signals.changed.emit()
        self._snap_timer.start()

    def _edge_let_go(self, on: bool):
        if not on and self.ready:
            self._snap_timer.start()
        if not on and self._told_pending:
            self._told_pending = False
            self.signals.changed.emit()                 # the last size is told for sure

    def note_resized(self):
        if self.embedded:
            return
        """The picture area changed size: a size that is not the one we asked for is the user's own drag (the picture then fills the area again),
        and after a short pause the size is remembered (not in full screen or maximized: those never mix with the normal size)."""
        top = self._tab.window()
        filling = top.isFullScreen() or top.isMaximized() or top.isMinimized()
        if self.ready and not filling and not self._busy and self._asked is not None:
            c = self._canvas.size()
            if abs(c.width() - self._asked.width()) > TOLERANCE or abs(c.height() - self._asked.height()) > TOLERANCE:
                self._zoom_size = None
                self._asked = None
        if self.ready:
            self._apply_display()
            if resizing.active and time.monotonic() - self._told < 0.12:
                self._told_pending = True                       # while an edge is held the words and buttons around the picture are told about the new size at most about 8 times a second
            else:
                self._told, self._told_pending = time.monotonic(), False
                self.signals.changed.emit()
        if not self.ready or filling:
            self._save_timer.stop()
            return
        self._save_timer.start()

    def _area_changed(self):
        """The picture area has another size. When the window has not, a bar or menu around the picture grew or shrank: the window is reshaped around the picture."""
        size = QSize(self._tab.window().size())
        seen, self._seen = self._seen, size
        if self.ready and not self._busy and seen == size:
            self._snap_timer.start()

    def _snap(self):
        """The window takes the shape of the picture it shows (aspect lock on). Runs shortly after anything changed the picture area, never while the user holds the mouse."""
        top = self._tab.window()
        rw, rh = self._canvas.rotated_native_size()
        magnet = getattr(top, "magnet", None)
        if magnet is not None and magnet.group_size(top) > 1:
            if self.ready and not resizing.active and not windows.mouse_button_down():
                magnet.fit_shapes(top)                       # a joined window is shaped together with its group
            return
        if (self.embedded or not self.ready or not self.locked or not rw or not self._tab.isVisible()
                or top.isFullScreen() or top.isMaximized() or top.isMinimized()):
            return
        if resizing.active or windows.mouse_button_down():
            self._snap_timer.start()
            return
        lim, room, now = self.limits(), self.viewport(), self._canvas.size()
        zoom = self._zoom_size
        if zoom is not None:
            if zoom.width() > room.width() or zoom.height() > room.height():
                return                                            # bigger than the screen: the picture is moved inside the window, which stays
            want = zoom
        else:
            want = wl.exact_size(max(rw, rh) * min(now.width() / rw, now.height() / rh), rw, rh)       # the picture as it is drawn: the window closes around it
        least = lim[1]
        area = least if want.width() < least.width() or want.height() < least.height() else want
        if area.width() > room.width() or area.height() > room.height():
            return
        if abs(area.width() - now.width()) <= 1 and abs(area.height() - now.height()) <= 1:
            return
        t = time.monotonic()
        self._snaps = [x for x in self._snaps if t - x < 3.0]
        if len(self._snaps) >= 3:
            return
        self._snaps.append(t)
        self.size_picture(area)
        self._apply_display()
        self.signals.changed.emit()

    def _save_view(self):
        if self.embedded:
            return
        top = self._tab.window()
        rw, rh = self._canvas.rotated_native_size()
        if not self.ready or not rw or top.isFullScreen() or top.isMaximized() or top.isMinimized() or not self._tab.isVisible():
            return
        if self._fitted is not None and self._canvas.size() == self._fitted:
            return                                           # a size a smaller screen asked for, not the user's own
        if self._canvas.width() >= 100 and self._canvas.height() >= 100:
            WindowMemory.save_view(self._tab.device.serial, rh >= rw, self._canvas.size())      # the window only: the zoom is never carried to a new session

    # --- the Görünüm entries -------------------------------------------------------------------------------------------

    def refresh_options(self):
        """The full-screen entry is worded for what it does now (Tam ekran / Tam ekrandan çık) and the zoom row is brought up to date."""
        full = self._tab.window().isFullScreen()
        self._tab.set_action_label("fit.full", "fit.full_exit" if full else "fit.full")
        self.signals.changed.emit()

    def set_locked(self, locked: bool):
        self.locked = locked
        lock_setting.set(locked)                  # saved once for every phone; the other phones, their menus and the Settings window follow (one switch, shown in two places)
        if locked:
            self.fit_to_aspect()

    def reshape(self):
        if self.embedded:
            return
        """The phone's picture changed shape. Turned from upright to sideways (or back): the window takes the size remembered for the new
        shape, or the phone's real size in it. Otherwise only the aspect lock reshapes (and only while it is on)."""
        rw, rh = self._canvas.rotated_native_size()
        top = self._tab.window()
        magnet = getattr(top, "magnet", None)
        if magnet is not None and rw and self._portrait is not None and (rh >= rw) != self._portrait:
            magnet.turning(top)                                    # joined windows are put in order once this window has its new shape (MANYETIK-DONUS-01)
        if rw and self._portrait is not None and (rh >= rw) != self._portrait:
            self._portrait = rh >= rw
            self._zoom_size = None
            if not top.isFullScreen() and not top.isMaximized() and self._tab.isVisible():
                self._place_for_shape(rw, rh)
            self.refresh_options()
            return
        if rw:
            self._portrait = rh >= rw
        self.fit_to_aspect()

    def fit_to_aspect(self, force: bool = False):
        if self.embedded:
            return
        """Reshape the window to the phone's current shape, keeping the picture's longer side.
        Does nothing while the aspect lock is off (unless `force`), so a hand-made window size is left alone."""
        top = self._tab.window()
        rw, rh = self._canvas.rotated_native_size()
        if (not (self.locked or force) or not rw or not self._tab.isVisible()
                or top.isFullScreen() or top.isMaximized()):
            return
        largest = wl.fit_limit(self._free(), self._chrome(), rw, rh)
        if self._zoom_size is not None:                            # a size chosen with the zoom keeps its size
            size = wl.exact_size(max(self._zoom_size.width(), self._zoom_size.height()), rw, rh)
            if size.width() > largest.width() or size.height() > largest.height():
                return                                             # bigger than the screen: the window keeps its largest area, the picture is moved inside it
            self.set_picture(size)                                 # also when only the window has another shape (the one of the phone shown before)
            self._snap_timer.start()
            return
        size = wl.exact_size(max(self._canvas.width(), self._canvas.height()), rw, rh)
        if size.width() > largest.width() or size.height() > largest.height():
            size = largest
        if size != self._canvas.size():
            self.size_picture(size)
        self._snap_timer.start()
        self.refresh_options()

    def window_state_changed(self):
        """The window went into or out of full screen (whatever the way): the picture fills the screen or goes back to its size, and the menu words follow."""
        self._apply_display()
        self.refresh_options()
        self._snap_timer.start()                      # back from full screen or maximized

    def toggle_fullscreen(self):
        top = self._tab.window()
        if getattr(top, "bare", False):
            top.set_bare(False)                          # full screen starts from the normal look
        if top.isFullScreen():
            top.showNormal()
        else:
            top.showFullScreen()
        self._apply_display()
        self.refresh_options()

    def actions(self) -> list[Action]:
        view = dict(where="menu", group="view")
        hidden = dict(where="none", group="view")                # only a shortcut: the menu shows the zoom row instead
        return [
            Action("fit.fit", "fit.fit_tip", self.fit_window, order=30, shortcut="Alt+F", **view),
            Action("zoom.in", "", self.zoom_in, order=31, shortcut="Ctrl+=", **hidden),
            Action("zoom.out", "", self.zoom_out, order=32, shortcut="Ctrl+-", **hidden),
            Action("zoom.reset", "", self.zoom_reset, order=33, shortcut="Alt+G", **hidden),
            Action("fit.full", "", self.toggle_fullscreen, order=35, shortcut="F11", separator_before=True, **view),
            Action("fit.lock", "fit.lock_tip",
                   order=36, shortcut="Alt+L", checkable=True, checked=self.locked, on_toggle=self.set_locked,
                   **view),
        ]
