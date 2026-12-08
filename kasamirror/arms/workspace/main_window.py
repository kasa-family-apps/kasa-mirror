# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The main window: a picker tab plus one tab per phone. It reports what the user asks for (open a phone,
close a phone) through signals and leaves the doing to whoever listens."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import QMainWindow, QMenu, QTabBar, QTabWidget

from ... import APP_NAME
from ...ports import Device, texts, textsize, tr
from .app_icon import app_icon
from .aspect_lock import AspectWindowMixin
from .elide import ElidedLabel, shorten
from .floating import FloatingWindow
from .magnet import MagnetManager
from .magnet_hint import MagnetHint
from .magnet_lines import MagnetLines
from .magnet_window import MagnetWindowMixin
from .tearoff import RejoinWatcher, TabTearOff
from .menus import ActionMenus
from .multi_layout import wanted_size
from .multi_view import MultiView
from .phone_tab import PhoneTab
from .picker import DevicePicker
from .window_layout import MARGIN, centred, clamp_into, list_minimum, start_size
from .window_memory import WindowMemory, screen_named
from .window_place import preferred_size, watch_windows

LOST_GRACE_MS = 3000         # a phone missing from the list this long (not just for a flicker of the cable) has its tab closed


class MainWindow(MagnetWindowMixin, AspectWindowMixin, QMainWindow):
    open_requested = Signal(object)      # Device the user wants to mirror
    front_changed = Signal()             # another phone (or none) is the one the user works with
    open_changed = Signal(object)        # the set of serials that are mirrored now (the Settings window's phone cards follow it)
    phone_closed = Signal(str)           # serial of a phone whose tab or window was closed
    closed = Signal()                    # the main window was closed: the program ends with it
    device_remove_requested = Signal(object)    # the × of a card of the devices screen: that phone leaves the device list (nothing is forgotten)
    device_refresh_requested = Signal()         # the Yenile key of the devices screen
    files_requested = Signal(str, str)   # Dosyalar menu: ("open" | "pick" | "send", serial of the phone in front or ""): the file window is another arm's
    settings_requested = Signal(str, str)  # (category, part)   Ayarlar > Ayarlar…, Yakalama > ... settings: which category of the Settings window (that window is the settings arm's)
    files_dropped = Signal(str, str, list)   # files dropped on a phone's picture: (that phone's serial, where they come from, their paths)

    def __init__(self, language=None, legal=None):
        super().__init__()
        self._language = language
        self._legal = legal
        self._lost: set[str] = set()                       # serials of tabs whose connection ended (their names say so)
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self._maximize_on_show = self._restore_place()
        self._place_timer = QTimer(self)
        self._place_timer.setSingleShot(True)
        self._place_timer.setInterval(600)
        self._place_timer.timeout.connect(self._save_place)
        self._shown_once = False
        watch_windows()
        self._gone: dict[str, QTimer] = {}                 # serial -> the grace timer of a phone that is not on the list
        self._present: set[str] = set()                    # serials the last device list showed as connected
        self._seen_absent: set[str] = set()                # serials that were missing from the list for a moment
        self._tabs_by_serial: dict[str, PhoneTab] = {}
        self.multi: MultiView | None = None                # the multi view (built the first time it is asked for)
        self._multi_on = False
        self._grid_intent = False                          # true only while "Çoklu görünüm" itself opens phones: those join the grid, every other opening gets a tab of its own
        self._multi_basis = QSize(330, 760)                # the size of one phone's window: what each cell of the grid wants to be about
        self.may_close = lambda: True                       # asked before the window closes (the brain connects it: a copy under way asks first)
        self._build_menu()
        self._floating: list[FloatingWindow] = []
        self._magnet = MagnetManager()                      # windows of their own pull flush, link, move and resize together
        self._lines = MagnetLines(self._magnet)             # a turquoise line along every linked edge (Shift while moving separates a window)
        self._magnet.first_link.connect(self._magnet_hint)
        self._magnet_note = MagnetHint()                    # the one-time note after the first magnetic join

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabs.tabBar().customContextMenuRequested.connect(self._tab_menu)
        self.setCentralWidget(self.tabs)
        self._tear = TabTearOff(self.tabs, self, lambda w: isinstance(w, PhoneTab), self._preview_of)      # a phone's tab dragged out of this window opens in a window of its own
        self._tear.tear_requested.connect(self._tear_tab)

        self.picker = DevicePicker()
        self.picker.open_requested.connect(self._open_single)
        self.picker.remove_requested.connect(self.device_remove_requested)
        self.picker.refresh_requested.connect(self.device_refresh_requested)
        self.picker.open_multi_requested.connect(lambda: self._multi_from_user(True))
        self.picker.open_all_requested.connect(self._open_all_from_user)
        self.picker.agents_requested.connect(lambda: self.settings_requested.emit("agents", ""))
        self.picker.wireless_requested.connect(lambda part: self.settings_requested.emit("connection", part))      # the existing pairing sections of Settings > Bağlantı
        self.tabs.addTab(self.picker, tr("tab.devices"))
        self.tabs.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)
        self.tabs.tabBar().setElideMode(Qt.TextElideMode.ElideRight)
        self._message = ElidedLabel("")                      # the status bar's text: shortened with the whole text in a balloon, never clipped silently
        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.timeout.connect(lambda: self._message.set_full_text(""))
        self.statusBar().addWidget(self._message, 1)

    # --- where the window stands -----------------------------------------------------------------

    def _restore_place(self) -> bool:
        """The saved place and device-list size on the monitor it was on (when that monitor is still there), else a roomy window
        in the middle of the main monitor. Returns True when the window was maximized last time."""
        mem = WindowMemory.load_main()
        screen = screen_named(mem["screen"]) if mem["pos"] is not None else None
        free = (screen or QGuiApplication.primaryScreen()).availableGeometry()
        size = mem["size"] or start_size(free)
        size = QSize(min(size.width(), free.width() - 2 * MARGIN), min(size.height(), free.height() - 2 * MARGIN))
        self.resize(size)
        if screen is not None:
            self.move(clamp_into(QRect(mem["pos"], size), free))
        else:
            self.move(centred(size, free))
        return mem["maximized"]

    def _save_place(self):
        """Position, and the device-list size while the list is in front. Full screen is never saved; maximized only as a yes/no."""
        if self.isFullScreen() or self.isMinimized():
            return
        picker_front = self.tabs.currentWidget() is self.picker
        WindowMemory.save_main(self.frameGeometry().topLeft(), self.screen().name(), preferred_size(self) if picker_front else None, self.isMaximized())

    def _keep_smallest(self):
        """While the device list is in front the window is not made so small that the menus, a phone's card or the agents field are cut. A phone's tab and the grid
        keep their own free sizing (a phone's window is narrower than the list needs)."""
        if not hasattr(self, "picker"):
            return
        if self.tabs.currentWidget() is not self.picker:
            self.setMinimumSize(0, 0)
            return
        bar = self.menuBar()
        wide = sum(bar.fontMetrics().horizontalAdvance(a.text().replace("&", "")) + 24 for a in bar.actions())
        height = 0                                        # what is around the list, and one whole card in it
        if self.picker.isVisible() and self.picker.list.viewport().height() > 0:
            height = self.height() - self.picker.list.viewport().height() + self.picker.card_room()
        self.setMinimumSize(list_minimum(self.screen().availableGeometry(), wide, height))

    def showEvent(self, event):
        super().showEvent(event)
        self._keep_smallest()
        if self.magnet is None:                                # the main window is one of the magnetic windows (phone windows join it, it moves with its group)
            self.magnet = self._magnet
            self._magnet.register(self)
        if not self._shown_once:
            self._shown_once = True
            if self._maximize_on_show:
                QTimer.singleShot(0, self.showMaximized)

    magnet_can_rejoin = False                                   # the pointer is over THIS window while it is dragged: its joined windows that follow must not read that as "dropped on the main window"

    def changeEvent(self, event):                                # noqa: N802 (Qt name)
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.magnet is not None:
            self.magnet.refresh_states()                          # maximised, minimised or full screen: the window leaves its links

    def moveEvent(self, event):
        super().moveEvent(event)
        if self._shown_once:
            self._keep_smallest()                          # (another screen may have less room)
            self._place_timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._shown_once:
            self._settle_smallest()                          # (what is around the list changes with the width)
            self._place_timer.start()

    def aspect_tab(self):
        tab = self.tabs.currentWidget()
        return tab if isinstance(tab, PhoneTab) else None            # (not in the multi view: the grid decides the shapes)

    def current_phone_tab(self) -> PhoneTab | None:
        """The phone the user is working with: the tab in front, or the selected phone of the multi view."""
        tab = self.tabs.currentWidget()
        if isinstance(tab, PhoneTab):
            return tab
        if self.multi is not None and tab is self.multi:
            return self.multi.selected_tab()
        return None

    # ---- options the Settings window sets for every phone at once ------------------------------------------------------

    def _every_tab(self):
        return list(self._tabs_by_serial.values())

    def set_phone_option(self, action_id: str, on: bool, save):
        """A switch that lives in every phone's menu (aspect lock, scrolling help): saved first (no phone may be open), then every open phone's entry follows, so its check mark,
        its window and the menu all say the same."""
        save(on)
        for tab in self._every_tab():
            act = tab.action_map().get(action_id)
            if act is not None and act.isChecked() != on:
                act.setChecked(on)

    def _build_menu(self):
        # Ctrl+W closes the phone tab in front; the Cihaz menu lists the same action
        self._close_act = QAction(tr("tab.close"), self)
        self._close_act.setObjectName("tab.close")
        self._close_act.setShortcut(QKeySequence("Ctrl+W"))
        self._close_act.triggered.connect(lambda: self._close_tab(self.tabs.currentIndex()))
        self.addAction(self._close_act)
        self._menus = ActionMenus(self.menuBar(), self, detach=self._detach_current, files=self.files_requested.emit, settings=self.settings_requested.emit,
                                  multi={"toggle": self._multi_from_user, "focus": self._multi_focus_toggle, "reset": self._multi_reset},
                                  devices={"show": lambda: self.tabs.setCurrentWidget(self.picker), "refresh": self.device_refresh_requested.emit, "close": self._close_act})
        self._menus.set_tab(None)
        texts.changed.connect(self.retranslate)
        texts.changed.connect(self.changed_look)
        textsize.changed.connect(self.changed_look)

    def _settle_smallest(self):
        """The minimum is worked out again once the layout has settled (several reasons in a row count once)."""
        timer = getattr(self, "_smallest_timer", None)
        if timer is None:
            timer = self._smallest_timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(120)
            timer.timeout.connect(self._keep_smallest)
        timer.start()

    def changed_look(self):
        self._settle_smallest()                            # new words or a new text size: the titles and the cards may need other room

    def refresh_menus(self):
        self._menus.set_tab(self.current_phone_tab())

    def retranslate(self):
        """The language changed: the tab names and the Ctrl+W entry (menus, picker and tabs follow themselves)."""
        self._close_act.setText(tr("tab.close"))
        self.tabs.setTabText(0, tr("tab.devices"))
        if self.multi is not None:
            if self._multi_on:
                self.tabs.setTabText(self.tabs.indexOf(self.multi), tr("tab.multi"))
            self.multi.retranslate()
            self._multi_menu_state()
        for serial, tab in self._tabs_by_serial.items():
            if serial in self._lost:
                self._name_lost(tab)

    def _restyle_all(self):
        self.picker.restyle()
        for tab in self._tabs_by_serial.values():
            tab.restyle()

    def _on_current_tab(self, fn):
        tab = self.current_phone_tab()
        if tab is not None:
            fn(tab)

    # --- from outside -----------------------------------------------------------------------

    def set_devices(self, devices: list[Device]):
        self.picker.set_devices(devices)
        self._settle_smallest()
        self._present = {d.serial for d in devices if d.online}
        for serial in list(self._tabs_by_serial):
            if serial in self._present:
                self._phone_back(serial)
            else:
                self._phone_missing(serial)

    # --- a phone's cable pulled out ----------------------------------------------------------------

    def _phone_missing(self, serial: str):
        """The phone is not on the list any more. Only that phone's tab goes, and only if it stays away for a few seconds (a flicker of the
        connection must not close anything). Nothing reopens it: the phone shows up in the list again and the user presses Yansıt."""
        self._seen_absent.add(serial)
        if serial not in self._gone:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(LOST_GRACE_MS)
            timer.timeout.connect(lambda s=serial: self._phone_gone(s))
            self._gone[serial] = timer
            timer.start()

    def _phone_back(self, serial: str):
        timer = self._gone.pop(serial, None)
        if timer is not None:
            timer.stop()
            timer.deleteLater()
        if serial in self._seen_absent and serial in self._lost:
            self._close_phone_view(serial)                # it flickered long enough to break the link: the dead picture is not kept
        elif serial not in self._lost:
            self._seen_absent.discard(serial)

    def _phone_gone(self, serial: str):
        timer = self._gone.pop(serial, None)
        if timer is not None:
            timer.deleteLater()
        if serial not in self._present:
            self._close_phone_view(serial)

    def _close_phone_view(self, serial: str):
        """Close the tab (or the window of its own) showing that phone; the others stay."""
        self._seen_absent.discard(serial)
        tab = self._tabs_by_serial.get(serial)
        if tab is None:
            return
        index = self.tabs.indexOf(tab)
        if index >= 0:
            self._close_tab(index)
            return
        if self.multi is not None and self.multi.has(serial):
            self._close_in_multi(serial)
            return
        for win in list(self._floating):
            if win.tab is tab:
                win.close()

    def _magnet_hint(self, win) -> None:
        """The first magnetic join ever: one short note over the window that was moved (mouse-transparent, a few seconds)."""
        if win is not None and (win is self or win in self._floating):
            self._magnet_note.show_in(win)

    def show_message(self, text: str, ms: int = 5000):
        tab = self.tabs.currentWidget()
        if isinstance(tab, PhoneTab):
            tab.flash(text, ms)                                    # a phone in front has its own status line: no second bar under it
            return
        self._message.set_full_text(text)
        self._message_timer.start(ms)

    def event(self, event):
        if event.type() == QEvent.Type.StatusTip:                 # menu / button hints go to the same shortened label
            if isinstance(self.tabs.currentWidget(), PhoneTab):
                return True                                        # (not while a phone is in front: its balloons say the same)
            self._message.set_full_text(event.tip())
            self._message_timer.stop()
            return True
        return super().event(event)

    def focus_phone(self, serial: str):
        """Bring that phone to the user: its tab in front, or (multi view) its cell selected."""
        tab = self._tabs_by_serial.get(serial)
        if tab is None:
            return
        if self.multi is not None and self.multi.has(serial):
            self.tabs.setCurrentWidget(self.multi)
            self.multi.select(serial)
        else:
            self.tabs.setCurrentWidget(tab)

    def add_phone(self, tab: PhoneTab):
        if tab.device.serial in self._tabs_by_serial:
            self.focus_phone(tab.device.serial)
            return
        tab.state_changed.connect(lambda state, t=tab: self._on_state(t, state))
        tab.files_dropped.connect(lambda key, paths, s=tab.device.serial: self.files_dropped.emit(s, key, paths))
        self._tabs_by_serial[tab.device.serial] = tab
        if self._multi_on and self._grid_intent:
            self.multi.add_tab(tab)                          # joins the grid; the others are not touched
            self.tabs.setCurrentWidget(self.multi)
            self.multi.select(tab.device.serial)
            QTimer.singleShot(0, self._fit_for_multi)
        else:
            self._own_tab(tab)
        self._mark_open(tab.device.serial, True)
        self._multi_menu_state()

    def has_phone(self, serial: str) -> bool:
        return serial in self._tabs_by_serial

    def tab_for(self, serial: str) -> PhoneTab | None:
        return self._tabs_by_serial.get(serial)

    def bring_to_front(self):
        """Show the window again, restored if minimized, and give it the focus."""
        if self.isMinimized():
            self.setWindowState((self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()

    # --- tabs -------------------------------------------------------------------------------

    def _on_tab_changed(self, index: int):
        tab = self.tabs.widget(index)
        in_multi = self.multi is not None and tab is self.multi
        self._keep_smallest()
        self._menus.set_tab(self.current_phone_tab())
        self.front_changed.emit()
        self.statusBar().setVisible(not isinstance(tab, PhoneTab) and not in_multi)      # the phone's own status line is the only one under the picture
        if isinstance(tab, PhoneTab):
            QTimer.singleShot(0, tab.fit.fit_to_aspect)
        elif tab is self.picker and not self.isFullScreen() and not self.isMaximized():
            # the picker's content does not fit a phone-narrow window
            needed = self.picker.fit_width() + (self.width() - self.picker.width())
            if self.width() < needed:
                self.resize(needed, self.height())

    def _on_state(self, tab: PhoneTab, state: str):
        index = self.tabs.indexOf(tab)
        if state == "lost" and (index >= 0 or (self.multi is not None and self.multi.has(tab.device.serial))):
            self._lost.add(tab.device.serial)
            self._name_lost(tab)

    def _name_lost(self, tab: PhoneTab):
        if self.multi is not None and self.multi.has(tab.device.serial):
            self.multi.set_lost(tab.device.serial, True)
            return
        index = self.tabs.indexOf(tab)
        if index >= 0:
            self.tabs.setTabText(index, tr("tab.lost", name=shorten(tab.device.title, 20)))
            self.tabs.setTabToolTip(index, tr("tab.lost_tip", name=tab.device.title))

    def dispose_pictures(self):
        """The program ends: the graphics objects of every open picture are freed while Qt and the graphics driver are still there."""
        for tab in self._every_tab():
            tab.canvas.dispose()

    def _release(self, tab: PhoneTab):
        tab.canvas.dispose()                               # the picture's graphics objects are freed in their own context, before the tab is deleted
        self._tabs_by_serial.pop(tab.device.serial, None)
        self._lost.discard(tab.device.serial)
        self._seen_absent.discard(tab.device.serial)
        timer = self._gone.pop(tab.device.serial, None)
        if timer is not None:
            timer.stop()
            timer.deleteLater()
        self._mark_open(tab.device.serial, False)
        self.phone_closed.emit(tab.device.serial)

    def _close_tab(self, index: int):
        tab = self.tabs.widget(index)
        if not isinstance(tab, PhoneTab):
            return
        self.tabs.removeTab(index)
        self._release(tab)
        tab.deleteLater()

    def _tab_menu(self, pos: QPoint):
        index = self.tabs.tabBar().tabAt(pos)
        tab = self.tabs.widget(index) if index >= 0 else None
        if not isinstance(tab, PhoneTab):
            return
        menu = QMenu(self)
        menu.addAction(tr("tab.detach"), lambda: self._detach(index))
        menu.addAction(tr("tab.close_short"), lambda: self._close_tab(index))
        menu.exec(self.tabs.tabBar().mapToGlobal(pos))

    def _detach_current(self):
        """Görünüm > Ayrı pencerede aç: the phone in front (or the selected phone of the multi view) moves to a window of its own."""
        tab = self.current_phone_tab()
        if tab is None:
            return
        if self.multi is not None and self.multi.has(tab.device.serial):
            self.multi.take_tab(tab.device.serial)
            self._open_floating(tab, None, origin="multi")
        else:
            self._detach(self.tabs.indexOf(tab))

    def _detach(self, index: int, at: QPoint | None = None):
        tab = self.tabs.widget(index)
        picture = tab.fit.snapshot()                  # the picture keeps the area and the size it had in the tab
        self.tabs.removeTab(index)
        self._open_floating(tab, picture, at)

    def _open_floating(self, tab: PhoneTab, picture, at: QPoint | None = None, origin: str = "tab"):
        if any(w.tab is tab for w in self._floating):            # one window per phone
            return
        win = FloatingWindow(tab, self._floating_closed, picture, self.files_requested.emit, self.settings_requested.emit, at, origin)
        watcher = RejoinWatcher(win, lambda: self, lambda t=tab: self._preview_of(t))        # dragged back over this window, it joins again
        watcher.rejoin_requested.connect(lambda w=win: self._rejoin(w))
        self._floating.append(win)
        self._windowed_changed()
        win.show()
        win.magnet = self._magnet
        self._magnet.register(win)

    @staticmethod
    def _preview_of(tab) -> tuple:
        """What the drag preview of this phone is made from: its canvas's own picture (no second session), and its name."""
        return (lambda side: tab.canvas.thumbnail(side)), tab.device.title

    def _tear_tab(self, tab, at: QPoint):
        """A phone's tab was dragged out of this window and dropped outside it."""
        index = self.tabs.indexOf(tab)
        if index >= 0 and isinstance(tab, PhoneTab):
            self._detach(index, at)

    def _tear_cell(self, serial: str, at: QPoint):
        """A phone's card header of the multi view was dragged out of this window and dropped outside it."""
        if self.multi is None or not self.multi.has(serial):
            return
        tab = self.multi.take_tab(serial)
        if tab is not None:
            self._open_floating(tab, None, at, origin="multi")

    def _rejoin(self, win: FloatingWindow):
        """A window of its own was dragged back onto this window: its phone joins the view it came from (the grid, while the multi view is on; else a tab). The same widget is
        moved: the connection, the picture, the sound and a running recording go on untouched."""
        if win not in self._floating:
            return
        self._floating.remove(win)
        self._windowed_changed()
        tab = win.release_tab()
        if tab is None:
            return
        if win.origin == "multi" and self._multi_on and self.multi is not None:
            self.multi.add_tab(tab)
            self.tabs.setCurrentWidget(self.multi)
            self.multi.select(tab.device.serial)
            QTimer.singleShot(0, self._fit_for_multi)
            if tab.device.serial in self._lost:
                self.multi.set_lost(tab.device.serial, True)
        else:
            self._own_tab(tab)
        self._multi_menu_state()
        self.activateWindow()

    def _floating_closed(self, win: FloatingWindow):
        self._release(win.tab)
        if win in self._floating:
            self._floating.remove(win)
            self._windowed_changed()

    def _windowed_changed(self):
        """A phone got a window of its own or lost it: the empty multi view tells how many (and offers to bring them here)."""
        if self.multi is not None:
            self.multi.set_windowed(len(self._floating))

    # --- the multi view: the third way to show phones (next to the tabs and the windows of their own) --------------------------------

    def _build_multi(self) -> MultiView:
        multi = MultiView()
        multi.selected_changed.connect(lambda tab: (self._menus.set_tab(tab), self.front_changed.emit()) if self.tabs.currentWidget() is multi else None)
        multi.close_requested.connect(self._close_in_multi)
        multi.tear_requested.connect(self._tear_cell)
        multi.layout_changed.connect(self._multi_menu_state)
        multi.set_windowed(len(self._floating))
        return multi

    def set_multi(self, on: bool):
        """Görünüm > Çoklu görünüm: every phone that is in a tab moves into one shared grid (and back). The connections are not touched: the very same
        PhoneTab widgets are only put somewhere else."""
        if on == self._multi_on:
            return
        if on:
            if self.multi is None:
                self.multi = self._build_multi()
            if isinstance(self.tabs.currentWidget(), PhoneTab):
                self._multi_basis = self.size()            # one phone's window as the user has it: each cell wants about that
            moving = [t for t in (self.tabs.widget(i) for i in range(self.tabs.count())) if isinstance(t, PhoneTab)]
            for tab in moving:
                self.tabs.removeTab(self.tabs.indexOf(tab))
                self.multi.add_tab(tab)
                if tab.device.serial in self._lost:
                    self.multi.set_lost(tab.device.serial, True)
            self._multi_on = True
            index = self.tabs.addTab(self.multi, tr("tab.multi"))
            self.tabs.tabBar().setTabButton(index, QTabBar.ButtonPosition.RightSide, None)
            self.tabs.setCurrentIndex(index)
            QTimer.singleShot(0, self._fit_for_multi)
        else:
            self._multi_on = False
            if self.multi.focused:
                self.multi.focus(None)
            tabs = [self.multi.take_tab(s) for s in self.multi.serials()]
            self.tabs.removeTab(self.tabs.indexOf(self.multi))
            first = None
            for tab in tabs:
                if tab is None:
                    continue
                index = self.tabs.addTab(tab, shorten(tab.device.title))
                self.tabs.setTabToolTip(index, tab.device.title)
                tab.show()
                if tab.device.serial in self._lost:
                    self._name_lost(tab)
                first = first or tab
            if first is not None:
                self.tabs.setCurrentWidget(first)
        self._multi_menu_state()

    def _own_tab(self, tab: PhoneTab):
        """A tab of its own for this phone, brought to the front (the multi view, when it is on, is just another tab and is not touched)."""
        index = self.tabs.addTab(tab, shorten(tab.device.title))
        self.tabs.setTabToolTip(index, tab.device.title)
        tab.show()
        if tab.device.serial in self._lost:
            self._name_lost(tab)
        self.tabs.setCurrentIndex(index)

    def _mark_open(self, serial: str, is_open: bool):
        self.picker.mark_open(serial, is_open)
        self.open_changed.emit(frozenset(self.picker._open))

    def open_serials(self) -> frozenset:
        return frozenset(self.picker._open)

    def _open_single(self, device):
        """"Yansıt" on one phone of the device list: that phone's own independent tab, and only that one. Phones that are open stay exactly as they are; a phone that is not open
        yet is opened into a tab of its own (also while the multi view is on); a phone that sits in the multi view's grid leaves it for a tab of its own, with its connection
        untouched; a phone that already has a tab of its own is just brought to the front."""
        serial = device.serial
        if self.in_multi(serial):
            tab = self.multi.take_tab(serial)
            if tab is not None:
                self._own_tab(tab)
                self.multi.set_empty_note(self.multi.count() == 0)
                self._multi_menu_state()
            return
        if serial in self._tabs_by_serial:
            self.focus_phone(serial)
            return
        self.open_requested.emit(device)

    def _open_all_from_user(self):
        """"Hepsini yansıt": every ready phone in a tab of its own. If the multi view is on, new phones would join its grid, so it is switched off first (the phones already in it
        go back to tabs of their own with their connections untouched); a phone that is already mirrored is never opened a second time."""
        if self._multi_on:
            self.set_multi(False)
        self.picker.open_all_ready()

    def in_multi(self, serial: str) -> bool:
        """True while this phone is shown in the multi view's grid."""
        return self._multi_on and self.multi is not None and self.multi.has(serial)

    def _multi_from_user(self, on: bool):
        """The "Çoklu görünüm" button of the device list and the entry of the Görünüm menu: switching it on mirrors every ready phone straight into the grid
        (nothing has to be mirrored first); phones that are already mirrored just move in, their connections untouched. Switching it off is the plain way back."""
        was_on = self._multi_on
        self.set_multi(on)
        if not on:
            return
        if was_on:                                           # the grid was already there: phones that have a tab of their own come into it too (their connections untouched)
            for tab in [t for t in (self.tabs.widget(i) for i in range(self.tabs.count())) if isinstance(t, PhoneTab)]:
                self.tabs.removeTab(self.tabs.indexOf(tab))
                self.multi.add_tab(tab)
                if tab.device.serial in self._lost:
                    self.multi.set_lost(tab.device.serial, True)
            self.tabs.setCurrentWidget(self.multi)
            QTimer.singleShot(0, self._fit_for_multi)
            self._multi_menu_state()
        self._grid_intent = True
        try:
            for device in self.picker.ready_unopened():
                self.open_requested.emit(device)
        finally:
            self._grid_intent = False
        if self.multi is not None:
            self.multi.set_empty_note(self.multi.count() == 0)

    def _fit_for_multi(self):
        """The window grows to the size the grid wants (never smaller than it is now, never off the screen): two phones get twice the width of one, not a
        tall narrow window with two small pictures. A maximized or full-screen window is left alone."""
        if self.multi is None or not self._multi_on or self.multi.count() == 0 or self.isMaximized() or self.isFullScreen():
            return
        free = self.screen().availableGeometry()
        w, h = wanted_size(self.multi.count(), self._multi_basis.width(), self._multi_basis.height(), free.width(), free.height(), self.multi._aspect())
        w, h = max(w, self.width()), max(h, self.height()) if self.multi.count() > 1 else self.height()
        w, h = min(w, free.width() - 2 * MARGIN), min(h, free.height() - 2 * MARGIN)
        if (w, h) == (self.width(), self.height()):
            return
        old = self.frameGeometry()
        frame = QRect(old.topLeft(), QSize(old.width() + w - self.width(), old.height() + h - self.height()))
        frame.moveCenter(old.center())
        pos = clamp_into(QRect(frame.topLeft(), frame.size()), free)
        offset = self.geometry().topLeft() - self.frameGeometry().topLeft()
        self.setGeometry(QRect(pos + offset, QSize(w, h)))         # size and place in one step

    def _multi_focus_toggle(self):
        if self.multi is None or not self._multi_on:
            return
        self.multi.focus(None if self.multi.focused else self.multi.selected)

    def _multi_reset(self):
        if self.multi is not None:
            self.multi.reset_order()

    def _multi_menu_state(self):
        self._menus.set_multi_state(self._multi_on, bool(self.multi and self.multi.focused), bool(self.multi and self.multi.is_custom()),
                                    self.multi.count() if self.multi else 0)

    def _close_in_multi(self, serial: str):
        tab = self.multi.take_tab(serial) if self.multi is not None else None
        if tab is None:
            return
        self._release(tab)
        tab.deleteLater()

    def closeEvent(self, event):
        if not self.may_close():                 # something under way wants an answer first, and the answer was "no": everything stays
            event.ignore()
            return
        self._save_place()
        self._magnet.unregister(self)                           # (its links go with it; the windows of their own close below)
        for win in list(self._floating):
            win.close()
        for tab in list(self._tabs_by_serial.values()):
            self.phone_closed.emit(tab.device.serial)
        super().closeEvent(event)
        self.closed.emit()
